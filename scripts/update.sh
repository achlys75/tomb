#!/bin/bash
# TOMB Update-Skript für Uberspace
#Usage: ./scripts/update.sh
# Führt aus: Backup → Git Pull → Migrationen → Static → Restart

set -e  # Bei Fehler abbrechen

# Konfiguration
APP_DIR="$HOME/tomb"
DB_NAME="wodanaz4_tomb"
BACKUP_DIR="$HOME/backups/tomb"
PID_FILE="$APP_DIR/gunicorn.pid"
PORT=8001

# Farben
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

log_info() { echo -e "${GREEN}[INFO]${NC} $1"; }
log_warn() { echo -e "${YELLOW}[WARN]${NC} $1"; }
log_error() { echo -e "${RED}[ERROR]${NC} $1"; }

# 1. Backup erstellen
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

# 2. Git Status prüfen
echo ""
echo "=== Schritt 2/6: Git Status ==="
cd "$APP_DIR"
if [ -n "$(git status --porcelain)" ]; then
    log_warn "Es gibt uncommitted Änderungen:"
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
git pull
if [ $? -ne 0 ]; then
    log_error "Git Pull fehlgeschlagen!"
    log_info "Stelle Backup wieder her..."
    gunzip -c "$BACKUP_FILE" | psql "$DB_NAME"
    exit 1
fi

# 4. Prüfen auf neue Migrationen
echo ""
echo "=== Schritt 4/6: Migrationen ==="
PENDING=$(python manage.py showmigrations --plan | grep -c '^[ ]' || true)
if [ "$PENDING" -gt 0 ]; then
    log_warn "$PENDING ausstehende Migrationen gefunden"
    python manage.py migrate
    if [ $? -ne 0 ]; then
        log_error "Migration fehlgeschlagen!"
        log_warn "Backup liegt unter: $BACKUP_FILE"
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

# 6. Server neu starten
echo ""
echo "=== Schritt 6/6: Server Restart ==="
if [ -f "$PID_FILE" ]; then
    log_info "Stoppe Gunicorn (PID: $(cat $PID_FILE))..."
    kill -HUP $(cat "$PID_FILE") 2>/dev/null || true
    sleep 2
fi

# Prüfen ob Port noch belegt ist (nur unser Prozess)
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
if curl -s -o /dev/null -w "%{http_code}" http://localhost:$PORT/ | grep -q "200|302|301"; then
    log_info "Server läuft!"
else
    log_error "Server antwortet nicht!"
    log_warn "Logs prüfen: tail -f ~/logs/*"
    exit 1
fi

echo ""
echo -e "${GREEN}=== Update abgeschlossen ===${NC}"
echo "Backup: $BACKUP_FILE"
