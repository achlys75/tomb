# Installation und Betrieb auf Uberspace v8

## Erstinstallation

1. Repository klonen:

```bash
git clone https://github.com/achlys75/tomb.git ~/tomb
```

2. Installations-Skript ausführen (fragt Datenbankname, Port, Domain ab):

```bash
bash ~/tomb/scripts/install.sh
```

Das Skript schreibt die Konfiguration nach `~/.tomb.conf` und erstellt eine
`.env`-Datei. Dort `DB_PASSWORD` und optional `BGG_TOKEN`/`DISCOGS_TOKEN` eintragen.

3. Dependencies und Datenbank:

```bash
cd ~/tomb
pip install --user -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py seed_genres
```

4. Gunicorn starten (Port aus `~/.tomb.conf`, Standard 8001):

```bash
gunicorn tomb.wsgi:application --bind 0.0.0.0:8001 --daemon --pid ~/tomb/gunicorn.pid
```

5. In der Uberspace-Web-Konfiguration einen Backend-Port auf den Gunicorn-Port
routen, damit die Domain auf die Anwendung zeigt.

## Updates

```bash
~/tomb/scripts/update.sh
```

Ablauf: Versionsprüfung gegen GitHub, Datenbank-Backup nach `~/backups/tomb/`,
`git pull`, Requirements, Migrationen, Static Files, Gunicorn-Neustart, Health-Check.
Bei Fehlern bricht das Skript ab und nennt den Backup-Pfad für ein manuelles Rollback:

```bash
gunzip -c ~/backups/tomb/tomb_<datum>.sql.gz | psql <DB_NAME>
```

Hinweis: Das Backup umfasst nur das `public`-Schema (Django-Tabellen), da die
PostGIS-Schemas auf Uberspace anderen Benutzern gehören.

## Releases

Neue Version taggen (lokal oder auf dem Server mit Push-Zugang):

```bash
bash ~/tomb/scripts/release.sh v0.2.0
```

Das Skript erstellt einen annotierten Git-Tag und pusht ihn. Auf GitHub erscheint
das Release unter Releases. Semantic Versioning: vMAJOR.MINOR.PATCH.

## Genre-Grundliste

Siehe [genres.md](genres.md).
