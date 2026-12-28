#!/bin/bash
# TOMB Installations-Skript für Uberspace
# Usage: ./scripts/install.sh

set -eo pipefail
umask 077

fail() {
    printf 'FEHLER: %s\n' "$*" >&2
    exit 1
}

CONFIG_FILE="$HOME/.tomb.conf"
APP_DIR="$HOME/tomb"
DEFAULT_DB_USER="${USER:-$(id -un)}"
DEFAULT_DB_NAME="${DEFAULT_DB_USER}_tomb"
PYTHON_BIN="${PYTHON_BIN:-python3.14}"
GIT_BRANCH="${GIT_BRANCH:-main}"

if [ -f "$CONFIG_FILE" ]; then
    printf 'Konfiguration existiert bereits: %s\n' "$CONFIG_FILE"
    read -r -p "Überschreiben? (y/N) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        echo "Abgebrochen."
        exit 0
    fi
fi

read -r -p "App-Verzeichnis [$APP_DIR]: " INPUT_APP_DIR
APP_DIR="${INPUT_APP_DIR:-$APP_DIR}"

read -r -p "PostgreSQL Datenbankname [$DEFAULT_DB_NAME]: " DB_NAME
DB_NAME="${DB_NAME:-$DEFAULT_DB_NAME}"
while [ -z "$DB_NAME" ]; do
    read -r -p "PostgreSQL Datenbankname: " DB_NAME
done

read -r -p "PostgreSQL User [$DEFAULT_DB_USER]: " DB_USER
DB_USER="${DB_USER:-$DEFAULT_DB_USER}"
read -r -p "PostgreSQL Host [localhost]: " DB_HOST
DB_HOST="${DB_HOST:-localhost}"
read -r -p "PostgreSQL Port [5432]: " DB_PORT
DB_PORT="${DB_PORT:-5432}"

read -r -p "Port für Gunicorn [8001]: " PORT
PORT="${PORT:-8001}"
read -r -p "Domain (z.B. tomb.example.com, leer für lokale Installation): " DOMAIN
read -r -p "Git Repository [https://github.com/achlys75/tomb.git]: " GIT_REPO
GIT_REPO="${GIT_REPO:-https://github.com/achlys75/tomb.git}"

read -r -p "Sprache (de/en) [de]: " LANGUAGE
LANGUAGE="${LANGUAGE:-de}"
while [[ "$LANGUAGE" != "de" && "$LANGUAGE" != "en" ]]; do
    read -r -p "Sprache (de/en) [de]: " LANGUAGE
    LANGUAGE="${LANGUAGE:-de}"
done

read -r -p "Supervisord-Programmname (leer für manuellen Gunicorn): " SUPERVISORD_PROGRAM

printf '\n=== Zusammenfassung ===\n'
printf 'App-Verzeichnis:  %s\n' "$APP_DIR"
printf 'Datenbank:        %s@%s:%s\n' "$DB_NAME" "$DB_HOST" "$DB_PORT"
printf 'DB-User:          %s\n' "$DB_USER"
printf 'Port:             %s\n' "$PORT"
printf 'Domain:           %s\n' "${DOMAIN:-<keine>}"
printf 'Git Repo:         %s\n' "$GIT_REPO"
printf 'Git Branch:       %s\n' "$GIT_BRANCH"
printf 'Sprache:          %s\n' "$LANGUAGE"
printf 'Supervisord:      %s\n' "${SUPERVISORD_PROGRAM:-<manuell>}"
read -r -p "Korrekt? (Y/n) " -n 1 -r
echo
if [[ $REPLY =~ ^[Nn]$ ]]; then
    fail "Abgebrochen."
fi

if [ -e "$APP_DIR" ] && [ ! -d "$APP_DIR" ]; then
    fail "App-Pfad ist kein Verzeichnis: $APP_DIR"
fi
if [ -d "$APP_DIR" ] && [ -n "$(ls -A "$APP_DIR")" ]; then
    fail "App-Verzeichnis ist nicht leer: $APP_DIR"
fi

command -v "$PYTHON_BIN" >/dev/null 2>&1 || fail "Python-Interpreter nicht gefunden: $PYTHON_BIN"
mkdir -p "$(dirname "$APP_DIR")"
git clone --branch "$GIT_BRANCH" "$GIT_REPO" "$APP_DIR" || fail "Repository konnte nicht geklont werden."

"$PYTHON_BIN" -m venv "$APP_DIR/venv" || fail "virtuelle Umgebung konnte nicht erstellt werden."
source "$APP_DIR/venv/bin/activate"
python -m pip install -r "$APP_DIR/requirements.txt" || fail "Requirements konnten nicht installiert werden."

cat > "$CONFIG_FILE" << EOF
# TOMB Konfiguration
APP_DIR="$APP_DIR"
VENV_DIR="$APP_DIR/venv"
DB_NAME="$DB_NAME"
DB_USER="$DB_USER"
DB_HOST="$DB_HOST"
DB_PORT="$DB_PORT"
PORT="$PORT"
DOMAIN="$DOMAIN"
GIT_REPO="$GIT_REPO"
GIT_BRANCH="$GIT_BRANCH"
TOMB_LANGUAGE="$LANGUAGE"
SUPERVISORD_PROGRAM="$SUPERVISORD_PROGRAM"
PID_FILE="$APP_DIR/gunicorn.pid"
BACKUP_DIR="$HOME/backups/tomb"
EOF
chmod 600 "$CONFIG_FILE"

cat > "$APP_DIR/.env" << EOF
DEBUG=False
DJANGO_SECRET_KEY=$(python -c "import secrets; print(secrets.token_urlsafe(50))")
DB_NAME=$DB_NAME
DB_USER=$DB_USER
DB_PASSWORD=
DB_HOST=$DB_HOST
DB_PORT=$DB_PORT
TOMB_LANGUAGE=$LANGUAGE
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,${DOMAIN:-localhost}
CSRF_TRUSTED_ORIGINS=${DOMAIN:+https://$DOMAIN}
SESSION_COOKIE_SECURE=${DOMAIN:+True}
CSRF_COOKIE_SECURE=${DOMAIN:+True}
# HSTS und Proxy-HTTPS erst aktivieren, nachdem das Web-Backend geprüft wurde.
SECURE_HSTS_SECONDS=0
SECURE_SSL_REDIRECT=False
SECURE_PROXY_SSL_HEADER=False
BGG_TOKEN=
DISCOGS_TOKEN=
EOF
chmod 600 "$APP_DIR/.env"

cat << EOF

Installation vorbereitet.

Nächste Schritte:
1. Datenbank-Zugang in $APP_DIR/.env eintragen, falls erforderlich.
2. cd $APP_DIR && source venv/bin/activate
3. python manage.py migrate
4. python manage.py compilemessages
5. python manage.py seed_genres
6. python manage.py createsuperuser
7. python manage.py collectstatic --noinput
8. Gunicorn oder den eingetragenen supervisord-Service starten.

Danach Updates mit: $APP_DIR/scripts/update.sh
EOF
