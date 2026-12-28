import subprocess
from functools import wraps

from django.conf import settings as django_settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import DatabaseError, connection, transaction
from django.db.models.deletion import ProtectedError
from django.http import JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_GET
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils.translation import gettext as _
from .models import (Media, MediaType, MediaItem, Genre, RPCDetail, BookDetail,
                     FilmDetail, SerieDetail, MusikDetail, BoardGameDetail, VideospielDetail,
                     MediaUsage, MediaLoan, UserSettings)
from .forms import (MediaForm, MediaItemForm, GenreForm, RPCDetailForm, BookDetailForm,
                    FilmDetailForm, SerieDetailForm, MusikDetailForm, BoardGameDetailForm,
                    VideospielDetailForm, MediaUsageForm, MediaLoanForm, UserSettingsForm)
from .genre_utils import get_genre_tree as _get_genre_tree


# Mapping: Medientyp -> (Context-Name, Formular-Klasse, Relation-Attribut)
DETAIL_FORM_MAP = {
    MediaType.RPG: ('rpg_form', RPCDetailForm, 'rpg_detail'),
    MediaType.BUCH: ('book_form', BookDetailForm, 'book_detail'),
    MediaType.EBOOK: ('book_form', BookDetailForm, 'book_detail'),
    MediaType.HOERBUCH: ('book_form', BookDetailForm, 'book_detail'),
    MediaType.FILM: ('film_form', FilmDetailForm, 'film_detail'),
    MediaType.SERIE: ('serie_form', SerieDetailForm, 'serie_detail'),
    MediaType.MUSIK: ('musik_form', MusikDetailForm, 'musik_detail'),
    MediaType.BRETTSPIEL: ('boardgame_form', BoardGameDetailForm, 'boardgame_detail'),
    MediaType.VIDEOSPIEL: ('videospiel_form', VideospielDetailForm, 'videospiel_detail'),
}


GENRE_ROOT_MAP = {
    'buch': ['Fiction', 'Non-fiction', "Children's and Young Adult Books", 'Poetry', 'Drama', 'Comics and Manga'],
    'ebook': ['Fiction', 'Non-fiction', "Children's and Young Adult Books", 'Poetry', 'Drama', 'Comics and Manga'],
    'hoerbuch': ['Fiction', 'Non-fiction', "Children's and Young Adult Books", 'Poetry', 'Drama', 'Comics and Manga'],
    'film': ['Film and Series'],
    'serie': ['Film and Series'],
    'musik': ['Music'],
    'rpg': ['Roleplaying game'],
    'brettspiel': ['Board game'],
    'videospiel': ['Video game'],
}


def _get_genre_options():
    """Alle Genres mit vollem Pfad und Wurzel, hierarchisch alphabetisch geordnet."""
    return [
        {'id': e['id'], 'path': e['path'], 'root': e['root']}
        for e in _get_genre_tree()
    ]


def _genre_form_context(form, media=None):
    if media is not None and not form.is_bound:
        selected = [str(g.id) for g in media.genres.all()]
    else:
        value = form['genres'].value()
        selected = [str(x) for x in value] if value else []
    return {
        'genre_options': _get_genre_options(),
        'selected_genre_ids': selected,
        'genre_root_map': GENRE_ROOT_MAP,
    }


def _get_detail_forms(data=None, media=None):
    """Instanziiere alle Detail-Formulare (eines pro Relation)."""
    forms = {}
    seen = set()
    for key, (name, form_class, attr) in DETAIL_FORM_MAP.items():
        if name in seen:
            continue
        seen.add(name)
        instance = getattr(media, attr, None) if media else None
        if data is not None:
            forms[name] = form_class(data, instance=instance)
        else:
            forms[name] = form_class(instance=instance)
    return forms


def _get_franchises(user):
    return (Media.objects.filter(owner=user)
            .exclude(franchise='')
            .values_list('franchise', flat=True)
            .distinct().order_by('franchise'))


def _get_locations(user):
    return (Media.objects.filter(owner=user)
            .exclude(location='')
            .values_list('location', flat=True)
            .distinct().order_by('location'))


def _form_context(user):
    return {
        'franchises': _get_franchises(user),
        'locations': _get_locations(user),
    }


