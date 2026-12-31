from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.contrib.auth.models import User
from django.utils.translation import gettext, gettext_lazy as _, get_language


class MediaType(models.TextChoices):
    """Medienart (was ist es grundlegend?)"""
    BUCH = 'buch', _('Book')
    HOERBUCH = 'hoerbuch', _('Audiobook')
    EBOOK = 'ebook', _('E-book')
    FILM = 'film', _('Film')
    SERIE = 'serie', _('Series')
    MUSIK = 'musik', _('Music')
    RPG = 'rpg', _('Pen-and-paper roleplaying game')
    BRETTSPIEL = 'brettspiel', _('Board game')
    VIDEOSPIEL = 'videospiel', _('Video game')


class Condition(models.TextChoices):
    """Zustand eines Mediums/Items"""
    OVP = 'ovp', _('OVP (original packaging)')
    MINT = 'mint', _('Mint')
    MINOR = 'minor', _('Minor defects')
    LIGHT = 'light', _('Lightly damaged')
    LIMITED = 'limited', _('Limited usability')
    DEFECT = 'defect', _('Defective')


class DRMType(models.TextChoices):
    """DRM bei digitalen Medien"""
    NONE = 'none', _('No DRM')
    ADOBE = 'adobe', _('Adobe DRM')
    STEAM = 'steam', _('Steam')
    GOG = 'gog', _('GOG (DRM-free)')
    EPIC = 'epic', _('Epic Games Store')
    UPLAY = 'uplay', _('Ubisoft Connect')
    EA = 'ea', _('EA app')
    BATTLE = 'battlenet', _('Battle.net')
    AMAZON = 'amazon', _('Amazon/Kindle')
    APPLE = 'apple', _('Apple Books')
    OTHER = 'other', _('Other')


class Currency(models.TextChoices):
    """Währungen für Preisangaben"""
    EUR = 'EUR', _('Euro (EUR)')
    USD = 'USD', _('US dollar (USD)')
    GBP = 'GBP', _('British pound (GBP)')
    CHF = 'CHF', _('Swiss franc (CHF)')
    JPY = 'JPY', _('Japanese yen (JPY)')


class Genre(models.Model):
    """Gattung/Genre (Many-to-Many zu Media)"""
    name = models.CharField(max_length=100, verbose_name=_('Name'))
    parent = models.ForeignKey('self', null=True, blank=True,
                               on_delete=models.PROTECT,
                               related_name='subgenres',
                               verbose_name=_('Parent genre'))

    class Meta:
        ordering = ['name']
        verbose_name = _('Genre')
        verbose_name_plural = _('Genres')
        constraints = [
            models.UniqueConstraint(fields=['name', 'parent'], name='unique_genre_name_parent'),
            models.UniqueConstraint(
                fields=['name'],
                condition=models.Q(parent__isnull=True),
                name='unique_root_genre_name',
            ),
            models.CheckConstraint(
                check=(
                    models.Q(parent__isnull=True)
                    | ~models.Q(parent=models.F('id'))
                ),
                name='genre_parent_not_self',
            ),
        ]

    def clean(self):
        super().clean()
        if self.parent_id is None and self.name:
            duplicates = Genre.objects.filter(
                parent__isnull=True,
                name=self.name,
            )
            if self.pk is not None:
                duplicates = duplicates.exclude(pk=self.pk)
            if duplicates.exists():
                raise ValidationError({
                    'name': _('A root genre with this name already exists.'),
                })

        if self.parent_id is None:
            return
        if self.pk is not None and self.parent_id == self.pk:
            raise ValidationError({
                'parent': _('A genre cannot be its own parent.'),
            })

        visited = {self.pk} if self.pk is not None else set()
        parent_id = self.parent_id
        while parent_id is not None:
            if parent_id in visited:
                raise ValidationError({
                    'parent': _('The genre hierarchy must not contain cycles.'),
                })
            visited.add(parent_id)
            parent = Genre.objects.filter(pk=parent_id).first()
            if parent is None:
                return
            parent_id = parent.parent_id

    def save(self, *args, **kwargs):
        # ModelForm validation alone can be bypassed by direct ORM calls.
        self.clean()
        super().save(*args, **kwargs)

    def display_name(self):
        """Return the database translation, then the curated gettext fallback."""
        language = (get_language() or 'en').split('-')[0]
        if language == 'en':
            return self.name

        prefetched = getattr(self, '_prefetched_objects_cache', {}).get('translations')
        if prefetched is not None:
            translated = next(
                (item.name for item in prefetched if item.language == language),
                '',
            )
        else:
            translated = self.translations.filter(
                language=language,
            ).values_list('name', flat=True).first()
        return translated or gettext(self.name)
    display_name.short_description = _('Name')

    def __str__(self):
        # Existing cyclic data must not break admin pages before migration 0009
        # has been applied. Walk iteratively and stop at a repeated genre.
        names = [self.display_name()]
        visited = {self.pk} if self.pk is not None else set()
        parent = self.parent
        while parent is not None:
            if parent.pk in visited:
                names.append(gettext('Cycle detected'))
                break
            visited.add(parent.pk)
            names.append(parent.display_name())
            parent = parent.parent
        return ' → '.join(reversed(names))


