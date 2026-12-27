# Installation auf Uberspace

English version: [INSTALLATION_UBERSPACE.md](INSTALLATION_UBERSPACE.md)

## Voraussetzungen

- Uberspace Account (v8)
- SSH-Zugang

## Schritt-für-Schritt

### 1. Repository klonen

```bash
git clone https://github.com/achlys75/tomb.git ~/tomb
cd ~/tomb
```

### 2. Virtuelle Umgebung

```bash
python3.11 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 3. PostgreSQL Datenbank

```bash
# Zusätzliche Datenbank für Tomb erstellen
uberspace tool postgresql database add tomb

# Kredit geben
uberspace tool postgresql user grant tomb --database tomb
```

### 4. Konfiguration

```bash
cp .env.example .env
nano .env
```

Setze:

```
DJANGO_SECRET_KEY=<generiere-mit-python>
DEBUG=False
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,deinedomain.uberspace.de
CSRF_TRUSTED_ORIGINS=https://deinedomain.uberspace.de

DB_NAME=<deinuser>_tomb
DB_USER=<deinuser>
DB_PASSWORD=<dein-db-passwort>
DB_HOST=localhost
DB_PORT=5432
```

### 5. Migrationen

```bash
python manage.py migrate
python manage.py createsuperuser
python manage.py seed_genres
python manage.py collectstatic
```

### 6. Gunicorn starten

Wichtig: Binde auf `0.0.0.0`, nicht `127.0.0.1`!

```bash
gunicorn tomb.wsgi:application --bind 0.0.0.0:8001 --daemon
```

### 7. Web-Backend konfigurieren

```bash
uberspace web backend add deinedomain.uberspace.de/ port 8001
```

Prüfe:

```bash
uberspace web backend list
```

### 8. Test

Öffne https://deinedomain.uberspace.de im Browser.

## Troubleshooting

### 400 Bad Request
- Prüfe `DJANGO_ALLOWED_HOSTS` in `.env`
- Host muss in der Liste stehen

### 403 CSRF Failed
- Prüfe `CSRF_TRUSTED_ORIGINS` in `.env`
- Muss `https://deinedomain.uberspace.de` enthalten

### Port bereits belegt
- Prüfe mit `lsof -i :8001`
- Verwende anderen Port (z.B. 8002)

### Gunicorn lauscht nicht auf 0.0.0.0
- Uberspace Web-Backends erfordern `0.0.0.0` oder `::`
- `127.0.0.1` funktioniert nicht!
## Updates, Backups und Releases (Skripte)

Für den laufenden Betrieb gibt es Skripte unter `scripts/`.

### Erstkonfiguration

```bash
bash ~/tomb/scripts/install.sh
```

Das Skript fragt Datenbankname, Port und Domain ab und schreibt die
Konfiguration nach `~/.tomb.conf`. Eine vorhandene `.env` wird nicht
überschrieben.

### Update

```bash
~/tomb/scripts/update.sh
```

Ablauf: Versionsprüfung gegen GitHub, Datenbank-Backup nach `~/backups/tomb/`,
`git pull`, Requirements, Migrationen, Static Files, Gunicorn-Neustart,
Health-Check. Bei Fehlern bricht das Skript ab und nennt den Backup-Pfad für
ein manuelles Rollback:

```bash
gunzip -c ~/backups/tomb/tomb_<datum>.sql.gz | psql <DB_NAME>
```

Hinweis: Das Backup umfasst nur das `public`-Schema (Django-Tabellen).

### Release

```bash
bash ~/tomb/scripts/release.sh v0.2.0
```

Erstellt einen annotierten Git-Tag und pusht ihn. Auf GitHub wird daraus ein
Release erzeugt (Releases → Draft a new release → Tag auswählen).
Semantic Versioning: vMAJOR.MINOR.PATCH.

### Genre-Grundliste

Siehe [genres.de.md](genres.de.md). Import mit `python manage.py seed_genres`.
