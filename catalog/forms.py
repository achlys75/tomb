from django import forms
from django.db import transaction
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy as _lazy
from .models import (Media, MediaItem, Genre, GenreTranslation, RPCDetail, BookDetail,
                     FilmDetail, SerieDetail, MusikDetail, BoardGameDetail, VideospielDetail,
                     MediaUsage, MediaLoan, UserSettings)
from .genre_utils import get_genre_descendant_ids, get_genre_tree


class TOMBFormMixin:
    iso_date_fields = ()
    non_negative_fields = ()

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name in self.iso_date_fields:
            field = self.fields.get(field_name)
            if field is not None:
                field.input_formats = ['%Y-%m-%d']
                field.widget.attrs['type'] = 'date'

    def clean(self):
        cleaned = super().clean()
        for field_name in self.non_negative_fields:
            value = cleaned.get(field_name)
            if value is not None and value < 0:
                self.add_error(field_name, _('Value must be zero or greater.'))
        return cleaned


class MediaForm(TOMBFormMixin, forms.ModelForm):
    iso_date_fields = ('purchase_date',)
    non_negative_fields = ('purchase_price',)

    class Meta:
        model = Media
        fields = ['title', 'original_title', 'media_type', 'genres', 'description', 'franchise',
                  'purchase_date', 'purchase_price', 'currency', 'location', 'condition', 'condition_notes',
                  'drm', 'is_digital', 'is_physical']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 4}),
            'condition_notes': forms.Textarea(attrs={'rows': 2}),
            'genres': forms.SelectMultiple(attrs={'id': 'genre-select'}),
            'purchase_date': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'franchise': forms.TextInput(attrs={'list': 'franchise-list', 'autocomplete': 'off'}),
            'location': forms.TextInput(attrs={'list': 'location-list', 'autocomplete': 'off'}),
        }


    def clean(self):
        cleaned = super().clean()
        if not cleaned.get('is_digital') and cleaned.get('media_type') != 'ebook':
            cleaned['drm'] = ''
        return cleaned


class UserSettingsForm(forms.ModelForm):
    class Meta:
        model = UserSettings
        fields = ['default_currency']


class GenreForm(forms.ModelForm):
    NEW_ROOT = '__new_root__'

    category = forms.ChoiceField(label=_lazy('Category'), required=True)
    name = forms.CharField(label=_lazy('Name (English)'), max_length=100)
    name_de = forms.CharField(label=_lazy('Name (German)'), max_length=100)

    class Meta:
        model = Genre
        fields = ['category', 'name', 'name_de', 'parent']

    def __init__(self, *args, category=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.selected_category = None
        self.is_new_root = False
        self.category_label = ''
        self._parent_ids = set()

        if self.instance.pk and not self.is_bound:
            self.initial['name_de'] = self.instance.translations.filter(
                language='de',
            ).values_list('name', flat=True).first() or ''

        entries = get_genre_tree()
        roots = [entry for entry in entries if entry['depth'] == 0]
        self.fields['category'].choices = (
            [('', _('Please select a category'))]
            + [(entry['id'], entry['name']) for entry in roots]
            + [(self.NEW_ROOT, _('New root category'))]
        )

        if category is None:
            if self.is_bound:
                category = self.data.get(self.add_prefix('category'))
            else:
                category = self.initial.get('category', '')
        if not category and self.instance.pk:
            category = self._get_instance_category(entries)
        category = str(category or '')
        self.initial['category'] = category

        if category == self.NEW_ROOT:
            self.is_new_root = True
            self.category_label = _('New root category')
        else:
            self.selected_category = next(
                (entry for entry in roots if entry['id'] == category),
                None,
            )
            if self.selected_category:
                self.category_label = self.selected_category['name']

        self._set_parent_choices()

    def _get_instance_category(self, entries):
        entries_by_id = {entry['genre'].pk: entry for entry in entries}
        entry = entries_by_id.get(self.instance.pk)
        while entry and entry['depth'] > 0:
            entry = entries_by_id.get(entry['genre'].parent_id)
        return entry['id'] if entry else ''

    def _set_parent_choices(self):
        parent_field = self.fields['parent']
        parent_field.empty_label = _('Directly in this category')
        options = []

        def collect(entry):
            for child in entry['children']:
                options.append((child['genre'].pk, child['path']))
                collect(child)

        if self.selected_category:
            collect(self.selected_category)

        excluded_ids = set()
        if self.instance.pk and not self.is_new_root:
            excluded_ids = get_genre_descendant_ids(self.instance.pk)
            options = [
                (pk, label) for pk, label in options
                if pk not in excluded_ids
            ]

        self._parent_ids = {pk for pk, _label in options}
        if self.is_new_root:
            # The parent is ignored for a new root, even if a client posts one.
            parent_field.queryset = Genre.objects.all()
        else:
            parent_field.queryset = Genre.objects.filter(
                pk__in=self._parent_ids,
            ).exclude(pk__in=excluded_ids)
        parent_field.choices = [('', parent_field.empty_label)] + options

    def clean(self):
        cleaned = super().clean()
        if cleaned.get('category') == self.NEW_ROOT:
            cleaned['parent'] = None
        elif self.selected_category and not cleaned.get('parent'):
            cleaned['parent'] = self.selected_category['genre']
        return cleaned

    @transaction.atomic
    def save(self, commit=True):
        genre = super().save(commit=commit)
        if commit:
            GenreTranslation.objects.update_or_create(
                genre=genre,
                language='de',
                defaults={'name': self.cleaned_data['name_de']},
            )
        return genre


class MediaItemForm(forms.ModelForm):
    class Meta:
        model = MediaItem
        fields = ['parent_item', 'item_type', 'title', 'description', 'location', 'condition', 'condition_notes']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 3}),
            'condition_notes': forms.Textarea(attrs={'rows': 2}),
            'location': forms.TextInput(attrs={'list': 'location-list', 'autocomplete': 'off'}),
        }

    def __init__(self, *args, **kwargs):
        media = kwargs.pop('media', None)
        super().__init__(*args, **kwargs)
        if media is not None:
            # Model validation also runs outside the form, so keep the media
            # relation available while the form validates the parent hierarchy.
            if self.instance.media_id is None:
                self.instance.media = media
            qs = MediaItem.objects.filter(media=media)
            if self.instance and self.instance.pk:
                exclude_ids = {self.instance.pk}
                frontier = [self.instance.pk]
                while frontier:
                    children = MediaItem.objects.filter(parent_item_id__in=frontier).values_list('id', flat=True)
                    new = [c for c in children if c not in exclude_ids]
                    exclude_ids.update(new)
                    frontier = new
                qs = qs.exclude(pk__in=exclude_ids)
            self.fields['parent_item'].queryset = qs


