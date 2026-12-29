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
source venv/bin/activate
export PYTHONNOUSERSITE=1
python -m gunicorn tomb.wsgi:application --bind 0.0.0.0:8001 --daemon
```

For Uberspace see [INSTALLATION_UBERSPACE.md](INSTALLATION_UBERSPACE.md).

## Models

- **Media**: universal medium (RPG, book, film, music, etc.)
- **RPCDetail**: roleplaying game specifics
- **BookDetail**: book specifics
- **MediaUsage**: usage tracking
- **MediaLoan**: loan management
