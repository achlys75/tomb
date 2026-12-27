#!/bin/bash
# TOMB Installations-Skript für Uberspace
# Usage: ./scripts/install.sh
# Fragt Konfiguration ab und schreibt sie nach ~/.tomb.conf

set -e

# Farben
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

log_info() { echo -e "${GREEN}[INFO]${NC} $1"; }
log_warn() { echo -e "${YELLOW}[WARN]${NC} $1"; }
log_error() { echo -e "${RED}[ERROR]${NC} $1"; }

CONFIG_FILE="$HOME/.tomb.conf"
APP_DIR="$HOME/tomb"

echo "=== TOMB Installation ==="
echo ""

# Prüfen ob schon konfiguriert
if [ -f "$CONFIG_FILE" ]; then
    log_warn "Konfiguration existiert bereits: $CONFIG_FILE"
    read -p "Überschreiben? (y/N) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        log_info "Abgebrochen."
        exit 0
    fi
fi

# 1. App-Verzeichnis
read -p "App-Verzeichnis [$APP_DIR]: " INPUT_APP_DIR
APP_DIR="${INPUT_APP_DIR:-$APP_DIR}"

# 2. Datenbank-Name
read -p "PostgreSQL Datenbankname: " DB_NAME
while [ -z "$DB_NAME" ]; do
    log_error "Datenbankname darf nicht leer sein"
    read -p "PostgreSQL Datenbankname: " DB_NAME
done

# 3. Datenbank-User
read -p "PostgreSQL User [$USER]: " DB_USER
DB_USER="${DB_USER:-$USER}"

# 4. Port
read -p "Port für Gunicorn [8001]: " PORT
PORT="${PORT:-8001}"

# 5. Domain (für ALLOWED_HOSTS)
read -p "Domain (z.B. tomb.example.com, leer für keine): " DOMAIN

# 6. Git Repository
read -p "Git Repository URL [https://github.com/achlys75/tomb.git]: " GIT_REPO
GIT_REPO="${GIT_REPO:-https://github.com/achlys75/tomb.git}"

# 7. Sprache (Standardsprache der Anwendung)
read -p "Sprache (de/en) [de]: " LANGUAGE
LANGUAGE="${LANGUAGE:-de}"
while [[ "$LANGUAGE" != "de" && "$LANGUAGE" != "en" ]]; do
    log_error "Bitte 'de' oder 'en' eingeben"
    read -p "Sprache (de/en) [de]: " LANGUAGE
    LANGUAGE="${LANGUAGE:-de}"
done

echo ""
echo "=== Zusammenfassung ==="
echo "App-Verzeichnis:  $APP_DIR"
echo "Datenbank:        $DB_NAME"
echo "DB-User:          $DB_USER"
echo "Port:             $PORT"
echo "Domain:           ${DOMAIN:-<keine>}"
echo "Git Repo:         $GIT_REPO"
echo "Sprache:           $LANGUAGE"
echo ""
read -p "Korrekt? (Y/n) " -n 1 -r
echo
if [[ $REPLY =~ ^[Nn]$ ]]; then
    log_error "Abgebrochen."
    exit 1
fi

# Config schreiben
cat > "$CONFIG_FILE" << EOF
# TOMB Konfiguration - erstellt am $(date)
APP_DIR="$APP_DIR"
DB_NAME="$DB_NAME"
DB_USER="$DB_USER"
PORT="$PORT"
DOMAIN="$DOMAIN"
GIT_REPO="$GIT_REPO"
TOMB_LANGUAGE="$LANGUAGE"
PID_FILE="$APP_DIR/gunicorn.pid"
BACKUP_DIR="$HOME/backups/tomb"
EOF

log_info "Konfiguration geschrieben: $CONFIG_FILE"

# .env erstellen falls nicht vorhanden
ENV_FILE="$APP_DIR/.env"
if [ ! -f "$ENV_FILE" ]; then
    log_info "Erstelle .env..."
    mkdir -p "$APP_DIR"
    cat > "$ENV_FILE" << EOF
DEBUG=True
DJANGO_SECRET_KEY=$(python3 -c "import secrets; print(secrets.token_urlsafe(50))")
DB_NAME=$DB_NAME
DB_USER=$DB_USER
DB_PASSWORD=
DB_HOST=localhost
DB_PORT=5432
TOMB_LANGUAGE=$LANGUAGE
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,${DOMAIN:-localhost}
CSRF_TRUSTED_ORIGINS=${DOMAIN:+https://$DOMAIN}
BGG_TOKEN=
DISCOGS_TOKEN=
EOF
    log_info ".env erstellt. Bitte DB_PASSWORD und API-Tokens eintragen."
else
    log_warn ".env existiert bereits, nicht überschrieben."
fi

echo ""
echo -e "${GREEN}=== Installation abgeschlossen ===${NC}"
echo ""
echo "Nächste Schritte:"
echo "1. .env bearbeiten: nano $ENV_FILE"
echo "2. Repository klonen (falls noch nicht geschehen):"
echo "   git clone $GIT_REPO $APP_DIR"
echo "3. Dependencies: pip install -r $APP_DIR/requirements.txt"
echo "4. Migrationen: cd $APP_DIR && python manage.py migrate"
echo "5. Superuser: python manage.py createsuperuser"
echo "6. Update-Skript nutzen: $APP_DIR/scripts/update.sh"
