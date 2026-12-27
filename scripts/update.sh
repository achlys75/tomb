#!/bin/bash
# TOMB Update-Skript für Uberspace
# Usage: ./scripts/update.sh
# Liest Konfiguration aus ~/.tomb.conf (erstellt von install.sh)

set -eo pipefail

# Konfiguration laden
CONFIG_FILE="$HOME/.tomb.conf"
if [ ! -f "$CONFIG_FILE" ]; then
    echo "FEHLER: Konfiguration nicht gefunden: $CONFIG_FILE"
    echo "Bitte zuerst ./scripts/install.sh ausführen."
    exit 1
fi

source "$CONFIG_FILE"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

log_info() { echo -e "${GREEN}[INFO]${NC} $1"; }
log_warn() { echo -e "${YELLOW}[WARN]${NC} $1"; }
log_error() { echo -e "${RED}[ERROR]${NC} $1"; }
log_step() { echo -e "${BLUE}[STEP]${NC} $1"; }

cd "$APP_DIR"

# Virtual Environment aktivieren falls vorhanden
if [ -f "$APP_DIR/.venv/bin/activate" ]; then
    source "$APP_DIR/.venv/bin/activate"
    log_info "venv aktiviert: $APP_DIR/.venv"
elif [ -f "$HOME/.venv/tomb/bin/activate" ]; then
    source "$HOME/.venv/tomb/bin/activate"
    log_info "venv aktiviert: $HOME/.venv/tomb"
fi

# 0. Versionsprüfung
echo "=== Schritt 0/8: Versionsprüfung ==="
log_info "Prüfe auf Updates auf GitHub..."

git fetch origin 2>/dev/null

LOCAL_HEAD=$(git rev-parse HEAD)
REMOTE_HEAD=$(git rev-parse origin/main)
LOCAL_VERSION=$(git describe --tags --abbrev=0 2>/dev/null || echo "none")
REMOTE_VERSION=$(git describe --tags origin/main --abbrev=0 2>/dev/null || echo "none")

echo "  Lokal:  $LOCAL_VERSION ($LOCAL_HEAD)"
echo "  Remote: $REMOTE_VERSION ($REMOTE_HEAD)"

UP_TO_DATE=0
if [ "$LOCAL_HEAD" = "$REMOTE_HEAD" ]; then
    log_info "Code already up to date. Pruefe trotzdem Migrationen."
    UP_TO_DATE=1
fi

if [ "$UP_TO_DATE" = "0" ]; then
echo ""
log_step "Neue Commits:"
git log --oneline -10 "$LOCAL_HEAD..$REMOTE_HEAD"
COMMITS_BEHIND=$(git rev-list --count "$LOCAL_HEAD..$REMOTE_HEAD")
echo "  ($COMMITS_BEHIND Commits hinter origin/main)"
echo ""

read -p "Update durchführen? (Y/n) " -n 1 -r
echo
if [[ $REPLY =~ ^[Nn]$ ]]; then
    log_info "Abgebrochen."
    exit 0
fi
fi

# 1. Backup
echo ""
echo "=== Schritt 1/8: Datenbank-Backup ==="
mkdir -p "$BACKUP_DIR"
BACKUP_FILE="$BACKUP_DIR/tomb_$(date +%Y%m%d_%H%M%S).sql.gz"
log_info "Erstelle Backup: $BACKUP_FILE"
if pg_dump --schema=public --clean --if-exists "$DB_NAME" | gzip > "$BACKUP_FILE"; then
    log_info "Backup erfolgreich"
else
    log_error "Backup fehlgeschlagen! Abbruch."
    rm -f "$BACKUP_FILE"
    exit 1
fi

# 2. Git Status
echo ""
echo "=== Schritt 2/8: Git Status ==="
STASHED=0
if [ -n "$(git status --porcelain)" ]; then
    log_warn "Uncommitted Änderungen:"
    git status --short
    read -p "Trotzdem fortfahren? (y/N) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        log_error "Abgebrochen."
        exit 1
    fi
    log_info "Stashe lokale Änderungen..."
    git stash
    STASHED=1
