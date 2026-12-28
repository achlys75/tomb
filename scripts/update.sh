#!/bin/bash
# Kontrolliertes TOMB-Update für Uberspace
# Optionale Umgebung: TARGET_BRANCH=main, TARGET_TAG=vX.Y.Z

set -euo pipefail
umask 077

BACKUP_FILE=''

fail() {
    printf 'ABBRUCH: %s\n' "$*" >&2
    if [ -n "$BACKUP_FILE" ]; then
        printf 'Backup: %s\n' "$BACKUP_FILE" >&2
    fi
    trap - ERR
    exit 1
}

on_error() {
    status=$?
    printf 'ABBRUCH in Zeile %s (Status %s).\n' "$1" "$status" >&2
    if [ -n "$BACKUP_FILE" ]; then
        printf 'Backup: %s\n' "$BACKUP_FILE" >&2
    fi
    trap - ERR
    exit "$status"
}
trap 'on_error "$LINENO"' ERR

CONFIG_FILE="$HOME/.tomb.conf"
[ -f "$CONFIG_FILE" ] || fail "Konfiguration nicht gefunden: $CONFIG_FILE"
source "$CONFIG_FILE"

APP_DIR="${APP_DIR:-$HOME/tomb}"
TARGET_BRANCH="${TARGET_BRANCH:-${GIT_BRANCH:-main}}"
TARGET_TAG="${TARGET_TAG:-}"
PORT="${PORT:-8001}"
BACKUP_DIR="${BACKUP_DIR:-$HOME/backups/tomb}"
PID_FILE="${PID_FILE:-$APP_DIR/gunicorn.pid}"
SUPERVISORD_PROGRAM="${SUPERVISORD_PROGRAM:-}"

cd "$APP_DIR"

if [ -n "${VENV_DIR:-}" ] && [ -f "$VENV_DIR/bin/activate" ]; then
    source "$VENV_DIR/bin/activate"
elif [ -f "$APP_DIR/venv/bin/activate" ]; then
    source "$APP_DIR/venv/bin/activate"
elif [ -f "$APP_DIR/.venv/bin/activate" ]; then
    source "$APP_DIR/.venv/bin/activate"
elif [ -f "$HOME/.venv/tomb/bin/activate" ]; then
    source "$HOME/.venv/tomb/bin/activate"
else
    fail 'Keine virtuelle Umgebung gefunden. Update vor dem Pull abgebrochen.'
fi

check_gunicorn_pid() {
    local check_pid="$1"
    local process_args
    case "$check_pid" in
        ''|*[!0-9]*) fail "Ungültige PID in $PID_FILE." ;;
    esac
    kill -0 "$check_pid" 2>/dev/null || fail "Gunicorn-Master $check_pid läuft nicht. Neustartverfahren prüfen."
    process_args=$(ps -p "$check_pid" -o args= 2>/dev/null || true)
    case "$process_args" in
        *gunicorn*tomb.wsgi*) ;;
        *) fail "PID $check_pid gehört nicht zu einem erkennbaren TOMB-Gunicorn-Master." ;;
    esac
}

printf '== Git und Prozess vor dem Update ==\n'
branch=$(git branch --show-current)
printf 'Branch: %s\n' "$branch"
[ "$branch" = "$TARGET_BRANCH" ] || fail "Erwartet wird Branch $TARGET_BRANCH."
[ -z "$(git status --porcelain)" ] || fail 'Arbeitsbaum ist nicht sauber. Keine automatische Stash-Operation.'

if [ -n "$SUPERVISORD_PROGRAM" ]; then
    supervisorctl status "$SUPERVISORD_PROGRAM" || fail "supervisord-Programm nicht erreichbar: $SUPERVISORD_PROGRAM"
else
    [ -f "$PID_FILE" ] || fail "PID-Datei fehlt: $PID_FILE"
    pid=$(cat "$PID_FILE")
    check_gunicorn_pid "$pid"
fi

