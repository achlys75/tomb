# Installation

English version: [INSTALLATION.md](INSTALLATION.md)

## Voraussetzungen

- Python 3.11+
- PostgreSQL 12+
- Git
- gettext mit `msgfmt` für den deutschen Nachrichtenkatalog

## Schnellstart

### 1. Repository klonen

```bash
git clone https://github.com/achlys75/tomb.git
cd tomb
```

### 2. Virtuelle Umgebung erstellen

```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Dependencies installieren

```bash
pip install -r requirements.txt
```

### 4. Konfiguration

```bash
cp .env.example .env
```

Editiere `.env` und setze:
- `DJANGO_SECRET_KEY` (generiere mit `python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"`)
- `DB_NAME`, `DB_USER`, `DB_PASSWORD` für deine PostgreSQL-Datenbank
- `DJANGO_ALLOWED_HOSTS` (deine Domain oder localhost)
- `CSRF_TRUSTED_ORIGINS` (https://deinedomain.com falls hinter Proxy)
- `TOMB_LANGUAGE`: `de` (Standard) oder `en`; Nutzer können die Sprache in der Oberfläche trotzdem umschalten

### 5. Datenbank einrichten

```bash
# PostgreSQL Datenbank erstellen
createdb tomb

# Migrationen ausführen
python manage.py migrate

# Deutsche Übersetzungen kompilieren
python manage.py compilemessages

# Superuser erstellen
python manage.py createsuperuser

# Genre-Grundliste importieren
python manage.py seed_genres
```

### 6. Static Files sammeln

```bash
python manage.py collectstatic
```

### 7. Entwicklungsserver starten

```bash
python manage.py runserver
```

Öffne http://localhost:8000 im Browser.

## Produktion (Gunicorn)

```bash
cd /pfad/zu/tomb
source venv/bin/activate
unset PYTHONPATH PYTHONUSERBASE GUNICORN_CMD_ARGS PYTHONHOME
export PYTHONNOUSERSITE=1
mkdir -p "$HOME/.local/share/tomb"
nohup "$PWD/venv/bin/python" -m gunicorn tomb.wsgi:application \
  --bind 0.0.0.0:8001 --workers 2 --pid "$PWD/gunicorn.pid" \
  >> "$HOME/.local/share/tomb/gunicorn.log" 2>&1 &
```

Das Update akzeptiert ausschließlich diese Modulform mit Optionen nach der App.
Direkte Shebang- und Skriptstarts sowie `--daemon` werden abgelehnt. Für
`PYTHONPATH`, `--pythonpath` und `GUNICORN_CMD_ARGS` gelten die strengen
Allowlist- und Kanonisierungsregeln aus
[INSTALLATION_UBERSPACE.de.md](INSTALLATION_UBERSPACE.de.md). Externe, relative,
leere und tatsächliche user-site-Pfadeinträge sowie quotierte oder
metazeichenhaltige Env-Optionen werden abgelehnt.

## Modelle

- **Media**: Universelles Medium (RPG, Buch, Film, Musik, etc.)
- **RPCDetail**: Spezifische Details für Rollenspiele
- **BookDetail**: Spezifische Details für Bücher
- **MediaUsage**: Nutzungs-Tracking
- **MediaLoan**: Verleih-Verwaltung