class GenreTranslation(models.Model):
    """Language-specific display name for a global genre."""
    genre = models.ForeignKey(
        Genre,
        on_delete=models.CASCADE,
        related_name='translations',
        verbose_name=_('Genre'),
    )
    language = models.CharField(
        max_length=5,
        choices=settings.LANGUAGES,
        verbose_name=_('Language'),
    )
    name = models.CharField(max_length=100, verbose_name=_('Translated name'))

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['genre', 'language'],
                name='unique_genre_translation_language',
            ),
        ]
        verbose_name = _('Genre translation')
        verbose_name_plural = _('Genre translations')

    def __str__(self):
        return f'{self.genre.name} ({self.language}): {self.name}'


class Media(models.Model):
    """Universelles Medium (RPG, Buch, Film, Musik, etc.)"""
    title = models.CharField(max_length=255, verbose_name=_('Title'))
    original_title = models.CharField(max_length=255, blank=True, verbose_name=_('Original title'))
    media_type = models.CharField(max_length=20, choices=MediaType.choices, verbose_name=_('Media type'))
    genres = models.ManyToManyField(Genre, blank=True, related_name='media', verbose_name=_('Genres'))
    description = models.TextField(blank=True, verbose_name=_('Description'))
    franchise = models.CharField(max_length=255, blank=True, verbose_name=_('Franchise/Universe'))
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name='media', verbose_name=_('Owner'))
    purchase_date = models.DateField(null=True, blank=True, verbose_name=_('Purchase date'))
    purchase_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, verbose_name=_('Price'))
    currency = models.CharField(max_length=3, choices=Currency.choices, default=Currency.EUR, verbose_name=_('Currency'))
    location = models.CharField(max_length=255, blank=True, verbose_name=_('Location'))
    condition = models.CharField(max_length=20, choices=Condition.choices, blank=True, verbose_name=_('Condition'))
    condition_notes = models.TextField(blank=True, verbose_name=_('Defects / condition notes'))
    drm = models.CharField(max_length=20, choices=DRMType.choices, blank=True, verbose_name=_('DRM (digital)'))
    is_digital = models.BooleanField(default=False, verbose_name=_('Digital'))
    is_physical = models.BooleanField(default=True, verbose_name=_('Physical'))
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = _('Medium')
        verbose_name_plural = _('Media')

    def save(self, *args, **kwargs):
        # E-Books sind immer digital
        if self.media_type == MediaType.EBOOK:
            self.is_digital = True
            self.is_physical = False
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.title} ({self.get_media_type_display()})"