def _get_genre_descendant_ids(genre_id):
    """Genre-ID plus IDs aller Untergenres (rekursiv)."""
    ids = {genre_id}
    frontier = [genre_id]
    while frontier:
        children = list(Genre.objects.filter(parent_id__in=frontier).values_list('id', flat=True))
        new = [c for c in children if c not in ids]
        ids.update(new)
        frontier = new
    return ids


def _get_app_version():
    """Aktuelle TOMB-Version aus git (Tag oder Commit-Hash)."""
    try:
        result = subprocess.run(
            ['git', 'describe', '--tags', '--always', '--dirty'],
            cwd=django_settings.BASE_DIR, capture_output=True, text=True, timeout=5
        )
        if result.returncode == 0:
            return result.stdout.strip()
    except Exception:
        pass
    return _('unknown')


def _get_default_currency(user):
    s = UserSettings.objects.filter(user=user).first()
    return s.default_currency if s else 'EUR'


@require_GET
def readiness(request):
    """Report application and database readiness without sensitive details."""
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
            result = cursor.fetchone()
        if result != (1,):
            raise DatabaseError('Unexpected readiness query result')
    except DatabaseError:
        return JsonResponse(
            {'status': 'unavailable'},
            status=503,
            headers={'Cache-Control': 'no-store'},
        )
    return JsonResponse(
        {'status': 'ok'},
        headers={'Cache-Control': 'no-store'},
    )


@login_required
def settings(request):
    """Benutzereinstellungen: Standardwaehrung usw."""
    user_settings, _created = UserSettings.objects.get_or_create(user=request.user)
    if request.method == 'POST':
        form = UserSettingsForm(request.POST, instance=user_settings)
        if form.is_valid():
            form.save()
            messages.success(request, _('Settings saved.'))
            return redirect('catalog:settings')
    else:
        form = UserSettingsForm(instance=user_settings)
    return render(request, 'catalog/settings.html', {
        'form': form,
        'app_version': _get_app_version(),
    })


@login_required
def media_list(request):
    """Liste aller Medien"""
    media_items = Media.objects.filter(owner=request.user).prefetch_related('genres', 'items').select_related('rpg_detail', 'book_detail')

    media_type = request.GET.get('type', '')
    valid_types = {c[0] for c in MediaType.choices}
    if media_type and media_type in valid_types:
        media_items = media_items.filter(media_type=media_type)
    else:
        media_type = ''

    genre = request.GET.get('genre', '')
    try:
        genre_id = int(genre) if genre else None
    except (TypeError, ValueError):
        genre_id = None
    if genre_id is not None and 0 < genre_id <= 9223372036854775807:
        # Hauptgenre schliesst alle Untergenres ein
        genre_ids = _get_genre_descendant_ids(genre_id)
        media_items = media_items.filter(genres__id__in=genre_ids).distinct()
    else:
        genre = ''

    search = request.GET.get('search', '')
    if search:
        media_items = media_items.filter(title__icontains=search)

    context = {
        'media_items': media_items,
        'media_types': MediaType.choices,
        'genres': Genre.objects.all(),
        'genre_options': _get_genre_options(),
        'current_type': media_type,
        'current_genre': genre,
        'current_search': search,
    }

    if request.htmx:
        return render(request, 'catalog/_media_list.html', context)

    return render(request, 'catalog/media_list.html', context)


@login_required
def media_detail(request, pk):
    """Detailansicht eines Mediums"""
    media = get_object_or_404(Media, pk=pk, owner=request.user)
    items = media.items.filter(parent_item__isnull=True).prefetch_related('contents')
    return render(request, 'catalog/media_detail.html', {'media': media, 'items': items})


