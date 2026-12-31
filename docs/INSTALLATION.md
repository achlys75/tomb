# Installation

English version. German: [INSTALLATION.de.md](INSTALLATION.de.md)

## Requirements

- Python 3.11+
- PostgreSQL 12+
- Git
- gettext with `msgfmt` for the German message catalog

## Quick start

### 1. Clone the repository

```bash
git clone https://github.com/achlys75/tomb.git
cd tomb
```

### 2. Create a virtual environment

```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configuration

```bash
cp .env.example .env
```

Edit `.env` and set:
- `DJANGO_SECRET_KEY` (generate with `python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"`)
- `DB_NAME`, `DB_USER`, `DB_PASSWORD` for your PostgreSQL database
- `DJANGO_ALLOWED_HOSTS` (your domain or localhost)
- `CSRF_TRUSTED_ORIGINS` (`https://yourdomain.com` if behind a proxy)
- `TOMB_LANGUAGE`: `de` (default) or `en`; users can still switch languages in the UI

### 5. Set up the database

```bash
# Create the PostgreSQL database
createdb tomb

# Run migrations
python manage.py migrate

# Compile the German translations
python manage.py compilemessages

# Create a superuser
python manage.py createsuperuser

# Import the genre seed list
python manage.py seed_genres
```

### 6. Collect static files

```bash
python manage.py collectstatic
```

### 7. Start the development server

```bash
python manage.py runserver
```

Open http://localhost:8000 in your browser.

## Production (Gunicorn)

```bash
cd /path/to/tomb
source venv/bin/activate
unset PYTHONPATH PYTHONUSERBASE GUNICORN_CMD_ARGS PYTHONHOME
export PYTHONNOUSERSITE=1
mkdir -p "$HOME/.local/share/tomb"
nohup "$PWD/venv/bin/python" -m gunicorn tomb.wsgi:application \
  --bind 0.0.0.0:8001 --workers 2 --pid "$PWD/gunicorn.pid" \
  >> "$HOME/.local/share/tomb/gunicorn.log" 2>&1 &
```

The update accepts only this module form with options after the app. Direct
shebang and script starts as well as `--daemon` are rejected. `PYTHONPATH`,
`--pythonpath`, and `GUNICORN_CMD_ARGS` are subject to the strict allowlist and
canonicalization rules in [INSTALLATION_UBERSPACE.md](INSTALLATION_UBERSPACE.md).
External, relative, empty, and actual user-site path entries, as well as quoted
environment options or options containing metacharacters, are rejected.

For Uberspace see [INSTALLATION_UBERSPACE.md](INSTALLATION_UBERSPACE.md).

## Models

- **Media**: universal medium (RPG, book, film, music, etc.)
- **RPCDetail**: roleplaying game specifics
- **BookDetail**: book specifics
- **MediaUsage**: usage tracking
- **MediaLoan**: loan management