fi

# 3. Git Pull
echo ""
echo "=== Schritt 3/8: Git Pull ==="
if [ "$UP_TO_DATE" = "0" ]; then
log_info "Hole neueste Änderungen..."
if ! git pull; then
    log_error "Git Pull fehlgeschlagen!"
    [ "$STASHED" = "1" ] && git stash pop
    log_info "Rollback: gunzip -c $BACKUP_FILE | psql $DB_NAME"
    exit 1
fi
fi

NEW_VERSION=$(git describe --tags --abbrev=0 2>/dev/null || echo "none")
log_info "Jetzt auf Version: $NEW_VERSION"

# Stash zurückholen
if [ "$STASHED" = "1" ]; then
    log_info "Hole gestashte Änderungen zurück..."
    git stash pop || log_warn "stash pop hatte Konflikte - bitte manuell prüfen"
fi

# 4. Requirements
echo ""
echo "=== Schritt 4/8: Requirements ==="
if [ -f "$APP_DIR/requirements.txt" ]; then
    log_info "Installiere Requirements..."
    pip install -q -r "$APP_DIR/requirements.txt"
    log_info "Requirements aktuell"
fi

# 5. Migrationen und Übersetzungen
echo ""
echo "=== Schritt 5/8: Migrationen und Übersetzungen ==="
PENDING=$(python manage.py showmigrations --plan 2>/dev/null | grep -c '^\[ \]' || true)
if [ "$PENDING" -gt 0 ] 2>/dev/null; then
    log_warn "$PENDING ausstehende Migrationen"
    if ! python manage.py migrate; then
        log_error "Migration fehlgeschlagen!"
        log_warn "Rollback: gunzip -c $BACKUP_FILE | psql $DB_NAME"
        exit 1
    fi
    log_info "Migrationen erfolgreich"
else
    log_info "Keine neuen Migrationen"
fi

if ! python manage.py compilemessages; then
    log_error "Übersetzungen konnten nicht kompiliert werden!"
    log_warn "Rollback: gunzip -c $BACKUP_FILE | psql $DB_NAME"
    exit 1
fi
log_info "Übersetzungen kompiliert"

# 6. Static Files
echo ""
echo "=== Schritt 6/8: Static Files ==="
python manage.py collectstatic --noinput -v 0
log_info "Static Files aktualisiert"

# 7. Server Restart
echo ""
echo "=== Schritt 7/8: Server Restart ==="
if [ -f "$PID_FILE" ]; then
    log_info "Stoppe Gunicorn (PID: $(cat $PID_FILE))..."
    kill -HUP $(cat "$PID_FILE") 2>/dev/null || true
    sleep 2
fi

if lsof -i :$PORT -t >/dev/null 2>&1; then
    log_warn "Port $PORT noch belegt, erzwinge Neustart..."
    pkill -f "gunicorn tomb.wsgi" || true
    sleep 2
fi

log_info "Starte Gunicorn auf Port $PORT..."
gunicorn tomb.wsgi:application --bind 0.0.0.0:$PORT --daemon --pid "$PID_FILE"
sleep 3

# 8. Health Check
echo ""
echo "=== Schritt 8/8: Health Check ==="
HTTP_CODE=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:$PORT/ 2>/dev/null || echo "000")
if echo "$HTTP_CODE" | grep -qE "200|301|302"; then
    log_info "Server läuft (HTTP $HTTP_CODE)"
else
    log_error "Server antwortet nicht (HTTP $HTTP_CODE)"
    log_warn "Backup: $BACKUP_FILE"
    exit 1
fi

echo ""
echo -e "${GREEN}=== Update abgeschlossen ===${NC}"
echo "Version: $NEW_VERSION"
echo "Backup:  $BACKUP_FILE"
