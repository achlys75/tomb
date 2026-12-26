#!/bin/bash
# TOMB Update-Skript für Uberspace
# Usage: ./scripts/update.sh
# Liest Konfiguration aus ~/.tomb.conf (erstellt von install.sh)

set -e

# Konfiguration laden
CONFIG_FILE="$HOME/.tomb.conf"
if [ ! -f "$CONFIG_FILE" ]; then
    echo "FEHLER: Konfiguration nicht gefunden: $CONFIG_FILE"
    echo "Bitte zuerst ./scripts/install.sh ausführen."
    exit 1
fi

source "$CONFIG_FILE"

# Farben
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

log_info() { echo -e "${GREEN}[INFO]${NC} $1"; }
log_warn() { echo -e "${YELLOW}[WARN]${NC} $1"; }
log_error() { echo -e "${RED}[ERROR]${NC} $1"; }

# 1. Backup
echo "=== Schritt 1/6: Datenbank-Backup ==="
mkdir -p "$BACKUP_DIR"
BACKUP_FILE="$BACKUP_DIR/tomb_$(date +%Y%m%d_%H%M%S).sql.gz"
log_info "Erstelle Backup: $BACKUP_FILE"
pg_dump "$DB_NAME" | gzip > "$BACKUP_FILE"
if [ $? -eq 0 ]; then
    log_info "Backup erfolgreich"
else
    log_error "Backup fehlgeschlagen! Abbruch."
    exit 1
fi

# 2. Git Status
echo ""
echo "=== Schritt 2/6: Git Status ==="
cd "$APP_DIR"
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
fi

# 3. Git Pull
echo ""
echo "=== Schritt 3/6: Git Pull ==="
log_info "Hole neueste Änderungen..."
if ! git pull; then
    log_error "Git Pull fehlgeschlagen!"
    log_info "Rollback: gunzip -c $BACKUP_FILE | psql $DB_NAME"
    exit 1
fi

# 4. Migrationen
echo ""
echo "=== Schritt 4/6: Migrationen ==="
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

# 5. Static Files
echo ""
echo "=== Schritt 5/6: Static Files ==="
python manage.py collectstatic --noinput -v 0
log_info "Static Files aktualisiert"

# 6. Server Restart
echo ""
echo "=== Schritt 6/6: Server Restart ==="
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
cd "$APP_DIR"
gunicorn tomb.wsgi:application --bind 0.0.0.0:$PORT --daemon --pid "$PID_FILE"
sleep 3

# Health Check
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
echo "Backup: $BACKUP_FILE"