@login_required
def media_create(request):
    """Neues Medium anlegen"""
    if request.method == 'POST':
        form = MediaForm(request.POST)
        detail_forms = _get_detail_forms(data=request.POST)
        if form.is_valid():
            media_type = form.cleaned_data['media_type']
            active = DETAIL_FORM_MAP.get(media_type)
            detail_valid = detail_forms[active[0]].is_valid() if active else True
            if detail_valid:
                with transaction.atomic():
                    media = form.save(commit=False)
                    media.owner = request.user
                    media.save()
                    form.save_m2m()
                    if active:
                        detail = detail_forms[active[0]].save(commit=False)
                        detail.media = media
                        detail.save()
                messages.success(request, _('Medium created.'))
                return redirect('catalog:detail', pk=media.pk)
    else:
        form = MediaForm(initial={'currency': _get_default_currency(request.user)})
        detail_forms = _get_detail_forms()

    context = {'form': form, 'media_types': MediaType.choices, **detail_forms}
    context.update(_form_context(request.user))
    context.update(_genre_form_context(form))
    return render(request, 'catalog/media_form.html', context)


@login_required
def media_edit(request, pk):
    """Medium bearbeiten"""
    media = get_object_or_404(Media, pk=pk, owner=request.user)

    if request.method == 'POST':
        form = MediaForm(request.POST, instance=media)
        detail_forms = _get_detail_forms(data=request.POST, media=media)
        if form.is_valid():
            media_type = form.cleaned_data['media_type']
            active = DETAIL_FORM_MAP.get(media_type)
            active_attr = active[2] if active else None
            detail_valid = detail_forms[active[0]].is_valid() if active else True
            if detail_valid:
                with transaction.atomic():
                    form.save()
                    seen = set()
                    for key, (name, form_class, attr) in DETAIL_FORM_MAP.items():
                        if attr in seen:
                            continue
                        seen.add(attr)
                        existing = getattr(media, attr, None)
                        if attr == active_attr:
                            if existing:
                                detail_forms[name].save()
                            else:
                                d = detail_forms[name].save(commit=False)
                                d.media = media
                                d.save()
                        elif existing:
                            existing.delete()
                messages.success(request, _('Medium updated.'))
                return redirect('catalog:detail', pk=media.pk)
    else:
        form = MediaForm(instance=media)
        detail_forms = _get_detail_forms(media=media)

    context = {'form': form, 'media': media, 'media_types': MediaType.choices, **detail_forms}
    context.update(_form_context(request.user))
    context.update(_genre_form_context(form, media))
    return render(request, 'catalog/media_form.html', context)


@login_required
def media_delete(request, pk):
    """Medium löschen"""
    media = get_object_or_404(Media, pk=pk, owner=request.user)

    if request.method == 'POST':
        media.delete()
        messages.success(request, _('Medium deleted.'))
        return redirect('catalog:list')

    return render(request, 'catalog/media_confirm_delete.html', {'media': media})


# === Genre-Verwaltung ===

def staff_required(view_func):
    """Erlaubt Zugriff nur für Staff; Nicht-Staff erhalten HTTP 403."""
    @wraps(view_func)
    def wrapped(request, *args, **kwargs):
        if not request.user.is_staff:
            raise PermissionDenied
        return view_func(request, *args, **kwargs)
    return wrapped


@login_required
def genre_list(request):
    """Alle Genres als ausklappbaren Baum auflisten"""
    entries = _get_genre_tree()
    roots = [entry for entry in entries if entry['depth'] == 0]
    return render(request, 'catalog/genre_list.html', {'genres': roots})


@login_required
@staff_required
def genre_create(request):
    """Genre nach Kategorieauswahl anlegen"""
    if request.method == 'POST':
        form = GenreForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, _('Genre created.'))
            return redirect('catalog:genre_list')
    else:
        form = GenreForm(category=request.GET.get('category'))
    category_selected = form.selected_category is not None or form.is_new_root
    return render(request, 'catalog/genre_form.html', {
        'form': form,
        'category_selected': category_selected,
    })


@login_required
@staff_required
def genre_delete(request, pk):
    """Genre löschen"""
    genre = get_object_or_404(Genre, pk=pk)
    context = {
        'genre': genre,
        'subgenre_count': genre.subgenres.count(),
        'media_count': genre.media.count(),
    }
    if request.method == 'POST':
        if genre.subgenres.exists():
            messages.error(request, _(
                'Genres with subgenres cannot be deleted. '
                'Move or delete the subgenres first.'
            ))
            return render(
                request, 'catalog/genre_confirm_delete.html', context, status=409,
            )
        try:
            genre.delete()
        except ProtectedError:
            messages.error(request, _(
                'Genres with subgenres cannot be deleted. '
                'Move or delete the subgenres first.'
            ))
            return render(
                request, 'catalog/genre_confirm_delete.html', context, status=409,
            )
        messages.success(request, _('Genre deleted.'))
        return redirect('catalog:genre_list')
    return render(request, 'catalog/genre_confirm_delete.html', context)


