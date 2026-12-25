from django.db import models
from django.contrib.auth.models import User


class MediaType(models.TextChoices):
    RPG = 'rpg', 'Rollenspiel'
    BOOK = 'book', 'Buch'
    ROMAN = 'roman', 'Roman'
    FILM = 'film', 'Film'
    MUSIK = 'musik', 'Musik'
    BRETTSPIEL = 'brettspiel', 'Brettspiel'


class Media(models.Model):
    """Universelles Medium (RPG, Buch, Film, Musik, etc.)"""
    title = models.CharField(max_length=255, verbose_name='Titel')
    original_title = models.CharField(max_length=255, blank=True, verbose_name='Originaltitel')
    media_type = models.CharField(max_length=20, choices=MediaType.choices, verbose_name='Medientyp')
    description = models.TextField(blank=True, verbose_name='Beschreibung')
    franchise = models.CharField(max_length=255, blank=True, verbose_name='Franchise/Universum')
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name='media', verbose_name='Besitzer')
    purchase_date = models.DateField(null=True, blank=True, verbose_name='Akquisitionsdatum')
    purchase_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, verbose_name='Preis')
    location = models.CharField(max_length=255, blank=True, verbose_name='Standort')
    condition = models.CharField(max_length=50, blank=True, verbose_name='Zustand')
    is_digital = models.BooleanField(default=False, verbose_name='Digital')
    is_physical = models.BooleanField(default=True, verbose_name='Physisch')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Medium'
        verbose_name_plural = 'Medien'
    
    def __str__(self):
        return f"{self.title} ({self.get_media_type_display()})"


class RPCDetail(models.Model):
    """Spezifische Details für Rollenspiele"""
    media = models.OneToOneField(Media, on_delete=models.CASCADE, related_name='rpg_detail')
    system = models.CharField(max_length=100, verbose_name='System/Regelwerk')
    edition = models.CharField(max_length=50, blank=True, verbose_name='Edition')
    category = models.CharField(max_length=100, blank=True, verbose_name='Kategorie')
    rpggeek_id = models.CharField(max_length=50, blank=True, verbose_name='RPGGeek ID')
    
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
