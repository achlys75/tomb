#!/bin/bash
# TOMB Release-Skript
# Usage: ./scripts/release.sh <version>
# Erstellt Git Tag und pusht ihn zu GitHub.
# Testversionen: vX.Y.Z-beta.N mit ungeradem Z.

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

# Version explizit bestimmen, damit Test- und Stable-Releases nicht
# versehentlich dieselbe Nummer oder die falsche Patch-Parität bekommen.
if [ -z "$1" ]; then
    log_error "Bitte Version explizit angeben."
    log_info "Test: vX.Y.Z-beta.N mit ungeradem Z; Stable: vX.Y.Z"
    exit 1
fi
VERSION="$1"

# Validieren
[[ "$VERSION" != v* ]] && VERSION="v$VERSION"
if ! echo "$VERSION" | grep -qE '^v[0-9]+\.[0-9]+\.[0-9]+(-beta\.[0-9]+)?$'; then
    log_error "Ungültiges Versionsformat: $VERSION"
    log_info "Erwartet: vX.Y.Z oder vX.Y.Z-beta.N (z.B. v0.2.1-beta.1)"
    exit 1
fi

# Testumgebungen verwenden ungerade Patchversionsnummern.
if [[ "$VERSION" == *-beta.* ]]; then
    PATCH=$(echo "$VERSION" | sed -E 's/^v[0-9]+\.[0-9]+\.([0-9]+)-beta\.[0-9]+$/\1/')
    if (( PATCH % 2 == 0 )); then
        log_error "Testversionen benötigen eine ungerade Patchversionsnummer: $VERSION"
        exit 1
    fi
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