class MediaItem(models.Model):
    """Physische/digitale Manifestation eines Mediums (Buch, Box, PDF, etc.)"""
    class ItemType(models.TextChoices):
        BUCH = 'buch', _('Book')
        BOX = 'box', _('Box Set')
        PDF = 'pdf', _('PDF')
        HOERBUCH_CD = 'hoerbuch_cd', _('Audiobook CD')
        BLURAY = 'bluray', _('Blu-ray')
        DVD = 'dvd', _('DVD')
        CD = 'cd', _('CD')
        VINYL = 'vinyl', _('Vinyl')
        KARTE = 'karte', _('Cards')
        WUERFEL = 'wuerfel', _('Dice')
        KARTE_POSTER = 'karte_poster', _('Card/Poster')
        MINIATUR = 'miniatur', _('Miniature')
        SONSTIGES = 'sonstiges', _('Other')

    media = models.ForeignKey(Media, on_delete=models.CASCADE, related_name='items', verbose_name=_('Medium'))
    parent_item = models.ForeignKey('self', null=True, blank=True,
                                     on_delete=models.CASCADE,
                                     related_name='contents',
                                     verbose_name=_('Contained in'))
    item_type = models.CharField(max_length=20, choices=ItemType.choices, verbose_name=_('Item type'))
    title = models.CharField(max_length=255, verbose_name=_('Title'))
    description = models.TextField(blank=True, verbose_name=_('Description'))
    location = models.CharField(max_length=255, blank=True, verbose_name=_('Location'))
    condition = models.CharField(max_length=20, choices=Condition.choices, blank=True, verbose_name=_('Condition'))
    condition_notes = models.TextField(blank=True, verbose_name=_('Defects / condition notes'))
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['title']
        verbose_name = _('Item')
        verbose_name_plural = _('Items')
        constraints = [
            models.CheckConstraint(
                check=(
                    models.Q(parent_item__isnull=True)
                    | ~models.Q(parent_item=models.F('id'))
                ),
                name='item_parent_not_self',
            ),
        ]

    def clean(self):
        super().clean()
        if self.pk is not None and self.media_id is not None:
            invalid_child = MediaItem.objects.filter(
                parent_item_id=self.pk,
            ).exclude(media_id=self.media_id).first()
            if invalid_child is not None:
                raise ValidationError(
                    _('Children of an item must belong to the same medium.')
                )

        parent_id = self.parent_item_id
        if parent_id is None:
            return

        if self.pk is not None and parent_id == self.pk:
            raise ValidationError({
                'parent_item': _('An item cannot be its own parent.'),
            })

        visited = {self.pk} if self.pk is not None else set()
        current_id = parent_id
        while current_id is not None:
            if current_id in visited:
                raise ValidationError({
                    'parent_item': _('The parent hierarchy must not contain cycles.'),
                })
            visited.add(current_id)
            parent = MediaItem.objects.filter(pk=current_id).first()
            if parent is None:
                # The foreign-key validation reports a missing parent.
                return
            if self.media_id is not None and parent.media_id != self.media_id:
                raise ValidationError({
                    'parent_item': _('The parent item must belong to the same medium.'),
                })
            current_id = parent.parent_item_id

    def save(self, *args, **kwargs):
        # ModelForm validation alone can be bypassed by direct ORM calls.
        # Database constraints and the PostgreSQL trigger remain authoritative.
        self.clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.title} ({self.get_item_type_display()})"


class RPCDetail(models.Model):
    """Spezifische Details für Rollenspiele"""
    media = models.OneToOneField(Media, on_delete=models.CASCADE, related_name='rpg_detail')
    system = models.CharField(max_length=100, verbose_name=_('System/ruleset'))
    edition = models.CharField(max_length=50, blank=True, verbose_name=_('Edition'))
    category = models.CharField(max_length=100, blank=True, verbose_name=_('Category'))

    def __str__(self):
        return f"{self.media.title} - {self.system}"


class BookDetail(models.Model):
    """Spezifische Details für Bücher"""
    media = models.OneToOneField(Media, on_delete=models.CASCADE, related_name='book_detail')
    author = models.CharField(max_length=255, verbose_name=_('Author'))
    isbn = models.CharField(max_length=20, blank=True, verbose_name=_('ISBN'))
    pages = models.IntegerField(null=True, blank=True, verbose_name=_('Page count'))
    publisher = models.CharField(max_length=255, blank=True, verbose_name=_('Book publisher'))
    publication_year = models.IntegerField(null=True, blank=True, verbose_name=_('Publication year'))
    read_date = models.DateField(null=True, blank=True, verbose_name=_('Read on'))
    rating = models.IntegerField(null=True, blank=True, choices=[(i, i) for i in range(1, 11)], verbose_name=_('Rating (1-10)'))

    def __str__(self):
        return f"{self.media.title} - {self.author}"


