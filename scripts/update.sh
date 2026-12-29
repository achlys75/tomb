#!/bin/bash
# Kontrolliertes TOMB-Update für Uberspace 8 und Legacy-Installationen
# Optionale Umgebung: TARGET_BRANCH=main, TARGET_TAG=vX.Y.Z

set -euo pipefail
umask 077

BACKUP_FILE=''
BACKUP_META=''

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
    printf 'Git-HEAD und Datenbankstand prüfen, bevor weitere Änderungen erfolgen.\n' >&2
    printf 'Nach der Fehlerbehebung denselben Update-Befehl erneut ausführen.\n' >&2
    if [ -n "$BACKUP_FILE" ]; then
        printf 'Backup und zugehörige Metadaten: %s\n' "$BACKUP_FILE" >&2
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
SYSTEMD_SERVICE="${SYSTEMD_SERVICE:-}"
SUPERVISORD_PROGRAM="${SUPERVISORD_PROGRAM:-}"
LOCK_FILE="${LOCK_FILE:-$HOME/.tomb-update.lock}"

cd "$APP_DIR"

# Der Lock liegt außerhalb des Repositories und verändert den Git-Status nicht.
command -v flock >/dev/null 2>&1 || fail 'flock wird benötigt.'
exec 9>"$LOCK_FILE"
flock -n 9 || fail 'Ein anderes TOMB-Update läuft bereits.'

if [ -n "${VENV_DIR:-}" ] && [ -f "$VENV_DIR/bin/activate" ]; then
    source "$VENV_DIR/bin/activate"
elif [ -f "$APP_DIR/venv/bin/activate" ]; then
    source "$APP_DIR/venv/bin/activate"
elif [ -f "$APP_DIR/.venv/bin/activate" ]; then
    source "$APP_DIR/.venv/bin/activate"
elif [ -f "$HOME/.venv/tomb/bin/activate" ]; then
    source "$HOME/.venv/tomb/bin/activate"
else
    fail 'Keine virtuelle Umgebung gefunden. Update vor dem Fetch abgebrochen.'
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

if [ -n "$SYSTEMD_SERVICE" ] && [ -n "$SUPERVISORD_PROGRAM" ]; then
    fail 'SYSTEMD_SERVICE und SUPERVISORD_PROGRAM nicht gleichzeitig setzen.'
fi

printf '== Git und Prozess vor dem Update ==\n'
branch=$(git branch --show-current)
printf 'Branch: %s\n' "$branch"
[ "$branch" = "$TARGET_BRANCH" ] || fail "Erwartet wird Branch $TARGET_BRANCH."
[ -z "$(git status --porcelain)" ] || fail 'Arbeitsbaum ist nicht sauber. Keine automatische Stash-Operation.'

if [ -n "$SYSTEMD_SERVICE" ]; then
    systemctl --user is-active --quiet "$SYSTEMD_SERVICE" || \
        fail "Systemd-Benutzerdienst ist nicht aktiv: $SYSTEMD_SERVICE"
elif [ -n "$SUPERVISORD_PROGRAM" ]; then
    supervisorctl status "$SUPERVISORD_PROGRAM" || \
        fail "supervisord-Programm nicht erreichbar: $SUPERVISORD_PROGRAM"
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
OLD_HEAD=$(git rev-parse --verify HEAD)
git check-ref-format "refs/heads/$TARGET_BRANCH" || fail "Ungültiger Ziel-Branch: $TARGET_BRANCH"
REMOTE_HEAD=$(git rev-parse --verify "refs/remotes/origin/${TARGET_BRANCH}^{}" 2>/dev/null) || \
    fail "Ziel-Branch nicht gefunden: origin/$TARGET_BRANCH"
TARGET_COMMIT="$REMOTE_HEAD"

if [ -n "$TARGET_TAG" ]; then
    TAG_REF="refs/tags/$TARGET_TAG"
    git check-ref-format "$TAG_REF" || fail "Ungültiger Ziel-Tag: $TARGET_TAG"
    [ "$(git cat-file -t "$TAG_REF" 2>/dev/null || true)" = 'tag' ] || \
        fail "Ziel-Tag fehlt oder ist nicht annotiert: $TARGET_TAG"
    TARGET_COMMIT=$(git rev-parse --verify "${TAG_REF}^{}" 2>/dev/null) || \
        fail "Ziel-Tag konnte nicht aufgelöst werden: $TARGET_TAG"
    git merge-base --is-ancestor "$TARGET_COMMIT" "$REMOTE_HEAD" || \
        fail "Tag $TARGET_TAG gehört nicht zu origin/$TARGET_BRANCH."
fi

# Diese Prüfungen stehen vor Backup, Merge und jeder Working-Tree-Änderung.
git merge-base --is-ancestor "$OLD_HEAD" "$TARGET_COMMIT" || \
    fail "Kein Fast-Forward von $OLD_HEAD zu $TARGET_COMMIT. Installation unverändert."
