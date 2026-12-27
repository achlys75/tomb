from django.db import models
from django.contrib.auth.models import User


class MediaType(models.TextChoices):
    """Medienart (was ist es grundlegend?)"""
    BUCH = 'buch', 'Buch'
    HOERBUCH = 'hoerbuch', 'Hörbuch'
    EBOOK = 'ebook', 'E-Book'
    FILM = 'film', 'Film'
    SERIE = 'serie', 'Serie'
    MUSIK = 'musik', 'Musik'
    RPG = 'rpg', 'Pen-and-Paper-Rollenspiel'
    BRETTSPIEL = 'brettspiel', 'Brettspiel'
    VIDEOSPIEL = 'videospiel', 'Videospiel'


class Condition(models.TextChoices):
    """Zustand eines Mediums/Items"""
    OVP = 'ovp', 'OVP (originalverpackt)'
    MINT = 'mint', 'Einwandfrei'
    MINOR = 'minor', 'Kleine Mängel'
    LIGHT = 'light', 'Leicht beschädigt'
    LIMITED = 'limited', 'Eingeschränkt nutzbar'
    DEFECT = 'defect', 'Defekt'


class DRMType(models.TextChoices):
    """DRM bei digitalen Medien"""
    NONE = 'none', 'Kein DRM'
    ADOBE = 'adobe', 'Adobe DRM'
    STEAM = 'steam', 'Steam'
    GOG = 'gog', 'GOG (DRM-frei)'
    EPIC = 'epic', 'Epic Games Store'
    UPLAY = 'uplay', 'Ubisoft Connect'
    EA = 'ea', 'EA app'
    BATTLE = 'battlenet', 'Battle.net'
    AMAZON = 'amazon', 'Amazon/Kindle'
    APPLE = 'apple', 'Apple Books'
    OTHER = 'other', 'Sonstiges'


class Currency(models.TextChoices):
    """Währungen für Preisangaben"""
    EUR = 'EUR', 'Euro (EUR)'
    USD = 'USD', 'US-Dollar (USD)'
    GBP = 'GBP', 'Britisches Pfund (GBP)'
    CHF = 'CHF', 'Schweizer Franken (CHF)'
    JPY = 'JPY', 'Japanischer Yen (JPY)'


class Genre(models.Model):
    """Gattung/Genre (Many-to-Many zu Media)"""
    name = models.CharField(max_length=100, verbose_name='Name')
    parent = models.ForeignKey('self', null=True, blank=True,
                               on_delete=models.SET_NULL,
                               related_name='subgenres',
                               verbose_name='Hauptgenre')

    class Meta:
        ordering = ['name']
        verbose_name = 'Genre'
        verbose_name_plural = 'Genres'
        constraints = [
            models.UniqueConstraint(fields=['name', 'parent'], name='unique_genre_name_parent'),
        ]

    def __str__(self):
        if self.parent:
            return f"{self.parent} → {self.name}"
        return self.name


class Media(models.Model):
    """Universelles Medium (RPG, Buch, Film, Musik, etc.)"""
    title = models.CharField(max_length=255, verbose_name='Titel')
    original_title = models.CharField(max_length=255, blank=True, verbose_name='Originaltitel')
    media_type = models.CharField(max_length=20, choices=MediaType.choices, verbose_name='Medientyp')
    genres = models.ManyToManyField(Genre, blank=True, related_name='media', verbose_name='Genres')
    description = models.TextField(blank=True, verbose_name='Beschreibung')
    franchise = models.CharField(max_length=255, blank=True, verbose_name='Franchise/Universum')
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name='media', verbose_name='Besitzer')
    purchase_date = models.DateField(null=True, blank=True, verbose_name='Akquisitionsdatum')
    purchase_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, verbose_name='Preis')
    currency = models.CharField(max_length=3, choices=Currency.choices, default=Currency.EUR, verbose_name='Währung')
    location = models.CharField(max_length=255, blank=True, verbose_name='Standort')
    condition = models.CharField(max_length=20, choices=Condition.choices, blank=True, verbose_name='Zustand')
    condition_notes = models.TextField(blank=True, verbose_name='Mängel / Anmerkungen zum Zustand')
    drm = models.CharField(max_length=20, choices=DRMType.choices, blank=True, verbose_name='DRM (digital)')
    is_digital = models.BooleanField(default=False, verbose_name='Digital')
    is_physical = models.BooleanField(default=True, verbose_name='Physisch')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Medium'
        verbose_name_plural = 'Medien'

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
        BUCH = 'buch', 'Buch'
        BOX = 'box', 'Box Set'
        PDF = 'pdf', 'PDF'
        HOERBUCH_CD = 'hoerbuch_cd', 'Hörbuch-CD'
        BLURAY = 'bluray', 'Blu-ray'
        DVD = 'dvd', 'DVD'
        CD = 'cd', 'CD'
        VINYL = 'vinyl', 'Vinyl'
        KARTE = 'karte', 'Karten'
        WUERFEL = 'wuerfel', 'Würfel'
        KARTE_POSTER = 'karte_poster', 'Karte/Poster'
        MINIATUR = 'miniatur', 'Miniatur'
        SONSTIGES = 'sonstiges', 'Sonstiges'

    media = models.ForeignKey(Media, on_delete=models.CASCADE, related_name='items', verbose_name='Medium')
    parent_item = models.ForeignKey('self', null=True, blank=True,
                                     on_delete=models.CASCADE,
                                     related_name='contents',
                                     verbose_name='Enthalten in')
    item_type = models.CharField(max_length=20, choices=ItemType.choices, verbose_name='Item-Typ')
    title = models.CharField(max_length=255, verbose_name='Titel')
    description = models.TextField(blank=True, verbose_name='Beschreibung')
    location = models.CharField(max_length=255, blank=True, verbose_name='Standort')
    condition = models.CharField(max_length=20, choices=Condition.choices, blank=True, verbose_name='Zustand')
    condition_notes = models.TextField(blank=True, verbose_name='Mängel / Anmerkungen zum Zustand')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['title']
        verbose_name = 'Item'
        verbose_name_plural = 'Items'

    def __str__(self):
        return f"{self.title} ({self.get_item_type_display()})"


