# Generated manually for TOMB - translation-only model state

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('catalog', '0004_currency_usersettings'),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AlterField(
                    model_name='genre',
                    name='parent',
                    field=models.ForeignKey('catalog.genre', null=True, blank=True, on_delete=models.SET_NULL, related_name='subgenres', verbose_name='Parent genre'),
                ),
                migrations.AlterField(
                    model_name='media',
                    name='title',
                    field=models.CharField(max_length=255, verbose_name='Title'),
                ),
                migrations.AlterField(
                    model_name='media',
                    name='original_title',
                    field=models.CharField(max_length=255, blank=True, verbose_name='Original title'),
                ),
                migrations.AlterField(
                    model_name='media',
                    name='media_type',
                    field=models.CharField(max_length=20, choices=[('buch', 'Book'), ('hoerbuch', 'Audiobook'), ('ebook', 'E-book'), ('film', 'Film'), ('serie', 'Series'), ('musik', 'Music'), ('rpg', 'Pen-and-paper roleplaying game'), ('brettspiel', 'Board game'), ('videospiel', 'Video game')], verbose_name='Media type'),
                ),
                migrations.AlterField(
                    model_name='media',
                    name='description',
                    field=models.TextField(blank=True, verbose_name='Description'),
                ),
                migrations.AlterField(
                    model_name='media',
                    name='franchise',
                    field=models.CharField(max_length=255, blank=True, verbose_name='Franchise/Universe'),
                ),
                migrations.AlterField(
                    model_name='media',
                    name='owner',
                    field=models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='media', verbose_name='Owner'),
                ),
                migrations.AlterField(
                    model_name='media',
                    name='purchase_date',
                    field=models.DateField(null=True, blank=True, verbose_name='Purchase date'),
                ),
                migrations.AlterField(
                    model_name='media',
                    name='purchase_price',
                    field=models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, verbose_name='Price'),
                ),
                migrations.AlterField(
                    model_name='media',
                    name='currency',
                    field=models.CharField(max_length=3, choices=[('EUR', 'Euro (EUR)'), ('USD', 'US dollar (USD)'), ('GBP', 'British pound (GBP)'), ('CHF', 'Swiss franc (CHF)'), ('JPY', 'Japanese yen (JPY)')], default='EUR', verbose_name='Currency'),
                ),
                migrations.AlterField(
                    model_name='media',
                    name='location',
                    field=models.CharField(max_length=255, blank=True, verbose_name='Location'),
                ),
                migrations.AlterField(
                    model_name='media',
                    name='condition',
                    field=models.CharField(max_length=20, choices=[('ovp', 'OVP (original packaging)'), ('mint', 'Mint'), ('minor', 'Minor defects'), ('light', 'Lightly damaged'), ('limited', 'Limited usability'), ('defect', 'Defective')], blank=True, verbose_name='Condition'),
                ),
                migrations.AlterField(
                    model_name='media',
                    name='condition_notes',
                    field=models.TextField(blank=True, verbose_name='Defects / condition notes'),
                ),
                migrations.AlterField(
                    model_name='media',
                    name='drm',
                    field=models.CharField(max_length=20, choices=[('none', 'No DRM'), ('adobe', 'Adobe DRM'), ('steam', 'Steam'), ('gog', 'GOG (DRM-free)'), ('epic', 'Epic Games Store'), ('uplay', 'Ubisoft Connect'), ('ea', 'EA app'), ('battlenet', 'Battle.net'), ('amazon', 'Amazon/Kindle'), ('apple', 'Apple Books'), ('other', 'Other')], blank=True, verbose_name='DRM (digital)'),
                ),
                migrations.AlterField(
                    model_name='media',
                    name='is_physical',
                    field=models.BooleanField(default=True, verbose_name='Physical'),
                ),
                migrations.AlterModelOptions(
                    name='media',
                    options={'ordering': ['-created_at'], 'verbose_name': 'Medium', 'verbose_name_plural': 'Media'},
                ),
                migrations.AlterField(
                    model_name='mediaitem',
                    name='parent_item',
                    field=models.ForeignKey('catalog.mediaitem', null=True, blank=True, on_delete=models.CASCADE, related_name='contents', verbose_name='Contained in'),
                ),
                migrations.AlterField(
                    model_name='mediaitem',
                    name='item_type',
                    field=models.CharField(max_length=20, choices=[('buch', 'Book'), ('box', 'Box Set'), ('pdf', 'PDF'), ('hoerbuch_cd', 'Audiobook CD'), ('bluray', 'Blu-ray'), ('dvd', 'DVD'), ('cd', 'CD'), ('vinyl', 'Vinyl'), ('karte', 'Cards'), ('wuerfel', 'Dice'), ('karte_poster', 'Card/Poster'), ('miniatur', 'Miniature'), ('sonstiges', 'Other')], verbose_name='Item type'),
                ),
                migrations.AlterField(
                    model_name='mediaitem',
                    name='title',
                    field=models.CharField(max_length=255, verbose_name='Title'),
                ),
                migrations.AlterField(
                    model_name='mediaitem',
                    name='description',
                    field=models.TextField(blank=True, verbose_name='Description'),
                ),
                migrations.AlterField(
                    model_name='mediaitem',
                    name='location',
                    field=models.CharField(max_length=255, blank=True, verbose_name='Location'),
                ),
                migrations.AlterField(
                    model_name='mediaitem',
                    name='condition',
                    field=models.CharField(max_length=20, choices=[('ovp', 'OVP (original packaging)'), ('mint', 'Mint'), ('minor', 'Minor defects'), ('light', 'Lightly damaged'), ('limited', 'Limited usability'), ('defect', 'Defective')], blank=True, verbose_name='Condition'),
                ),
                migrations.AlterField(
                    model_name='mediaitem',
                    name='condition_notes',
                    field=models.TextField(blank=True, verbose_name='Defects / condition notes'),
                ),
                migrations.AlterField(
                    model_name='rpcdetail',
                    name='system',
                    field=models.CharField(max_length=100, verbose_name='System/ruleset'),
                ),
                migrations.AlterField(
                    model_name='rpcdetail',
                    name='category',
                    field=models.CharField(max_length=100, blank=True, verbose_name='Category'),
                ),
                migrations.AlterField(
                    model_name='bookdetail',
                    name='author',
                    field=models.CharField(max_length=255, verbose_name='Author'),
                ),
                migrations.AlterField(
                    model_name='bookdetail',
                    name='pages',
                    field=models.IntegerField(null=True, blank=True, verbose_name='Page count'),
                ),
                migrations.AlterField(
                    model_name='bookdetail',
                    name='publisher',
                    field=models.CharField(max_length=255, blank=True, verbose_name='Book publisher'),
                ),
                migrations.AlterField(
                    model_name='bookdetail',
                    name='publication_year',
                    field=models.IntegerField(null=True, blank=True, verbose_name='Publication year'),
                ),
                migrations.AlterField(
                    model_name='bookdetail',
                    name='read_date',
                    field=models.DateField(null=True, blank=True, verbose_name='Read on'),
                ),
                migrations.AlterField(
                    model_name='bookdetail',
                    name='rating',
                    field=models.IntegerField(null=True, blank=True, choices=[(1, 1), (2, 2), (3, 3), (4, 4), (5, 5), (6, 6), (7, 7), (8, 8), (9, 9), (10, 10)], verbose_name='Rating (1-10)'),
                ),
                migrations.AlterField(
                    model_name='filmdetail',
                    name='director',
                    field=models.CharField(max_length=255, blank=True, verbose_name='Director'),
                ),
                migrations.AlterField(
                    model_name='filmdetail',
                    name='duration_minutes',
                    field=models.IntegerField(null=True, blank=True, verbose_name='Runtime (minutes)'),
                ),
                migrations.AlterField(
                    model_name='filmdetail',
                    name='release_year',
                    field=models.IntegerField(null=True, blank=True, verbose_name='Release year'),
                ),
                migrations.AlterField(
                    model_name='seriedetail',
                    name='creator',
                    field=models.CharField(max_length=255, blank=True, verbose_name='Creator/Showrunner'),
                ),
                migrations.AlterField(
                    model_name='seriedetail',
                    name='network',
                    field=models.CharField(max_length=255, blank=True, verbose_name='Network/Streamer'),
                ),
                migrations.AlterField(
                    model_name='seriedetail',
                    name='seasons',
                    field=models.IntegerField(null=True, blank=True, verbose_name='Seasons'),
                ),
                migrations.AlterField(
                    model_name='seriedetail',
                    name='episodes',
                    field=models.IntegerField(null=True, blank=True, verbose_name='Episodes'),
                ),
                migrations.AlterField(
                    model_name='seriedetail',
                    name='release_year',
                    field=models.IntegerField(null=True, blank=True, verbose_name='Start year'),
                ),
                migrations.AlterField(
                    model_name='seriedetail',
                    name='end_year',
                    field=models.IntegerField(null=True, blank=True, verbose_name='End year'),
                ),
                migrations.AlterField(
                    model_name='musikdetail',
                    name='artist',
                    field=models.CharField(max_length=255, verbose_name='Artist/Band'),
                ),
                migrations.AlterField(
                    model_name='musikdetail',
                    name='release_year',
                    field=models.IntegerField(null=True, blank=True, verbose_name='Release year'),
                ),
                migrations.AlterField(
                    model_name='boardgamedetail',
                    name='min_players',
                    field=models.IntegerField(null=True, blank=True, verbose_name='Min. players'),
                ),
                migrations.AlterField(
                    model_name='boardgamedetail',
                    name='max_players',
                    field=models.IntegerField(null=True, blank=True, verbose_name='Max. players'),
                ),
                migrations.AlterField(
                    model_name='boardgamedetail',
                    name='playtime_minutes',
                    field=models.IntegerField(null=True, blank=True, verbose_name='Playing time (minutes)'),
                ),
                migrations.AlterField(
                    model_name='boardgamedetail',
                    name='min_age',
                    field=models.IntegerField(null=True, blank=True, verbose_name='Minimum age'),
                ),
                migrations.AlterField(
                    model_name='boardgamedetail',
                    name='designers',
                    field=models.CharField(max_length=255, blank=True, verbose_name='Designers'),
                ),
                migrations.AlterField(
                    model_name='videospieldetail',
                    name='platform',
                    field=models.CharField(max_length=100, blank=True, verbose_name='Platform'),
                ),
                migrations.AlterField(
                    model_name='videospieldetail',
                    name='developer',
                    field=models.CharField(max_length=255, blank=True, verbose_name='Developer'),
                ),
                migrations.AlterField(
                    model_name='videospieldetail',
                    name='release_year',
                    field=models.IntegerField(null=True, blank=True, verbose_name='Release year'),
                ),
                migrations.AlterField(
                    model_name='usersettings',
                    name='default_currency',
                    field=models.CharField(max_length=3, choices=[('EUR', 'Euro (EUR)'), ('USD', 'US dollar (USD)'), ('GBP', 'British pound (GBP)'), ('CHF', 'Swiss franc (CHF)'), ('JPY', 'Japanese yen (JPY)')], default='EUR', verbose_name='Default currency'),
                ),
                migrations.AlterField(
                    model_name='mediausage',
                    name='user',
                    field=models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, verbose_name='User'),
                ),
                migrations.AlterField(
                    model_name='mediausage',
                    name='usage_type',
                    field=models.CharField(max_length=20, choices=[('played', 'Played'), ('read', 'Read'), ('watched', 'Watched'), ('listened', 'Listened to')], verbose_name='Usage type'),
                ),
                migrations.AlterField(
                    model_name='mediausage',
                    name='usage_date',
                    field=models.DateField(verbose_name='Date'),
                ),
                migrations.AlterField(
                    model_name='mediausage',
                    name='session_info',
                    field=models.CharField(max_length=255, blank=True, verbose_name='Session info'),
                ),
                migrations.AlterField(
                    model_name='mediausage',
                    name='participants',
                    field=models.CharField(max_length=500, blank=True, verbose_name='Participants'),
                ),
                migrations.AlterField(
                    model_name='mediausage',
                    name='notes',
                    field=models.TextField(blank=True, verbose_name='Notes'),
                ),
                migrations.AlterModelOptions(
                    name='mediausage',
                    options={'ordering': ['-usage_date'], 'verbose_name': 'Usage', 'verbose_name_plural': 'Usage entries'},
                ),
                migrations.AlterField(
                    model_name='medialoan',
                    name='borrower_name',
                    field=models.CharField(max_length=255, verbose_name='Borrower'),
                ),
                migrations.AlterField(
                    model_name='medialoan',
                    name='borrower_contact',
                    field=models.CharField(max_length=255, blank=True, verbose_name='Contact'),
                ),
                migrations.AlterField(
                    model_name='medialoan',
                    name='loan_date',
                    field=models.DateField(verbose_name='Loan date'),
                ),
                migrations.AlterField(
                    model_name='medialoan',
                    name='due_date',
                    field=models.DateField(null=True, blank=True, verbose_name='Expected return date'),
                ),
                migrations.AlterField(
                    model_name='medialoan',
                    name='return_date',
                    field=models.DateField(null=True, blank=True, verbose_name='Actual return date'),
                ),
                migrations.AlterField(
                    model_name='medialoan',
                    name='status',
                    field=models.CharField(max_length=20, choices=[('out', 'On loan'), ('returned', 'Returned'), ('overdue', 'Overdue')], default='out', verbose_name='Status'),
                ),
                migrations.AlterField(
                    model_name='medialoan',
                    name='notes',
                    field=models.TextField(blank=True, verbose_name='Notes'),
                ),
                migrations.AlterModelOptions(
                    name='medialoan',
                    options={'ordering': ['-loan_date'], 'verbose_name': 'Loan', 'verbose_name_plural': 'Loans'},
                ),
                migrations.AlterField(
                    model_name='externalreference',
                    name='source',
                    field=models.CharField(max_length=20, choices=[('rpggeek', 'RPGGeek'), ('bgg', 'BoardGameGeek'), ('discogs', 'Discogs')], verbose_name='Source'),
                ),
                migrations.AlterField(
                    model_name='externalreference',
                    name='external_id',
                    field=models.CharField(max_length=100, verbose_name='External ID'),
                ),
                migrations.AlterField(
                    model_name='externalreference',
                    name='external_url',
                    field=models.URLField(blank=True, verbose_name='External URL'),
                ),
                migrations.AlterField(
                    model_name='externalreference',
                    name='last_synced',
                    field=models.DateTimeField(null=True, blank=True, verbose_name='Last synced'),
                ),
                migrations.AlterField(
                    model_name='externalreference',
                    name='sync_data',
                    field=models.JSONField(default=dict, blank=True, verbose_name='Sync data'),
                ),
                migrations.AlterModelOptions(
                    name='externalreference',
                    options={'verbose_name': 'External reference', 'verbose_name_plural': 'External references'},
                ),
            ],
        ),
    ]