class FilmDetail(models.Model):
    """Spezifische Details für Filme"""
    media = models.OneToOneField(Media, on_delete=models.CASCADE, related_name='film_detail')
    director = models.CharField(max_length=255, blank=True, verbose_name=_('Director'))
    duration_minutes = models.IntegerField(null=True, blank=True, verbose_name=_('Runtime (minutes)'))
    fsk = models.CharField(max_length=10, blank=True, verbose_name=_('FSK'))
    studio = models.CharField(max_length=255, blank=True, verbose_name=_('Studio'))
    release_year = models.IntegerField(null=True, blank=True, verbose_name=_('Release year'))

    def __str__(self):
        return f"{self.media.title} - {gettext('Film')}"


class SerieDetail(models.Model):
    """Spezifische Details für Serien"""
    media = models.OneToOneField(Media, on_delete=models.CASCADE, related_name='serie_detail')
    creator = models.CharField(max_length=255, blank=True, verbose_name=_('Creator/Showrunner'))
    network = models.CharField(max_length=255, blank=True, verbose_name=_('Network/Streamer'))
    seasons = models.IntegerField(null=True, blank=True, verbose_name=_('Seasons'))
    episodes = models.IntegerField(null=True, blank=True, verbose_name=_('Episodes'))
    release_year = models.IntegerField(null=True, blank=True, verbose_name=_('Start year'))
    end_year = models.IntegerField(null=True, blank=True, verbose_name=_('End year'))

    def __str__(self):
        return f"{self.media.title} - {gettext('Series')}"


class MusikDetail(models.Model):
    """Spezifische Details für Musik"""
    media = models.OneToOneField(Media, on_delete=models.CASCADE, related_name='musik_detail')
    artist = models.CharField(max_length=255, verbose_name=_('Artist/Band'))
    label = models.CharField(max_length=255, blank=True, verbose_name=_('Label'))
    release_year = models.IntegerField(null=True, blank=True, verbose_name=_('Release year'))

    def __str__(self):
        return f"{self.media.title} - {self.artist}"


class BoardGameDetail(models.Model):
    """Spezifische Details für Brettspiele"""
    media = models.OneToOneField(Media, on_delete=models.CASCADE, related_name='boardgame_detail')
    min_players = models.IntegerField(null=True, blank=True, verbose_name=_('Min. players'))
    max_players = models.IntegerField(null=True, blank=True, verbose_name=_('Max. players'))
    playtime_minutes = models.IntegerField(null=True, blank=True, verbose_name=_('Playing time (minutes)'))
    min_age = models.IntegerField(null=True, blank=True, verbose_name=_('Minimum age'))
    designers = models.CharField(max_length=255, blank=True, verbose_name=_('Designers'))

    def __str__(self):
        return f"{self.media.title} - {gettext('Board game')}"


class VideospielDetail(models.Model):
    """Spezifische Details für Videospiele"""
    media = models.OneToOneField(Media, on_delete=models.CASCADE, related_name='videospiel_detail')
    platform = models.CharField(max_length=100, blank=True, verbose_name=_('Platform'))
    developer = models.CharField(max_length=255, blank=True, verbose_name=_('Developer'))
    publisher = models.CharField(max_length=255, blank=True, verbose_name=_('Publisher'))
    release_year = models.IntegerField(null=True, blank=True, verbose_name=_('Release year'))

    def __str__(self):
        return f"{self.media.title} - {self.platform}"