pg_dump_version=$(pg_dump --version 2>/dev/null || true)
printf 'Backup-Werkzeug: %s\n' "${pg_dump_version:-pg_dump nicht verfügbar}"
pg_dump_help=$(pg_dump --help 2>/dev/null || true)
case "$pg_dump_help" in
    *--exclude-extension*) ;;
    *) fail 'Für das PostGIS-Backup wird pg_dump mit --exclude-extension benötigt (ab PostgreSQL 17).' ;;
esac

git fetch origin --tags || fail 'Git Fetch fehlgeschlagen.'
OLD_HEAD=$(git rev-parse HEAD)
REMOTE_HEAD=$(git rev-parse "origin/$TARGET_BRANCH")
printf 'Lokal:  %s\nRemote: %s\n' "$OLD_HEAD" "$REMOTE_HEAD"

printf '== Datenbank-Backup ==\n'
mkdir -p "$BACKUP_DIR"
BACKUP_FILE="$BACKUP_DIR/tomb_$(date +%Y%m%d_%H%M%S)_$$.sql.gz"
# Django liest .env selbst. So werden dieselben DB-Parameter wie in der
# Anwendung verwendet, ohne .env als Shell-Code auszuführen oder Secrets auszugeben.
if ! python - "$BACKUP_FILE" <<'PY'
import gzip
import os
import shutil
import subprocess
import sys
from collections import deque

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'tomb.settings')
import django
django.setup()
from django.db import connection

settings = connection.settings_dict
if connection.vendor != 'postgresql':
    raise RuntimeError('Das Backup erfordert PostgreSQL.')
name = settings.get('NAME')
if not name:
    raise RuntimeError('DB_NAME fehlt.')
command = [
    'pg_dump',
    '--dbname', name,
    '--host', settings.get('HOST') or 'localhost',
    '--port', str(settings.get('PORT') or '5432'),
    '--schema', 'public',
    '--clean',
    '--if-exists',
    '--no-owner',
    '--no-privileges',
    # PostGIS workaround from the Uberspace 8 backup documentation:
    # https://u8manual.uberspace.de/database_postgresql/
    '--exclude-table', 'public.spatial_ref_sys',
    '--exclude-schema', 'tiger',
    '--exclude-schema', 'tiger_data',
    '--exclude-schema', 'topology',
    '--exclude-extension', 'postgis',
    '--exclude-extension', 'postgis_topology',
    '--exclude-extension', 'postgis_tiger_geocoder',
    '--exclude-extension', 'fuzzystrmatch',
]
if settings.get('USER'):
    command.extend(['--username', settings['USER']])
environment = os.environ.copy()
if settings.get('PASSWORD'):
    environment['PGPASSWORD'] = settings['PASSWORD']
try:
    # subprocess wuerde bei stdout=backup den rohen Dateideskriptor
    # beschreiben und die gzip-Kompression umgehen. Daher blockweise streamen.
    process = subprocess.Popen(command, stdout=subprocess.PIPE, env=environment)
    try:
        with gzip.open(sys.argv[1], 'wb') as backup:
            if process.stdout is None:
                raise RuntimeError('pg_dump stdout ist nicht verfuegbar.')
            with process.stdout:
                shutil.copyfileobj(process.stdout, backup, length=1024 * 1024)
        returncode = process.wait()
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
    if returncode != 0:
        raise RuntimeError(f'pg_dump endete mit Status {returncode}.')
    with gzip.open(sys.argv[1], 'rt', encoding='utf-8', errors='replace') as dump:
        trailer = deque(dump, maxlen=30)
    if not any('PostgreSQL database dump complete' in line for line in trailer):
        raise RuntimeError('Der Dump hat keine vollständige Endmarkierung.')
except Exception:
    try:
        os.remove(sys.argv[1])
    except FileNotFoundError:
        pass
    raise
PY
then
    rm -f "$BACKUP_FILE"
    BACKUP_FILE=''
    fail 'Backup fehlgeschlagen.'
fi
if ! gzip -t "$BACKUP_FILE" || [ ! -s "$BACKUP_FILE" ] || [ "$(gzip -dc "$BACKUP_FILE" | wc -c)" -eq 0 ]; then
    rm -f "$BACKUP_FILE"
    BACKUP_FILE=''
    fail 'Backup ist nicht lesbar oder leer. Die Datei wurde entfernt.'