printf 'Lokal:  %s\nRemote: %s\nZiel:    %s\n' "$OLD_HEAD" "$REMOTE_HEAD" "$TARGET_COMMIT"
if [ -n "$TARGET_TAG" ]; then
    printf 'Tag:    %s (annotiert)\n' "$TARGET_TAG"
fi

read -r -p "Backup und Update auf genau $TARGET_COMMIT ausführen? (yes/no) " answer </dev/tty
[ "$answer" = 'yes' ] || fail 'Vor Backup und Git-Änderung abgebrochen.'

printf '== Datenbank-Backup ==\n'
mkdir -p "$BACKUP_DIR"
BACKUP_FILE="$BACKUP_DIR/tomb_$(date +%Y%m%d_%H%M%S)_$$.sql.gz"
BACKUP_META="${BACKUP_FILE}.meta"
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
# pg_dump creates a consistent snapshot by default, even while the database
# is in use. PostgreSQL has no pg_dump --single-transaction option; that
# option belongs to psql/pg_restore and is used separately for restores.
# https://www.postgresql.org/docs/18/app-pgdump.html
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
    rm -f "$BACKUP_FILE" "$BACKUP_META"
    BACKUP_FILE=''
    BACKUP_META=''
    fail 'Backup fehlgeschlagen.'
fi
if ! gzip -t "$BACKUP_FILE" || [ ! -s "$BACKUP_FILE" ] || [ "$(gzip -dc "$BACKUP_FILE" | wc -c)" -eq 0 ]; then
    rm -f "$BACKUP_FILE" "$BACKUP_META"
    BACKUP_FILE=''
    BACKUP_META=''
    fail 'Backup ist nicht lesbar oder leer. Die Datei wurde entfernt.'
fi
printf 'SOURCE_COMMIT=%s\nTARGET_COMMIT=%s\nTARGET_TAG=%s\nCREATED_AT_UTC=%s\nPG_DUMP_VERSION=%s\n' \
    "$OLD_HEAD" "$TARGET_COMMIT" "$TARGET_TAG" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$pg_dump_version" \
    > "$BACKUP_META"
chmod 600 "$BACKUP_FILE" "$BACKUP_META"
printf 'Backup OK: %s\nMetadaten: %s\n' "$BACKUP_FILE" "$BACKUP_META"

if [ "$OLD_HEAD" != "$TARGET_COMMIT" ]; then
    git merge --ff-only "$TARGET_COMMIT" || fail 'Fast-Forward auf den geprüften Ziel-Commit fehlgeschlagen.'
fi
[ "$(git rev-parse HEAD)" = "$TARGET_COMMIT" ] || fail 'HEAD entspricht nicht dem geprüften Ziel-Commit.'
[ -z "$(git status --porcelain)" ] || fail 'Nach dem Merge gibt es lokale Git-Änderungen.'

# Bei jedem Lauf ausführen: So repariert ein Wiederanlauf auch eine zuvor
# abgebrochene oder nur teilweise abgeschlossene Paketinstallation.
printf '== Python-Abhängigkeiten ==\n'
python -m pip install -r "$APP_DIR/requirements.txt" || fail 'Requirement-Installation fehlgeschlagen.'
python -m pip check || fail 'Python-Abhängigkeiten sind nicht konsistent.'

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
if [ -n "$SYSTEMD_SERVICE" ]; then
    systemctl --user restart "$SYSTEMD_SERVICE" || fail 'systemd-Neustart fehlgeschlagen.'
    systemctl --user is-active --quiet "$SYSTEMD_SERVICE" || fail 'Systemd-Dienst ist nach dem Neustart nicht aktiv.'
elif [ -n "$SUPERVISORD_PROGRAM" ]; then
    supervisorctl restart "$SUPERVISORD_PROGRAM" || fail 'supervisord-Neustart fehlgeschlagen.'
else
    check_gunicorn_pid "$pid"
    kill -HUP "$pid" || fail 'Gunicorn-Reload fehlgeschlagen.'
    sleep 3
    check_gunicorn_pid "$pid"
fi

http_code='000'
for attempt in 1 2 3 4 5; do
    http_code=$(curl --noproxy '*' --max-time 5 -sS -o /dev/null -w '%{http_code}' "http://127.0.0.1:${PORT}/readiness/" || true)
    [ "$http_code" = '200' ] && break
    sleep 2
done
printf 'Readiness HTTP: %s\n' "$http_code"
[ "$http_code" = '200' ] || fail 'Readiness Check einschließlich Datenbankzugriff fehlgeschlagen.'

printf '== Abschluss ==\n'
git describe --tags --exact-match HEAD 2>/dev/null || git rev-parse --short HEAD
[ -z "$(git status --porcelain)" ] || fail 'Nach dem Update gibt es unerwartete Git-Änderungen.'
printf 'Update abgeschlossen. Backup: %s\n' "$BACKUP_FILE"