# === Items ===

@login_required
def item_create(request, pk):
    """Item zu Medium hinzufügen"""
    media = get_object_or_404(Media, pk=pk, owner=request.user)

    if request.method == 'POST':
        form = MediaItemForm(request.POST, media=media)
        if form.is_valid():
            item = form.save(commit=False)
            item.media = media
            try:
                item.save()
            except ValidationError as error:
                form.add_error(None, error)
            else:
                messages.success(request, _('Item added.'))
                return redirect('catalog:detail', pk=media.pk)
    else:
        form = MediaItemForm(media=media)

    context = {'form': form, 'media': media}
    context.update(_form_context(request.user))
    return render(request, 'catalog/item_form.html', context)


@login_required
def item_edit(request, pk, item_pk):
    """Item bearbeiten"""
    media = get_object_or_404(Media, pk=pk, owner=request.user)
    item = get_object_or_404(MediaItem, pk=item_pk, media=media)

    if request.method == 'POST':
        form = MediaItemForm(request.POST, instance=item, media=media)
        if form.is_valid():
            try:
                form.save()
            except ValidationError as error:
                form.add_error(None, error)
            else:
                messages.success(request, _('Item updated.'))
                return redirect('catalog:detail', pk=media.pk)
    else:
        form = MediaItemForm(instance=item, media=media)

    context = {'form': form, 'media': media, 'item': item}
    context.update(_form_context(request.user))
    return render(request, 'catalog/item_form.html', context)


@login_required
def item_delete(request, pk, item_pk):
    """Item löschen"""
    media = get_object_or_404(Media, pk=pk, owner=request.user)
    item = get_object_or_404(MediaItem, pk=item_pk, media=media)

    if request.method == 'POST':
        item.delete()
        messages.success(request, _('Item deleted.'))
        return redirect('catalog:detail', pk=media.pk)

    return render(request, 'catalog/item_confirm_delete.html', {'media': media, 'item': item})


# === Nutzung & Verleih ===

@login_required
def usage_add(request, pk):
    """Nutzung hinzufügen"""
    media = get_object_or_404(Media, pk=pk, owner=request.user)

    if request.method == 'POST':
        form = MediaUsageForm(request.POST)
        if form.is_valid():
            usage = form.save(commit=False)
            usage.media = media
            usage.user = request.user
            usage.save()
            messages.success(request, _('Usage added.'))
            return redirect('catalog:detail', pk=media.pk)
    else:
        form = MediaUsageForm()

    return render(request, 'catalog/usage_form.html', {'form': form, 'media': media})


@login_required
def loan_add(request, pk):
    """Verleih hinzufügen"""
    media = get_object_or_404(Media, pk=pk, owner=request.user)

    if request.method == 'POST':
        form = MediaLoanForm(request.POST)
        if form.is_valid():
            loan = form.save(commit=False)
            loan.media = media
            try:
                loan.save()
            except ValidationError as error:
                form.add_error(None, error)
            else:
                messages.success(request, _('Loan added.'))
                return redirect('catalog:detail', pk=media.pk)
    else:
        form = MediaLoanForm()

    return render(request, 'catalog/loan_form.html', {'form': form, 'media': media})


@login_required
def loan_return(request, pk, loan_pk):
    """Verleih als zurückgegeben markieren"""
    from django.utils import timezone
    media = get_object_or_404(Media, pk=pk, owner=request.user)
    loan = get_object_or_404(MediaLoan, pk=loan_pk, media=media)

    if request.method == 'POST':
        if loan.return_date is not None or loan.status == 'returned':
            messages.info(request, _('This loan has already been returned.'))
            return redirect('catalog:detail', pk=media.pk)
        loan.return_date = timezone.localdate()
        loan.status = 'returned'
        try:
            loan.save()
        except ValidationError as error:
            for message in error.messages:
                messages.error(request, message)
        else:
            messages.success(request, _('Return recorded.'))
    return redirect('catalog:detail', pk=media.pk)