fi
printf 'Backup OK: %s\n' "$BACKUP_FILE"

if [ "$OLD_HEAD" != "$REMOTE_HEAD" ]; then
    git pull --ff-only origin "$TARGET_BRANCH" || fail 'Fast-Forward-Pull fehlgeschlagen.'
fi
[ "$(git rev-parse HEAD)" = "$(git rev-parse "origin/$TARGET_BRANCH")" ] || fail 'HEAD und origin sind nicht identisch.'
if [ -n "$TARGET_TAG" ]; then
    [ "$(git describe --tags --exact-match HEAD 2>/dev/null || true)" = "$TARGET_TAG" ] || fail "HEAD ist nicht exakt Tag $TARGET_TAG."
fi
[ -z "$(git status --porcelain)" ] || fail 'Nach dem Pull gibt es lokale Git-Änderungen.'

if ! git diff --quiet "$OLD_HEAD" HEAD -- requirements.txt; then
    printf '== Requirements haben sich geändert ==\n'
    python -m pip install -r "$APP_DIR/requirements.txt" || fail 'Requirement-Installation fehlgeschlagen.'
else
    printf 'Requirements unverändert, keine Paketinstallation.\n'
fi

printf '== Umgebung und Integrität vor der Migration ==\n'
if ! python - <<'PY'
import os
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'tomb.settings')
import django
django.setup()
from django.conf import settings
from django.db import connection
database = connection.settings_dict
print('DEBUG:', settings.DEBUG)
print('DB:', connection.vendor, database.get('HOST'), database.get('PORT'), database.get('NAME'))
if settings.DEBUG is not False:
    raise RuntimeError('DEBUG muss False sein.')
if connection.vendor != 'postgresql':
    raise RuntimeError('Die produktive Anwendung erfordert PostgreSQL.')
PY
then
    fail 'Umgebungsprüfung fehlgeschlagen.'
fi
python manage.py check || fail 'Django System Check fehlgeschlagen.'
python manage.py makemigrations --check --dry-run || fail 'Modell und Migrationen sind nicht synchron.'
python manage.py check_integrity || fail 'Integritätsbefunde. Keine Migration ausführen.'

read -r -p 'Prechecks geprüft? Migration und Neustart jetzt ausführen? (yes/no) ' answer </dev/tty
[ "$answer" = 'yes' ] || fail 'Vor der Migration abgebrochen.'

printf '== Migrationen und statische Dateien ==\n'
python manage.py migrate || fail 'Migration fehlgeschlagen.'
python manage.py migrate --check || fail 'Es bleiben ausstehende Migrationen.'
python manage.py compilemessages || fail 'compilemessages fehlgeschlagen.'
python manage.py collectstatic --noinput -v 0 || fail 'collectstatic fehlgeschlagen.'

printf '== Kontrollierter Neustart ==\n'
if [ -n "$SUPERVISORD_PROGRAM" ]; then
    supervisorctl restart "$SUPERVISORD_PROGRAM" || fail 'supervisord-Neustart fehlgeschlagen.'
else
    check_gunicorn_pid "$pid"
    kill -HUP "$pid" || fail 'Gunicorn-Reload fehlgeschlagen.'
    sleep 3
    check_gunicorn_pid "$pid"
fi

http_code='000'
for attempt in 1 2 3 4 5; do
    http_code=$(curl --noproxy '*' -sS -o /dev/null -w '%{http_code}' "http://127.0.0.1:${PORT}/accounts/login/" || true)
    [ "$http_code" = '200' ] && break
    sleep 2
done
printf 'HTTP: %s\n' "$http_code"
[ "$http_code" = '200' ] || fail 'Health Check fehlgeschlagen.'

printf '== Abschluss ==\n'
git describe --tags --exact-match HEAD 2>/dev/null || git rev-parse --short HEAD
[ -z "$(git status --porcelain)" ] || fail 'Nach dem Update gibt es unerwartete Git-Änderungen.'
printf 'Update abgeschlossen. Backup: %s\n' "$BACKUP_FILE"