class RPCDetail(models.Model):
    """Spezifische Details für Rollenspiele"""
    media = models.OneToOneField(Media, on_delete=models.CASCADE, related_name='rpg_detail')
    system = models.CharField(max_length=100, verbose_name='System/Regelwerk')
    edition = models.CharField(max_length=50, blank=True, verbose_name='Edition')
    category = models.CharField(max_length=100, blank=True, verbose_name='Kategorie')

    def __str__(self):
        return f"{self.media.title} - {self.system}"


class BookDetail(models.Model):
    """Spezifische Details für Bücher"""
    media = models.OneToOneField(Media, on_delete=models.CASCADE, related_name='book_detail')
    author = models.CharField(max_length=255, verbose_name='Autor')
    isbn = models.CharField(max_length=20, blank=True, verbose_name='ISBN')
    pages = models.IntegerField(null=True, blank=True, verbose_name='Seitenzahl')
    publisher = models.CharField(max_length=255, blank=True, verbose_name='Verlag')
    publication_year = models.IntegerField(null=True, blank=True, verbose_name='Veröffentlichungsjahr')
    read_date = models.DateField(null=True, blank=True, verbose_name='Gelesen am')
    rating = models.IntegerField(null=True, blank=True, choices=[(i, i) for i in range(1, 11)], verbose_name='Bewertung (1-10)')

    def __str__(self):
        return f"{self.media.title} - {self.author}"


class FilmDetail(models.Model):
    """Spezifische Details für Filme"""
    media = models.OneToOneField(Media, on_delete=models.CASCADE, related_name='film_detail')
    director = models.CharField(max_length=255, blank=True, verbose_name='Regie')
    duration_minutes = models.IntegerField(null=True, blank=True, verbose_name='Laufzeit (Minuten)')
    fsk = models.CharField(max_length=10, blank=True, verbose_name='FSK')
    studio = models.CharField(max_length=255, blank=True, verbose_name='Studio')
    release_year = models.IntegerField(null=True, blank=True, verbose_name='Erscheinungsjahr')

    def __str__(self):
        return f"{self.media.title} - Film"


class SerieDetail(models.Model):
    """Spezifische Details für Serien"""
    media = models.OneToOneField(Media, on_delete=models.CASCADE, related_name='serie_detail')
    creator = models.CharField(max_length=255, blank=True, verbose_name='Ersteller/Showrunner')
    network = models.CharField(max_length=255, blank=True, verbose_name='Sender/Streamer')
    seasons = models.IntegerField(null=True, blank=True, verbose_name='Staffeln')
    episodes = models.IntegerField(null=True, blank=True, verbose_name='Episoden')
    release_year = models.IntegerField(null=True, blank=True, verbose_name='Startjahr')
    end_year = models.IntegerField(null=True, blank=True, verbose_name='Endjahr')

    def __str__(self):
        return f"{self.media.title} - Serie"


class MusikDetail(models.Model):
    """Spezifische Details für Musik"""
    media = models.OneToOneField(Media, on_delete=models.CASCADE, related_name='musik_detail')
    artist = models.CharField(max_length=255, verbose_name='Künstler/Band')
    label = models.CharField(max_length=255, blank=True, verbose_name='Label')
    release_year = models.IntegerField(null=True, blank=True, verbose_name='Erscheinungsjahr')

    def __str__(self):
        return f"{self.media.title} - {self.artist}"


