# Installation on Uberspace

English version. German: [INSTALLATION_UBERSPACE.de.md](INSTALLATION_UBERSPACE.de.md)

## Requirements

- Uberspace account (v8)
- SSH access

## Step by step

### 1. Clone the repository

```bash
git clone https://github.com/achlys75/tomb.git ~/tomb
cd ~/tomb
```

### 2. Virtual environment

```bash
python3.11 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 3. PostgreSQL database

```bash
uberspace tool postgresql database add tomb
uberspace tool postgresql user grant tomb --database tomb
```

### 4. Configuration

```bash
cp .env.example .env
nano .env
```

Set:

```
DJANGO_SECRET_KEY=<generate-with-python>
DEBUG=False
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,yourdomain.uberspace.de
CSRF_TRUSTED_ORIGINS=https://yourdomain.uberspace.de
TOMB_LANGUAGE=de

DB_NAME=<youruser>_tomb
DB_USER=<youruser>
DB_PASSWORD=<your-db-password>
DB_HOST=localhost
DB_PORT=5432
```

`TOMB_LANGUAGE` sets the binding default language to `de` or `en`. Users can
still switch languages in the UI. English is the source language; German
translations require the compiled message catalog.

### 5. Migrations

```bash
python manage.py migrate
python manage.py compilemessages
python manage.py createsuperuser
python manage.py seed_genres
python manage.py collectstatic
```

### 6. Start Gunicorn

Important: bind to `0.0.0.0`, not `127.0.0.1`!

```bash
gunicorn tomb.wsgi:application --bind 0.0.0.0:8001 --daemon
```

### 7. Configure the web backend

```bash
uberspace web backend add yourdomain.uberspace.de/ port 8001
```

Check:

```bash
uberspace web backend list
```

### 8. Test

Open https://yourdomain.uberspace.de in your browser.

## Updates, backups and releases (scripts)

The `scripts/` directory contains helper scripts for daily operation.

### Initial configuration

```bash
bash ~/tomb/scripts/install.sh
```

Asks for database name, port, domain and the default language (`de` or `en`),
then writes the configuration to `~/.tomb.conf`. It creates `.env` only if that
file is absent. For an existing `.env`, set `TOMB_LANGUAGE` manually.

### Update

```bash
~/tomb/scripts/update.sh
```

Process: version check against GitHub, database backup to `~/backups/tomb/`,
`git pull`, requirements, migrations, message compilation, static files,
Gunicorn restart, health check. On failure the script aborts and prints the backup path for a
manual rollback:

```bash
gunzip -c ~/backups/tomb/tomb_<date>.sql.gz | psql <DB_NAME>
```

Note: the backup only covers the `public` schema (Django tables).

### Release

```bash
bash ~/tomb/scripts/release.sh v0.2.1-beta.1
```

The version is explicit; the script does not increment it automatically. It
creates an annotated Git tag and pushes it. Turn it into a release on GitHub
(Releases, then Draft a new release and pick the tag).

Semantic versioning: vMAJOR.MINOR.PATCH. Test releases use an odd patch number
and a beta suffix, for example `v0.2.1-beta.1`, and must be marked as a
pre-release on GitHub. The script rejects beta versions with an even patch
number. Stable versions use the plain `vMAJOR.MINOR.PATCH` form and are also
specified explicitly.

### Genre seed list

See [genres.md](genres.md). Import with `python manage.py seed_genres`.

## Troubleshooting

### 400 Bad Request
- Check `DJANGO_ALLOWED_HOSTS` in `.env`
- The host must be listed

### 403 CSRF failed
- Check `CSRF_TRUSTED_ORIGINS` in `.env`
- It must contain `https://yourdomain.uberspace.de`

### Port already in use
- Check with `lsof -i :8001`
- Use a different port (e.g. 8002)

### Gunicorn not listening on 0.0.0.0
- Uberspace web backends require `0.0.0.0` or `::`
- `127.0.0.1` does not work!
