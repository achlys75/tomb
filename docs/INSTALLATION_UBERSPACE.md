# Installation on Uberspace

German: [INSTALLATION_UBERSPACE.de.md](INSTALLATION_UBERSPACE.de.md)

## Requirements

- Uberspace account on version 8 and SSH access
- Python 3.11 or newer
- PostgreSQL database and database user
- Gettext with `msgfmt` for `compilemessages`
- For updates: a clean Git working tree on the intended branch

## Fresh installation with the install script

The script is intended for a new, empty application directory. It clones the
repository, creates `venv` inside the application directory, writes
`~/.tomb.conf`, and creates a new `.env` with `DEBUG=False` and a random secret
key. It does not delete an existing installation and does not configure a
supervisord service.

Create the PostgreSQL database first using the Uberspace documentation, then run:

```bash
curl -fsSL https://raw.githubusercontent.com/achlys75/tomb/main/scripts/install.sh -o "$HOME/tomb-install.sh"
bash "$HOME/tomb-install.sh"
```

The default interpreter is `python3.14`. Override it when needed:

```bash
PYTHON_BIN=python3.12 bash "$HOME/tomb-install.sh"
```

`GIT_BRANCH` and the matching raw URL can be used for a test branch. Use `main`
for production. The script prints the remaining initialization steps. Database
credentials belong in `.env`, not in `~/.tomb.conf`.

## Manual or existing installation

### 1. Repository and virtual environment

```bash
git clone https://github.com/achlys75/tomb.git ~/tomb
cd ~/tomb
python3.14 -m venv venv
source venv/bin/activate
python -m pip install -r requirements.txt
```

### 2. PostgreSQL database

```bash
uberspace tool postgresql database add "${USER}_tomb"
uberspace tool postgresql database list
```

Additional databases must start with the Uberspace username. The default
database and user are both named like the account. The corresponding PostgreSQL
password is stored in `~/.pgpass`. Use the actual names and password in the
configuration below.

### 3. Configure the environment

```bash
cp .env.example .env
chmod 600 .env
python -c "import secrets; print(secrets.token_urlsafe(50))"
```

Put the generated value in `.env` as `DJANGO_SECRET_KEY`. The key is mandatory;
there is no insecure fallback. Set at least:

```bash
DEBUG=False
DJANGO_SECRET_KEY=<generated-key>
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,yourdomain.uberspace.de
CSRF_TRUSTED_ORIGINS=https://yourdomain.uberspace.de
TOMB_LANGUAGE=de

DB_NAME=<youruser>_tomb
DB_USER=<youruser>
DB_PASSWORD=<your-db-password>
DB_HOST=localhost
DB_PORT=5432
```

`TOMB_LANGUAGE` sets the default language to `de` or `en`. Users can still switch
languages in the UI.

Secure session and CSRF cookies are available for HTTPS. Enable
`SECURE_SSL_REDIRECT`, `SECURE_PROXY_SSL_HEADER`, and `SECURE_HSTS_SECONDS` only
after verifying how the Uberspace web backend handles `X-Forwarded-Proto`.
Incorrect proxy settings can cause redirect loops or missing HSTS. HTTPS
redirection can instead be handled by the web server.

### 4. Create the update configuration

`scripts/update.sh` requires `~/.tomb.conf`:

```bash
cat > "$HOME/.tomb.conf" <<'EOF'
APP_DIR="$HOME/tomb"
VENV_DIR="$HOME/tomb/venv"
GIT_BRANCH="main"
DB_NAME="<youruser>_tomb"
DB_USER="<youruser>"
DB_HOST="localhost"
DB_PORT="5432"
PORT="8001"
PID_FILE="$HOME/tomb/gunicorn.pid"
BACKUP_DIR="$HOME/backups/tomb"
SUPERVISORD_PROGRAM=""
EOF
chmod 600 "$HOME/.tomb.conf"
```

Keep `DB_PASSWORD` only in `.env`. For supervisord, enter the actual program name;
`PID_FILE` is then unnecessary. Restrict the file with
`chmod 600 ~/.tomb.conf`.

### 5. Initialize the database and static files

```bash
cd ~/tomb
source venv/bin/activate
python manage.py check
python manage.py migrate
python manage.py migrate --check
python manage.py compilemessages
python manage.py seed_genres
python manage.py createsuperuser
python manage.py collectstatic --noinput
```

`seed_genres` adds the curated list. `reset_genres` is destructive: it deletes all
genres and their media assignments. Use it only after a backup and explicit
confirmation.

### 6. Start Gunicorn

For a manual installation with a PID file:

```bash
cd ~/tomb
source venv/bin/activate
gunicorn tomb.wsgi:application --bind 0.0.0.0:8001 --daemon --pid "$HOME/tomb/gunicorn.pid"
```

Alternatively, use an existing supervisord service. The install script does not
create supervisord configuration.

### 7. Configure the web backend and verify