class BoardGameDetail(models.Model):
    """Spezifische Details für Brettspiele"""
    media = models.OneToOneField(Media, on_delete=models.CASCADE, related_name='boardgame_detail')
    min_players = models.IntegerField(null=True, blank=True, verbose_name='Min. Spieler')
    max_players = models.IntegerField(null=True, blank=True, verbose_name='Max. Spieler')
    playtime_minutes = models.IntegerField(null=True, blank=True, verbose_name='Spieldauer (Minuten)')
    min_age = models.IntegerField(null=True, blank=True, verbose_name='Mindestalter')
    designers = models.CharField(max_length=255, blank=True, verbose_name='Autoren')

    def __str__(self):
        return f"{self.media.title} - Brettspiel"


class VideospielDetail(models.Model):
    """Spezifische Details für Videospiele"""
    media = models.OneToOneField(Media, on_delete=models.CASCADE, related_name='videospiel_detail')
    platform = models.CharField(max_length=100, blank=True, verbose_name='Plattform')
    developer = models.CharField(max_length=255, blank=True, verbose_name='Entwickler')
    publisher = models.CharField(max_length=255, blank=True, verbose_name='Publisher')
    release_year = models.IntegerField(null=True, blank=True, verbose_name='Erscheinungsjahr')

    def __str__(self):
        return f"{self.media.title} - {self.platform}"


class UserSettings(models.Model):
    """Benutzerspezifische Einstellungen"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='settings')
    default_currency = models.CharField(max_length=3, choices=Currency.choices,
                                        default=Currency.EUR, verbose_name='Standardwährung')

    def __str__(self):
        return f"Einstellungen von {self.user.username}"


class MediaUsage(models.Model):
    """Nutzungs-Tracking"""
    media = models.ForeignKey(Media, on_delete=models.CASCADE, related_name='usage')
    user = models.ForeignKey(User, on_delete=models.CASCADE, verbose_name='Benutzer')
    usage_type = models.CharField(max_length=20, choices=[
        ('played', 'Gespielt'),
        ('read', 'Gelesen'),
        ('watched', 'Gesehen'),
        ('listened', 'Gehört'),
    ], verbose_name='Nutzungstyp')
    usage_date = models.DateField(verbose_name='Datum')
    session_info = models.CharField(max_length=255, blank=True, verbose_name='Session-Info')
    participants = models.CharField(max_length=500, blank=True, verbose_name='Teilnehmer')
    notes = models.TextField(blank=True, verbose_name='Notizen')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-usage_date']
        verbose_name = 'Nutzung'
        verbose_name_plural = 'Nutzungen'

    def __str__(self):
        return f"{self.media.title} - {self.get_usage_type_display()} am {self.usage_date}"


class MediaLoan(models.Model):
    """Verleih-Verwaltung"""
    media = models.ForeignKey(Media, on_delete=models.CASCADE, related_name='loans')
    borrower_name = models.CharField(max_length=255, verbose_name='Entleiher')
    borrower_contact = models.CharField(max_length=255, blank=True, verbose_name='Kontakt')
    loan_date = models.DateField(verbose_name='Verleihdatum')
    due_date = models.DateField(null=True, blank=True, verbose_name='Rückgabedatum (erwartet)')
    return_date = models.DateField(null=True, blank=True, verbose_name='Rückgabedatum (tatsächlich)')
    status = models.CharField(max_length=20, choices=[
        ('out', 'Ausgeliehen'),
        ('returned', 'Zurückgegeben'),
        ('overdue', 'Überfällig'),
    ], default='out', verbose_name='Status')
    notes = models.TextField(blank=True, verbose_name='Notizen')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-loan_date']
        verbose_name = 'Verleih'
        verbose_name_plural = 'Verleihe'

    def __str__(self):
        return f"{self.media.title} an {self.borrower_name} ({self.get_status_display()})"


class ExternalSource(models.TextChoices):
    """Externe Datenquellen"""
    RPGGEEK = 'rpggeek', 'RPGGeek'
    BOARDGAMEGEEK = 'bgg', 'BoardGameGeek'
    DISCOGS = 'discogs', 'Discogs'


class ExternalReference(models.Model):
    """Verknüpfung zu externen Datenbank-Einträgen"""
    media = models.ForeignKey(Media, on_delete=models.CASCADE, related_name='external_refs', verbose_name='Medium')
    source = models.CharField(max_length=20, choices=ExternalSource.choices, verbose_name='Quelle')
    external_id = models.CharField(max_length=100, verbose_name='Externe ID')
    external_url = models.URLField(blank=True, verbose_name='Externe URL')
    last_synced = models.DateTimeField(null=True, blank=True, verbose_name='Zuletzt synchronisiert')
    sync_data = models.JSONField(default=dict, blank=True, verbose_name='Sync-Daten')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['media', 'source']
        verbose_name = 'Externe Referenz'
        verbose_name_plural = 'Externe Referenzen'

    def __str__(self):
        return f"{self.media.title} - {self.get_source_display()}: {self.external_id}"