class RPCDetailForm(forms.ModelForm):
    use_required_attribute = False

    class Meta:
        model = RPCDetail
        fields = ['system', 'edition', 'category']


class BookDetailForm(TOMBFormMixin, forms.ModelForm):
    iso_date_fields = ('read_date',)
    non_negative_fields = ('pages', 'publication_year', 'rating')
    use_required_attribute = False

    class Meta:
        model = BookDetail
        fields = ['author', 'isbn', 'pages', 'publisher', 'publication_year', 'read_date', 'rating']
        widgets = {
            'read_date': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
        }


class FilmDetailForm(TOMBFormMixin, forms.ModelForm):
    non_negative_fields = ('duration_minutes', 'release_year')
    use_required_attribute = False

    class Meta:
        model = FilmDetail
        fields = ['director', 'duration_minutes', 'fsk', 'studio', 'release_year']


class SerieDetailForm(TOMBFormMixin, forms.ModelForm):
    non_negative_fields = ('seasons', 'episodes', 'release_year', 'end_year')
    use_required_attribute = False

    class Meta:
        model = SerieDetail
        fields = ['creator', 'network', 'seasons', 'episodes', 'release_year', 'end_year']


class MusikDetailForm(TOMBFormMixin, forms.ModelForm):
    non_negative_fields = ('release_year',)
    use_required_attribute = False

    class Meta:
        model = MusikDetail
        fields = ['artist', 'label', 'release_year']


class BoardGameDetailForm(TOMBFormMixin, forms.ModelForm):
    non_negative_fields = ('min_players', 'max_players', 'playtime_minutes', 'min_age')
    use_required_attribute = False

    class Meta:
        model = BoardGameDetail
        fields = ['min_players', 'max_players', 'playtime_minutes', 'min_age', 'designers']


class VideospielDetailForm(TOMBFormMixin, forms.ModelForm):
    non_negative_fields = ('release_year',)
    use_required_attribute = False

    class Meta:
        model = VideospielDetail
        fields = ['platform', 'developer', 'publisher', 'release_year']


class MediaUsageForm(TOMBFormMixin, forms.ModelForm):
    iso_date_fields = ('usage_date',)

    class Meta:
        model = MediaUsage
        fields = ['usage_type', 'usage_date', 'session_info', 'participants', 'notes']
        widgets = {
            'usage_date': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'notes': forms.Textarea(attrs={'rows': 3}),
        }


class MediaLoanForm(TOMBFormMixin, forms.ModelForm):
    iso_date_fields = ('loan_date', 'due_date')

    class Meta:
        model = MediaLoan
        fields = ['borrower_name', 'borrower_contact', 'loan_date', 'due_date', 'notes']
        widgets = {
            'loan_date': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'due_date': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'notes': forms.Textarea(attrs={'rows': 3}),
        }
