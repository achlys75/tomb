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
source venv/bin/activate
export PYTHONNOUSERSITE=1
python -m gunicorn tomb.wsgi:application --bind 0.0.0.0:8001 --daemon
```

## Modelle

- **Media**: Universelles Medium (RPG, Buch, Film, Musik, etc.)
- **RPCDetail**: Spezifische Details für Rollenspiele
- **BookDetail**: Spezifische Details für Bücher
- **MediaUsage**: Nutzungs-Tracking
- **MediaLoan**: Verleih-Verwaltung