# === External Sync Views ===

@login_required
def external_search(request):
    """Suche in externen Datenquellen"""
    from .services.sync import SyncService
    from .models import ExternalSource

    query = request.GET.get('q', '')
    source = request.GET.get('source', ExternalSource.RPGGEEK)
    results = []

    if query:
        sync = SyncService()
        try:
            results = sync.search_external(source, query)
        except Exception as e:
            messages.error(request, _('Search error: %(error)s') % {'error': e})

    my_media = Media.objects.filter(owner=request.user).order_by('title')

    return render(request, 'catalog/external_search.html', {
        'query': query,
        'source': source,
        'sources': ExternalSource.choices,
        'results': results,
        'my_media': my_media,
    })


@login_required
def external_ref_add_from_search(request):
    """Externe Referenz aus der Suche heraus zu Medium hinzufügen"""
    from .models import ExternalReference

    if request.method == 'POST':
        media_pk = request.POST.get('media_pk')
        source = request.POST.get('source')
        external_id = request.POST.get('external_id')
        external_url = request.POST.get('external_url', '')

        if media_pk and source and external_id:
            try:
                media_pk_int = int(media_pk)
            except (TypeError, ValueError):
                messages.error(request, _('Please select a medium.'))
                return redirect('catalog:external_search')
            media = get_object_or_404(Media, pk=media_pk_int, owner=request.user)
            obj, created = ExternalReference.objects.update_or_create(
                media=media,
                source=source,
                defaults={
                    'external_id': external_id,
                    'external_url': external_url,
                }
            )
            if not created:
                obj.sync_data = {}
                obj.last_synced = None
                obj.save()
            messages.success(request, _('Reference to "%(title)s" added.') % {'title': media.title})
            return redirect('catalog:detail', pk=media.pk)

        messages.error(request, _('Please select a medium.'))

    return redirect('catalog:external_search')


@login_required
def external_ref_add(request, pk):
    """Externe Referenz zu Medium hinzufügen"""
    from .models import ExternalReference, ExternalSource

    media = get_object_or_404(Media, pk=pk, owner=request.user)

    if request.method == 'POST':
        source = request.POST.get('source')
        external_id = request.POST.get('external_id')
        external_url = request.POST.get('external_url', '')

        if source and external_id:
            obj, created = ExternalReference.objects.update_or_create(
                media=media,
                source=source,
                defaults={
                    'external_id': external_id,
                    'external_url': external_url,
                }
            )
            if not created:
                obj.sync_data = {}
                obj.last_synced = None
                obj.save()
            messages.success(request, _('External reference added.'))
        return redirect('catalog:detail', pk=media.pk)

    return render(request, 'catalog/external_ref_form.html', {
        'media': media,
        'sources': ExternalSource.choices,
    })


@login_required
def external_ref_delete(request, pk, ref_pk):
    """Externe Referenz löschen"""
    from .models import ExternalReference

    media = get_object_or_404(Media, pk=pk, owner=request.user)
    ref = get_object_or_404(ExternalReference, pk=ref_pk, media=media)

    if request.method == 'POST':
        ref.delete()
        messages.success(request, _('External reference deleted.'))
        return redirect('catalog:detail', pk=media.pk)

    return render(request, 'catalog/external_ref_confirm_delete.html', {
        'media': media,
        'ref': ref,
    })


@login_required
def media_sync(request, pk):
    """Medium mit externen Quellen synchronisieren"""
    from .services.sync import SyncService

    media = get_object_or_404(Media, pk=pk, owner=request.user)

    if request.method == 'POST':
        sync = SyncService()
        results = sync.sync_media(media)

        for r in results:
            if r['success']:
                messages.success(request, _('Sync successful: %(source)s') % {'source': r['source']})
            else:
                error = r.get('error') or _('Unknown')
                messages.error(request, _('Sync failed: %(source)s - %(error)s') % {
                    'source': r['source'],
                    'error': error,
                })

        return redirect('catalog:detail', pk=media.pk)

    return redirect('catalog:detail', pk=media.pk)
