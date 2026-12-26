# Generated manually for TOMB - condition choices, drm, new detail models

from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('catalog', '0001_initial'),
    ]

    operations = [
        migrations.AlterField(
            model_name='media',
            name='condition',
            field=models.CharField(blank=True, choices=[('ovp', 'OVP (originalverpackt)'), ('mint', 'Einwandfrei'), ('minor', 'Kleine Mängel'), ('light', 'Leicht beschädigt'), ('limited', 'Eingeschränkt nutzbar'), ('defect', 'Defekt')], max_length=20, verbose_name='Zustand'),
        ),
        migrations.AddField(
            model_name='media',
            name='condition_notes',
            field=models.TextField(blank=True, verbose_name='Mängel / Anmerkungen zum Zustand'),
        ),
        migrations.AddField(
            model_name='media',
            name='drm',
            field=models.CharField(blank=True, choices=[('none', 'Kein DRM'), ('adobe', 'Adobe DRM'), ('steam', 'Steam'), ('gog', 'GOG (DRM-frei)'), ('epic', 'Epic Games Store'), ('uplay', 'Ubisoft Connect'), ('ea', 'EA app'), ('battlenet', 'Battle.net'), ('amazon', 'Amazon/Kindle'), ('apple', 'Apple Books'), ('other', 'Sonstiges')], max_length=20, verbose_name='DRM (digital)'),
        ),
        migrations.AlterField(
            model_name='mediaitem',
            name='condition',
            field=models.CharField(blank=True, choices=[('ovp', 'OVP (originalverpackt)'), ('mint', 'Einwandfrei'), ('minor', 'Kleine Mängel'), ('light', 'Leicht beschädigt'), ('limited', 'Eingeschränkt nutzbar'), ('defect', 'Defekt')], max_length=20, verbose_name='Zustand'),
        ),
        migrations.AddField(
            model_name='mediaitem',
            name='condition_notes',
            field=models.TextField(blank=True, verbose_name='Mängel / Anmerkungen zum Zustand'),
        ),
        migrations.CreateModel(
            name='FilmDetail',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('director', models.CharField(blank=True, max_length=255, verbose_name='Regie')),
                ('duration_minutes', models.IntegerField(blank=True, null=True, verbose_name='Laufzeit (Minuten)')),
                ('fsk', models.CharField(blank=True, max_length=10, verbose_name='FSK')),
                ('studio', models.CharField(blank=True, max_length=255, verbose_name='Studio')),
                ('release_year', models.IntegerField(blank=True, null=True, verbose_name='Erscheinungsjahr')),
                ('media', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='film_detail', to='catalog.media')),
            ],
        ),
        migrations.CreateModel(
            name='SerieDetail',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('creator', models.CharField(blank=True, max_length=255, verbose_name='Ersteller/Showrunner')),
                ('network', models.CharField(blank=True, max_length=255, verbose_name='Sender/Streamer')),
                ('seasons', models.IntegerField(blank=True, null=True, verbose_name='Staffeln')),
                ('episodes', models.IntegerField(blank=True, null=True, verbose_name='Episoden')),
                ('release_year', models.IntegerField(blank=True, null=True, verbose_name='Startjahr')),
                ('end_year', models.IntegerField(blank=True, null=True, verbose_name='Endjahr')),
                ('media', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='serie_detail', to='catalog.media')),
            ],
        ),
        migrations.CreateModel(
            name='MusikDetail',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('artist', models.CharField(max_length=255, verbose_name='Künstler/Band')),
                ('label', models.CharField(blank=True, max_length=255, verbose_name='Label')),
                ('release_year', models.IntegerField(blank=True, null=True, verbose_name='Erscheinungsjahr')),
                ('media', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='musik_detail', to='catalog.media')),
            ],
        ),
        migrations.CreateModel(
            name='BoardGameDetail',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('min_players', models.IntegerField(blank=True, null=True, verbose_name='Min. Spieler')),
                ('max_players', models.IntegerField(blank=True, null=True, verbose_name='Max. Spieler')),
                ('playtime_minutes', models.IntegerField(blank=True, null=True, verbose_name='Spieldauer (Minuten)')),
                ('min_age', models.IntegerField(blank=True, null=True, verbose_name='Mindestalter')),
                ('designers', models.CharField(blank=True, max_length=255, verbose_name='Autoren')),
                ('media', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='boardgame_detail', to='catalog.media')),
            ],
        ),
        migrations.CreateModel(
            name='VideospielDetail',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('platform', models.CharField(blank=True, max_length=100, verbose_name='Plattform')),
                ('developer', models.CharField(blank=True, max_length=255, verbose_name='Entwickler')),
                ('publisher', models.CharField(blank=True, max_length=255, verbose_name='Publisher')),
                ('release_year', models.IntegerField(blank=True, null=True, verbose_name='Erscheinungsjahr')),
                ('media', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='videospiel_detail', to='catalog.media')),
            ],
        ),
    ]