class UserSettings(models.Model):
    """Benutzerspezifische Einstellungen"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='settings')
    default_currency = models.CharField(max_length=3, choices=Currency.choices,
                                        default=Currency.EUR, verbose_name=_('Default currency'))

    def __str__(self):
        return gettext('Settings for %(username)s') % {'username': self.user.username}


class MediaUsage(models.Model):
    """Nutzungs-Tracking"""
    media = models.ForeignKey(Media, on_delete=models.CASCADE, related_name='usage')
    user = models.ForeignKey(User, on_delete=models.CASCADE, verbose_name=_('User'))
    usage_type = models.CharField(max_length=20, choices=[
        ('played', _('Played')),
        ('read', _('Read')),
        ('watched', _('Watched')),
        ('listened', _('Listened to')),
    ], verbose_name=_('Usage type'))
    usage_date = models.DateField(verbose_name=_('Date'))
    session_info = models.CharField(max_length=255, blank=True, verbose_name=_('Session info'))
    participants = models.CharField(max_length=500, blank=True, verbose_name=_('Participants'))
    notes = models.TextField(blank=True, verbose_name=_('Notes'))
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-usage_date']
        verbose_name = _('Usage')
        verbose_name_plural = _('Usage entries')

    def __str__(self):
        return gettext('%(title)s - %(usage_type)s on %(date)s') % {
            'title': self.media.title,
            'usage_type': self.get_usage_type_display(),
            'date': self.usage_date,
        }


class MediaLoan(models.Model):
    """Verleih-Verwaltung"""
    media = models.ForeignKey(Media, on_delete=models.CASCADE, related_name='loans')
    borrower_name = models.CharField(max_length=255, verbose_name=_('Borrower'))
    borrower_contact = models.CharField(max_length=255, blank=True, verbose_name=_('Contact'))
    loan_date = models.DateField(verbose_name=_('Loan date'))
    due_date = models.DateField(null=True, blank=True, verbose_name=_('Expected return date'))
    return_date = models.DateField(null=True, blank=True, verbose_name=_('Actual return date'))
    status = models.CharField(max_length=20, choices=[
        ('out', _('On loan')),
        ('returned', _('Returned')),
        ('overdue', _('Overdue')),
    ], default='out', verbose_name=_('Status'))
    notes = models.TextField(blank=True, verbose_name=_('Notes'))
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-loan_date']
        verbose_name = _('Loan')
        verbose_name_plural = _('Loans')
        constraints = [
            models.CheckConstraint(
                check=(
                    models.Q(due_date__isnull=True)
                    | models.Q(due_date__gte=models.F('loan_date'))
                ),
                name='loan_due_date_gte_loan_date',
            ),
            models.CheckConstraint(
                check=(
                    models.Q(return_date__isnull=True)
                    | models.Q(return_date__gte=models.F('loan_date'))
                ),
                name='loan_return_date_gte_loan_date',
            ),
            models.CheckConstraint(
                check=(
                    models.Q(status='returned', return_date__isnull=False)
                    | models.Q(
                        status__in=['out', 'overdue'],
                        return_date__isnull=True,
                    )
                ),
                name='loan_status_matches_return_date',
            ),
        ]

    def clean(self):
        super().clean()
        if self.loan_date and self.due_date and self.due_date < self.loan_date:
            raise ValidationError({
                'due_date': _('The due date must not be before the loan date.'),
            })
        if self.loan_date and self.return_date and self.return_date < self.loan_date:
            raise ValidationError({
                'return_date': _('The return date must not be before the loan date.'),
            })
        if self.status == 'returned' and self.return_date is None:
            raise ValidationError({
                'return_date': _('Returned loans must have a return date.'),
            })
        if self.status in ('out', 'overdue') and self.return_date is not None:
            raise ValidationError({
                'return_date': _('Active loans cannot have a return date.'),
            })

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return gettext('%(title)s to %(borrower)s (%(status)s)') % {
            'title': self.media.title,
            'borrower': self.borrower_name,
            'status': self.get_status_display(),
        }


class ExternalSource(models.TextChoices):
    """Externe Datenquellen"""
    RPGGEEK = 'rpggeek', _('RPGGeek')
    BOARDGAMEGEEK = 'bgg', _('BoardGameGeek')
    DISCOGS = 'discogs', _('Discogs')


class ExternalReference(models.Model):
    """Verknüpfung zu externen Datenbank-Einträgen"""
    media = models.ForeignKey(Media, on_delete=models.CASCADE, related_name='external_refs', verbose_name=_('Medium'))
    source = models.CharField(max_length=20, choices=ExternalSource.choices, verbose_name=_('Source'))
    external_id = models.CharField(max_length=100, verbose_name=_('External ID'))
    external_url = models.URLField(blank=True, verbose_name=_('External URL'))
    last_synced = models.DateTimeField(null=True, blank=True, verbose_name=_('Last synced'))
    sync_data = models.JSONField(default=dict, blank=True, verbose_name=_('Sync data'))
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['media', 'source']
        verbose_name = _('External reference')
        verbose_name_plural = _('External references')

    def __str__(self):
        return f"{self.media.title} - {self.get_source_display()}: {self.external_id}"
