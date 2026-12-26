#!/bin/bash
# TOMB Release-Skript
# Usage: ./scripts/release.sh [version]
# Erstellt Git Tag und pusht ihn zu GitHub

set -e

# Farben
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

log_info() { echo -e "${GREEN}[INFO]${NC} $1"; }
log_warn() { echo -e "${YELLOW}[WARN]${NC} $1"; }
log_error() { echo -e "${RED}[ERROR]${NC} $1"; }

# Ins Repo-Verzeichnis wechseln
cd "$(dirname "$0")/.."

# Prüfen ob Working Directory clean
if [ -n "$(git status --porcelain)" ]; then
    log_error "Working Directory hat uncommitted Änderungen:"
    git status --short
    echo ""
    log_info "Bitte zuerst committen oder stashen."
    exit 1
fi

# Letzten Tag ermitteln
LAST_TAG=$(git describe --tags --abbrev=0 2>/dev/null || echo "none")
log_info "Letzter Tag: $LAST_TAG"

# Version bestimmen
if [ -n "$1" ]; then
    VERSION="$1"
else
    # Automatisch Patch-Version erhöhen
    if [ "$LAST_TAG" = "none" ]; then
        VERSION="v0.1.0"
    else
        # v0.1.0 -> v0.1.1 (Patch erhöhen)
        VERSION=$(echo "$LAST_TAG" | awk -F. -v OFS=. '{
            if ($3 ~ /^[0-9]+$/) { $3 = $3 + 1 } else { $3 = 1 }
            print $1, $2, $3
        }')
        # v-Präfix sicherstellen
        [[ "$VERSION" != v* ]] && VERSION="v$VERSION"
    fi
    log_info "Schlage Version vor: $VERSION"
fi

# Validieren
[[ "$VERSION" != v* ]] && VERSION="v$VERSION"
if ! echo "$VERSION" | grep -qE '^v[0-9]+\.[0-9]+\.[0-9]+$'; then
    log_error "Ungültiges Versionsformat: $VERSION"
    log_info "Erwartet: vX.Y.Z (z.B. v0.2.0)"
    exit 1
fi

# Prüfen ob Tag schon existiert
if git rev-parse "$VERSION" >/dev/null 2>&1; then
    log_error "Tag $VERSION existiert bereits!"
    exit 1
fi

# Release-Nachricht
echo ""
read -p "Release-Nachricht für $VERSION: " MESSAGE
if [ -z "$MESSAGE" ]; then
    log_error "Release-Nachricht darf nicht leer sein."
    exit 1
fi

# Bestätigung
echo ""
echo "=== Release-Zusammenfassung ==="
echo "Version:  $VERSION"
echo "Nachricht: $MESSAGE"
echo "Commit:   $(git rev-parse --short HEAD)"
echo ""
read -p "Release erstellen? (Y/n) " -n 1 -r
echo
if [[ $REPLY =~ ^[Nn]$ ]]; then
    log_info "Abgebrochen."
    exit 0
fi

# Tag erstellen
git tag -a "$VERSION" -m "$MESSAGE"
log_info "Tag $VERSION erstellt"

# Pushen
log_info "Pushe Tag zu GitHub..."
git push origin "$VERSION"

# Optional: Auch main pushen falls nötig
if [ -n "$(git log origin/main..HEAD --oneline 2>/dev/null)" ]; then
    log_warn "Es gibt noch nicht gepushte Commits auf main."
    read -p "Auch main pushen? (Y/n) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Nn]$ ]]; then
        git push origin main
        log_info "Main gepusht"
    fi
fi

echo ""
echo -e "${GREEN}=== Release $VERSION erstellt ===${NC}"
echo "Siehe: https://github.com/achlys75/tomb/releases/tag/$VERSION"