```bash
uberspace web backend add yourdomain.uberspace.de/ port 8001
uberspace web backend list
curl --noproxy '*' -i http://127.0.0.1:8001/accounts/login/
```

Expect HTTP 200. Then open https://yourdomain.uberspace.de in a browser.

## Updates

From version 0.1.3 onward:

```bash
cd ~/tomb
bash scripts/update.sh
```

To verify an exact release tag:

```bash
TARGET_TAG=v0.1.3 bash ~/tomb/scripts/update.sh
```

For the first update to 0.1.3, download the new script directly from the release
so that the old update procedure is not used:

```bash
curl -fsSL https://raw.githubusercontent.com/achlys75/tomb/v0.1.3/scripts/update.sh -o /tmp/tomb-update.sh
TARGET_TAG=v0.1.3 bash /tmp/tomb-update.sh
```

The backup requires `pg_dump` with the `--exclude-extension` option, available
since PostgreSQL 17. On Uberspace 8, use the version provided by the manual;
the manual currently specifies PostgreSQL 18. The script checks for this option
before `git fetch` and aborts with a clear error if it is unavailable.
Run `pg_dump --version` to display the installed version.

The script performs these controlled steps:

1. Check the branch, clean working tree, virtual environment, application process,
   and `pg_dump` capabilities.
2. Fetch from Git without stashing local changes.
3. Back up the public database schema with all configured connection parameters to
   `~/backups/tomb/` and validate gzip integrity, content, and the dump completion marker.
4. Perform only a fast-forward pull and optionally verify the exact tag.
5. Install requirements only when they changed.
6. Check `DEBUG=False`, PostgreSQL, Django checks, migration consistency, and data
   integrity before migrating.
7. Only after explicitly entering `yes`, migrate, compile translations and static
   files, and reload the configured supervisord service or exactly the PID from
   `PID_FILE`.
8. Check the local login endpoint. There is no `pkill` and no automatic rollback.

On failure, stop, record the error and backup path, and inspect the actual Git,
database, and process state before any further intervention.

## Backup restoration

The update backup contains only the `public` schema, including the
`django_migrations` table. It does not contain `.env`, the virtual environment,
uploaded media, or a complete server backup.

On Uberspace, the automatically installed PostGIS objects are excluded from the
dump following the official backup guide. The target database must therefore
already contain these extensions. The backup is intended for restoration on a
compatible Uberspace system, not as a complete dump for an arbitrary empty
database server.

Because `pg_dump --clean --if-exists` includes drop statements, restoration is
destructive and must use the matching source code version:

1. Stop the application in a controlled manner.
2. Verify the backup and target database unambiguously.
3. Check out the Git tag matching the backup and install its requirements.
4. Restore the SQL file with `ON_ERROR_STOP=1` and all database parameters.
5. Verify the migration state, application startup, and login.

Example for step 4 after loading the configuration:

```bash
gunzip -c <backup-file> | psql -v ON_ERROR_STOP=1 \
  --dbname="$DB_NAME" --host="${DB_HOST:-localhost}" \
  --port="${DB_PORT:-5432}" --username="$DB_USER"
```

Before using 0.1.3 in production for the first time, rehearse both update and
restoration on a PostgreSQL test system with a copy of the data.

## Releases

```bash
bash ~/tomb/scripts/release.sh v0.1.3
```

The version is explicit. Stable releases use `vMAJOR.MINOR.PATCH`. Test releases
use an odd patch number and a beta suffix, for example `v0.2.1-beta.1`, and must
be marked as pre-releases on GitHub.

Before releasing, merge the pull request, update `main`, and complete acceptance.
The script creates and pushes an annotated tag. Create the GitHub release from
that tag in the web interface.

## Troubleshooting

### 400 Bad Request

- Check `DJANGO_ALLOWED_HOSTS` in `.env`.
- The external hostname must be listed.

### 403 CSRF failed

- `CSRF_TRUSTED_ORIGINS` must contain `https://yourdomain.uberspace.de`.
- Check HTTPS and proxy headers when secure cookies are enabled.

### Port already in use

- Check with `lsof -i :8001` and configure another port if needed.
- The update script does not kill unrelated processes.

### Gunicorn is not listening on 0.0.0.0

- Uberspace web backends require `0.0.0.0` or `::`.
- The local health check against `127.0.0.1` also works when bound to `0.0.0.0`.

### Update aborts before the pull

- The usual causes are a dirty working tree, missing virtual environment,
  missing PID file, or a process that is not running.
- Do not automatically stash or overwrite local changes.

## Sources

- [Uberspace 8: PostgreSQL, credentials, and dumps](https://u8manual.uberspace.de/database_postgresql/)
- [Uberspace 8: Web backends](https://u8manual.uberspace.de/web_backends/)
- [Uberspace 8: Python and virtual environments](https://u8manual.uberspace.de/lang_python/)

## Genre seed list

See [genres.md](genres.md). Import with `python manage.py seed_genres`.
