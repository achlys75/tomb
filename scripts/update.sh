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
UPDATE_STATE_FILE="${UPDATE_STATE_FILE:-$BACKUP_DIR/.tomb-update-state}"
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

# Die aktivierte Umgebung ist die Referenz für Installation und Laufzeitprüfung.
# Den unveränderten Pfad zusätzlich behalten, damit auch symlinkte venv-Pfade
# im Startbefehl eindeutig zugeordnet werden können.
ACTIVATED_VENV_DIR="${VIRTUAL_ENV:-}"
[ -n "$ACTIVATED_VENV_DIR" ] || fail 'Aktivierte venv konnte nicht bestimmt werden. Update vor dem Fetch abgebrochen.'
if ! ACTIVE_VENV_DIR=$(cd "$ACTIVATED_VENV_DIR" && pwd -P); then
    fail "Aktivierte venv ist nicht auffindbar: $ACTIVATED_VENV_DIR"
fi

python_path_in_active_venv() {
    local candidate="$1"
    [ -n "$candidate" ] || return 1
    case "$candidate" in
        "$ACTIVATED_VENV_DIR"/*|"$ACTIVE_VENV_DIR"/*) return 0 ;;
        *) return 1 ;;
    esac
}

# Die Identität wird aus einzelnen argv-Einträgen abgeleitet, nicht aus einem
# Substring über die gesamte Commandline. So werden weder gunicorn-helper noch
# ein bloß erwähnter tomb.wsgi-Pfad als Gunicorn akzeptiert.
gunicorn_cmdline_matches() {
    local check_pid="$1"
    local process_cmdline argv0_base
    local app_index=-1
    local -a argv=()

    [ -r "/proc/$check_pid/cmdline" ] || return 1
    process_cmdline=$(tr '\0' '\n' < "/proc/$check_pid/cmdline" 2>/dev/null) || return 1
    [ -n "$process_cmdline" ] || return 1
    mapfile -t argv <<< "$process_cmdline"

    # Nur die tatsächlich vom Python-Interpreter ausgeführte Invocation ist
    # zulässig. Ein Helper-Skript, ein Optionswert oder ein beliebig später
    # Gunicorn-String in den Argumenten darf niemals als Startbefehl gelten.
    argv0_base="${argv[0]:-}"
    argv0_base="${argv0_base##*/}"
    [[ "$argv0_base" =~ ^python([0-9]+(\.[0-9]+)?)?$ ]] || return 1

    # Die WSGI-App muss unmittelbar auf den venv-gunicorn beziehungsweise auf
    # '-m gunicorn' folgen. Optionen stehen danach. Andere Argumentreihenfolgen
    # und zusätzliche Python-Optionen vor dem Gunicorn-Aufruf werden bewusst
    # fail-closed abgelehnt.
    case "${argv[1]:-}" in
        -m)
            [ "${argv[2]:-}" = 'gunicorn' ] || return 1
            app_index=3
            ;;
        "$ACTIVATED_VENV_DIR/bin/gunicorn"|"$ACTIVE_VENV_DIR/bin/gunicorn")
            app_index=2
            ;;
        *)
            return 1
            ;;
    esac
    [ "$app_index" -lt "${#argv[@]}" ] || return 1
    case "${argv[$app_index]}" in
        tomb.wsgi|tomb.wsgi:application) return 0 ;;
        *) return 1 ;;
    esac
}

check_gunicorn_pid() {
    local check_pid="$1"
    local process_args children child
    local worker_found=0
    local -a child_pids=()

    case "$check_pid" in
        ''|*[!0-9]*|0) fail "Ungültige Gunicorn-PID: $check_pid." ;;
    esac
    kill -0 "$check_pid" 2>/dev/null || fail "Gunicorn-Master $check_pid läuft nicht. Neustartverfahren prüfen."
    if ! process_args=$(ps -p "$check_pid" -o args= 2>/dev/null); then
        fail "Prozessdaten von Gunicorn-Master $check_pid sind nicht prüfbar."
    fi
    [ -n "$process_args" ] || \
        fail "PID $check_pid gehört nicht zu einem erkennbaren TOMB-Gunicorn-Master."
    if ! gunicorn_cmdline_matches "$check_pid"; then
        fail "PID $check_pid gehört nicht zu einem erkennbaren TOMB-Gunicorn-Master."
    fi

    # Master und Worker können ohne setproctitle dieselbe argv haben. Ein
    # Master ist deshalb zusätzlich über einen passenden Worker-Kindprozess
    # nachzuweisen. Fehlt dieser Nachweis, wird fail-closed abgebrochen.
    [ -r "/proc/$check_pid/task/$check_pid/children" ] || \
        fail "Masterrolle von Gunicorn-PID $check_pid ist nicht prüfbar."
    if ! children=$(cat "/proc/$check_pid/task/$check_pid/children" 2>/dev/null); then
        fail "Worker-Kindprozesse von Gunicorn-PID $check_pid sind nicht lesbar."
    fi
    [ -n "${children//[[:space:]]/}" ] || \
        fail "PID $check_pid ist kein nachweisbarer TOMB-Gunicorn-Master mit Worker-Kindprozess."
    read -r -a child_pids <<< "$children"
    for child in "${child_pids[@]}"; do
        case "$child" in
            ''|*[!0-9]*|0) fail "Ungültige Worker-PID in den Prozessdaten von $check_pid." ;;
        esac
        # Jeder Kindprozess muss dieselben Anwendungs-, Interpreter- und
        # Umgebungsprüfungen wie der Master bestehen. Ein gültiger Worker darf
        # einen abweichenden weiteren Worker nicht verdecken.
        if ! gunicorn_cmdline_matches "$child"; then
            fail "Worker-Kindprozess $child von Gunicorn-Master $check_pid hat keine eindeutige TOMB-Gunicorn-Identität."
        fi
        check_gunicorn_python_environment "$child"
        worker_found=1
    done
    [ "$worker_found" -eq 1 ] || \
        fail "PID $check_pid ist kein nachweisbarer TOMB-Gunicorn-Master mit passendem Worker-Kindprozess."
}

# Boot-ID plus Startzeit in Ticks bildet ein Generationstoken. Es erkennt eine
# numerisch wiederverwendete PID und einen unerwarteten Master-Wechsel.
process_generation_token() {
    local check_pid="$1"
    local stat_data stat_rest boot_id
    local -a stat_fields=()

    case "$check_pid" in
        ''|*[!0-9]*|0) return 1 ;;
    esac
    [ -r "/proc/$check_pid/stat" ] && [ -r '/proc/sys/kernel/random/boot_id' ] || return 1
    stat_data=$(cat "/proc/$check_pid/stat" 2>/dev/null) || return 1
    boot_id=$(cat '/proc/sys/kernel/random/boot_id' 2>/dev/null) || return 1
    [ -n "$boot_id" ] || return 1
    stat_rest="${stat_data##*) }"
    [ "$stat_rest" != "$stat_data" ] || return 1
    read -r -a stat_fields <<< "$stat_rest"
    [ "${#stat_fields[@]}" -ge 20 ] || return 1
    case "${stat_fields[19]}" in
        ''|*[!0-9]*) return 1 ;;
    esac
    printf '%s:%s\n' "$boot_id" "${stat_fields[19]}"
}

check_runtime_generation() {
    local check_pid="$1"
    local expected="$2"
    local actual
    [ -n "$expected" ] || fail "Erwartete Prozessgeneration fehlt für PID $check_pid."
    if ! actual=$(process_generation_token "$check_pid"); then
        fail "Prozessgeneration von Gunicorn-Master $check_pid ist nicht prüfbar."
    fi
    [ "$actual" = "$expected" ] || \
        fail "Prozessgeneration von Gunicorn-Master $check_pid hat sich unerwartet geändert."
}

python_user_site_path() {
    local candidate="$1"
    local user_home="$2"
    [ -n "$candidate" ] && [ -n "$user_home" ] || return 1
    case "$candidate" in
        "$user_home"/.local/lib/python[0-9]*/site-packages|\
        "$user_home"/.local/lib/python[0-9]*/site-packages/*|\
        "$user_home"/.local/lib/python[0-9]*/dist-packages|\
        "$user_home"/.local/lib/python[0-9]*/dist-packages/*)
            return 0
            ;;
        *) return 1 ;;
    esac
}

# Ein HUP startet Worker mit der Umgebung des bereits laufenden Masters neu.
# Deshalb muss dessen Startumgebung vor jedem Eingriff zur aktivierten venv
# passen. /proc liefert argv und Umgebung, ohne die Umgebung auszugeben.
check_gunicorn_python_environment() {
    local check_pid="$1"
    local process_args process_cmdline process_env
    local process_virtual_env process_path process_pythonpath process_pythonuserbase process_home
    local process_pythonnousersite
    local argv0 argv0_base resolved resolved_dir expected_python expected_bin_dir
    local process_venv_real maps_status maps_matches maps_line mapped_path
    local map_address map_perms map_offset map_dev map_inode
    local process_arg pythonpath_entry
    local -a argv=()
    local -a pythonpath_entries=()

    if ! process_args=$(ps -p "$check_pid" -o args= 2>/dev/null); then
        fail "Python-Umgebung von Gunicorn-Master $check_pid ist nicht prüfbar."
    fi
    [ -n "$process_args" ] || \
        fail "Python-Umgebung von Gunicorn-Master $check_pid ist nicht prüfbar."
    [ -r "/proc/$check_pid/cmdline" ] && [ -r "/proc/$check_pid/environ" ] || \
        fail "Python-Umgebung von Gunicorn-Master $check_pid ist nicht eindeutig über /proc prüfbar. Update abgebrochen."

    process_cmdline=$(tr '\0' '\n' < "/proc/$check_pid/cmdline") || \
        fail "Startbefehl von Gunicorn-Master $check_pid ist nicht lesbar."
    process_env=$(tr '\0' '\n' < "/proc/$check_pid/environ") || \
        fail "Prozessumgebung von Gunicorn-Master $check_pid ist nicht lesbar."
    [ -n "$process_cmdline" ] || fail "Startbefehl von Gunicorn-Master $check_pid ist leer."
    [ -n "$process_env" ] || \
        fail "Prozessumgebung von Gunicorn-Master $check_pid ist leer oder nicht auswertbar."
    mapfile -t argv <<< "$process_cmdline"
    argv0="${argv[0]:-}"
    [ -n "$argv0" ] || fail "Startbefehl von Gunicorn-Master $check_pid ist leer."

    process_virtual_env=$(printf '%s\n' "$process_env" | sed -n 's/^VIRTUAL_ENV=//p' | head -n 1)
    process_path=$(printf '%s\n' "$process_env" | sed -n 's/^PATH=//p' | head -n 1)
    process_pythonpath=$(printf '%s\n' "$process_env" | sed -n 's/^PYTHONPATH=//p' | head -n 1)
    process_pythonuserbase=$(printf '%s\n' "$process_env" | sed -n 's/^PYTHONUSERBASE=//p' | head -n 1)
    process_pythonnousersite=$(printf '%s\n' "$process_env" | sed -n 's/^PYTHONNOUSERSITE=//p' | head -n 1)
    process_home=$(printf '%s\n' "$process_env" | sed -n 's/^HOME=//p' | head -n 1)

    # VIRTUAL_ENV und PYTHONPATH dürfen bei einem absoluten venv-Interpreter
    # fehlen. Eine leere Umgebung, fehlendes PATH/HOME oder fehlendes
    # PYTHONNOUSERSITE=1 ist dagegen nicht eindeutig auswertbar beziehungsweise
    # kein nachweisbar isolierter Python-Start und wird fail-closed abgelehnt.
    [ -n "$process_path" ] || \
        fail "PATH von Gunicorn-Master $check_pid ist nicht auswertbar. Update abgebrochen."
    [ -n "$process_home" ] || \
        fail "HOME von Gunicorn-Master $check_pid ist nicht auswertbar. Update abgebrochen."
    [ "$process_pythonnousersite" = '1' ] || \
        fail "PYTHONNOUSERSITE=1 von Gunicorn-Master $check_pid fehlt oder ist nicht eindeutig. Update abgebrochen."

    if [ -n "$process_virtual_env" ]; then
        process_venv_real=$(cd "$process_virtual_env" 2>/dev/null && pwd -P || true)
        if [ "$process_virtual_env" != "$ACTIVATED_VENV_DIR" ] && \
            [ "$process_virtual_env" != "$ACTIVE_VENV_DIR" ] && \
            [ "$process_venv_real" != "$ACTIVE_VENV_DIR" ]; then
            fail "Laufende Python-Umgebung von Gunicorn-Master $check_pid passt nicht zur konfigurierten VENV_DIR $ACTIVE_VENV_DIR. Update abgebrochen."
        fi
    fi

    # argv0 muss tatsächlich der erwartete Python-Interpreter der aktivierten
    # venv sein. Ein Gunicorn-Starter-Skript, ein ähnlich benanntes Programm
    # oder lediglich ein Pfadpräfix innerhalb der venv reicht nicht. Der
    # Elternpfad wird physikalisch aufgelöst, ohne den Interpreter-Symlink
    # selbst aufzulösen. Der inode-Vergleich bindet argv0 an venv/bin/python.
    argv0_base="${argv0##*/}"
    if [[ ! "$argv0_base" =~ ^python([0-9]+(\.[0-9]+)?)?$ ]]; then
        fail "Python-Interpreter von Gunicorn-Master $check_pid ist nicht eindeutig als venv/bin/python nachweisbar. Update abgebrochen."
    fi
    if [[ "$argv0" = /* ]]; then
        resolved="$argv0"
    elif ! resolved=$(PATH="$process_path" type -P "$argv0" 2>/dev/null); then
        fail "Python-Interpreter von Gunicorn-Master $check_pid ist über PATH nicht eindeutig auflösbar. Update abgebrochen."
    fi
    case "$resolved" in
        /*) ;;
        *) fail "Python-Interpreter von Gunicorn-Master $check_pid ist nicht absolut auflösbar. Update abgebrochen." ;;
    esac
    resolved_dir="${resolved%/*}"
    if ! resolved_dir=$(cd "$resolved_dir" 2>/dev/null && pwd -P) || \
        ! expected_bin_dir=$(cd "$ACTIVE_VENV_DIR/bin" 2>/dev/null && pwd -P); then
        fail "Python-Interpreter von Gunicorn-Master $check_pid ist nicht gegen die konfigurierte VENV_DIR $ACTIVE_VENV_DIR prüfbar. Update abgebrochen."
    fi
    expected_python="$ACTIVE_VENV_DIR/bin/python"
    if [ "$resolved_dir" != "$expected_bin_dir" ] || \
        [ ! -f "$resolved" ] || [ ! -x "$resolved" ] || \
        [ ! -f "$expected_python" ] || [ ! -x "$expected_python" ] || \
        [ ! "$resolved" -ef "$expected_python" ]; then
        fail "Laufende Python-Umgebung von Gunicorn-Master $check_pid passt nicht zur konfigurierten VENV_DIR $ACTIVE_VENV_DIR: Python-Interpreter nicht eindeutig als venv/bin/python nachweisbar. Update abgebrochen."
    fi

    # User-lokale Paketpfade dürfen nicht stillschweigend neben der venv
    # verwendet werden. Die Maps-Prüfung ergänzt argv und PYTHONPATH um
    # bereits geladene native Module.
    if [ -n "$process_pythonuserbase" ] && ! python_path_in_active_venv "$process_pythonuserbase"; then
        fail "Laufender Gunicorn-Master $check_pid verwendet eine abweichende Python-Basis statt der konfigurierten VENV_DIR $ACTIVE_VENV_DIR. Update abgebrochen."
    fi
    # Nur Python-Paketpfade in argv sind verdächtig. Ein Access-Log oder ein
    # anderer Parameter unter .local/share ist dagegen kein Paketnachweis.
    for process_arg in "${argv[@]}"; do
        if python_user_site_path "$process_arg" "$process_home" || \
            python_user_site_path "$process_arg" "$HOME"; then
            fail "Laufender Gunicorn-Master $check_pid verwendet user-lokale Python-Pakete statt der konfigurierten VENV_DIR $ACTIVE_VENV_DIR. Update abgebrochen."
        fi
    done
    # PYTHONPATH ist dagegen ausdrücklich eine Python-Suchpfadliste. Jeder
    # Eintrag unter .local wird dort abgelehnt, aber nicht ein ähnlich
    # beginnender Pfadname wie .localized.
    IFS=':' read -r -a pythonpath_entries <<< "$process_pythonpath"
    for pythonpath_entry in "${pythonpath_entries[@]}"; do
        case "$pythonpath_entry" in
            "$process_home"/.local|"$process_home"/.local/*|"$HOME"/.local|"$HOME"/.local/*)
                fail "Laufender Gunicorn-Master $check_pid verwendet user-lokale Python-Pakete statt der konfigurierten VENV_DIR $ACTIVE_VENV_DIR. Update abgebrochen."
                ;;
        esac
    done
    [ -r "/proc/$check_pid/maps" ] || \
        fail "Geladene Module von Gunicorn-Master $check_pid sind über /proc/$check_pid/maps nicht prüfbar. Update abgebrochen."
    maps_matches=''
    maps_status=0
    maps_matches=$(grep -F -e "$process_home/.local/" -e "$HOME/.local/" "/proc/$check_pid/maps" 2>/dev/null) || maps_status=$?
    case "$maps_status" in
        0)
            [ -n "$maps_matches" ] || \
                fail "Prozess-Maps von Gunicorn-Master $check_pid enthalten widersprüchliche Daten. Update abgebrochen."
            # Erst die gematchte Maps-Zeile wird in ihre Pfadkomponente
            # zerlegt. Nur tatsächliche Python-user-site-Pfade lösen einen
            # Paketbefund aus, nicht beliebige Dateien unter .local/share.
            while IFS= read -r maps_line; do
                [ -n "$maps_line" ] || continue
                mapped_path=''
                if ! read -r map_address map_perms map_offset map_dev map_inode mapped_path <<< "$maps_line"; then
                    fail "Prozess-Maps von Gunicorn-Master $check_pid sind nicht auswertbar. Update abgebrochen."
                fi
                [ -n "$mapped_path" ] || \
                    fail "Prozess-Maps von Gunicorn-Master $check_pid enthalten einen nicht auswertbaren Pfad. Update abgebrochen."
                if python_user_site_path "$mapped_path" "$process_home" || \
                    python_user_site_path "$mapped_path" "$HOME"; then
                    fail "Laufender Gunicorn-Master $check_pid verwendet user-lokale Python-Pakete statt der konfigurierten VENV_DIR $ACTIVE_VENV_DIR. Update abgebrochen."
                fi
            done <<< "$maps_matches"
            ;;
        1) ;;
        *)
            fail "Prozess-Maps von Gunicorn-Master $check_pid sind nicht auswertbar. Update abgebrochen."
            ;;
    esac
}

# Nach einem Restart oder HUP können Prozessdaten kurzzeitig noch unvollständig
# sein. Bis zu zehn Versuche überbrücken genau diese Startphase. Die
# Akzeptanzkriterien werden nicht gelockert: Identität, Python-Umgebung und
# Generation müssen in demselben Versuch vollständig passen. Nach der Deadline
# laufen die ursprünglichen Prüfungen ununterdrückt und brechen fail-closed ab.
wait_for_runtime() {
    local mode="$1"
    local expected_generation="$2"
    local attempt candidate candidate_generation confirmed_generation supervisor_status

    [ -n "$expected_generation" ] || \
        fail 'Erwartete Prozessgeneration fehlt für die Laufzeitprüfung.'
    RUNTIME_GENERATION=''

    for attempt in 1 2 3 4 5 6 7 8 9 10; do
        candidate=''
        case "$mode" in
            systemd)
                if systemctl --user is-active --quiet "$SYSTEMD_SERVICE" 2>/dev/null; then
                    candidate=$(systemctl --user show "$SYSTEMD_SERVICE" --property=MainPID --value 2>/dev/null) || candidate=''
                fi
                ;;
            supervisord)
                if supervisor_status=$(supervisorctl status "$SUPERVISORD_PROGRAM" 2>/dev/null); then
                    candidate=$(printf '%s\n' "$supervisor_status" | sed -n 's/.*pid \([0-9][0-9]*\).*/\1/p')
                fi
                ;;
            hup)
                candidate="$pid"
                ;;
            *)
                fail "Unbekannter Laufzeitprüfungsmodus: $mode."
                ;;
        esac
        case "$candidate" in
            ''|*[!0-9]*|0) candidate='' ;;
        esac

        candidate_generation=''
        if [ -n "$candidate" ]; then
            if candidate_generation=$(process_generation_token "$candidate" 2>/dev/null); then
                case "$mode" in
                    systemd|supervisord)
                        [ "$candidate_generation" != "$expected_generation" ] || candidate_generation=''
                        ;;
                    hup)
                        [ "$candidate_generation" = "$expected_generation" ] || candidate_generation=''
                        ;;
                esac
            else
                candidate_generation=''
            fi
        fi

        if [ -n "$candidate" ] && [ -n "$candidate_generation" ] && \
            ( check_gunicorn_pid "$candidate" && check_gunicorn_python_environment "$candidate" ) 2>/dev/null; then
            # Die Generation wird nach Identitäts- und Umgebungsprüfung erneut
            # gelesen. Nur ein unveränderter Wert bindet alle Nachweise an
            # denselben Retry-Versuch. Bei einem Wechsel folgt ein neuer Versuch.
            confirmed_generation=''
            if confirmed_generation=$(process_generation_token "$candidate" 2>/dev/null) && \
                [ "$confirmed_generation" = "$candidate_generation" ]; then
                pid="$candidate"
                RUNTIME_GENERATION="$confirmed_generation"
                if [ "$mode" = 'supervisord' ]; then
                    printf '%s\n' "$supervisor_status"
                fi
                printf 'Laufzeitprüfung %s nach Versuch %s von 10 bestanden.\n' "$mode" "$attempt"
                return 0
            fi
        fi
        [ "$attempt" -eq 10 ] || sleep 1
    done

    # Nach zehn fehlgeschlagenen Versuchen die konkrete Fehlerursache ohne
    # Unterdrückung feststellen. Auch ein erst jetzt erfolgreicher Einzelcheck
    # darf die abgelaufene Deadline nicht nachträglich in einen PASS verwandeln.
    candidate=''
    case "$mode" in
        systemd)
            systemctl --user is-active --quiet "$SYSTEMD_SERVICE" || \
                fail "Systemd-Dienst ist nach dem Neustart nicht aktiv: $SYSTEMD_SERVICE"
            candidate=$(systemctl --user show "$SYSTEMD_SERVICE" --property=MainPID --value) || \
                fail 'Hauptprozess nach dem systemd-Neustart konnte nicht bestimmt werden.'
            ;;
        supervisord)
            supervisor_status=$(supervisorctl status "$SUPERVISORD_PROGRAM") || \
                fail 'supervisord-Programm nach dem Neustart nicht erreichbar.'
            printf '%s\n' "$supervisor_status"
            candidate=$(printf '%s\n' "$supervisor_status" | sed -n 's/.*pid \([0-9][0-9]*\).*/\1/p')
            ;;
        hup)
            candidate="$pid"
            ;;
    esac
    case "$candidate" in
        ''|*[!0-9]*|0)
            case "$mode" in
                systemd) fail "Ungültige Haupt-PID nach dem systemd-Neustart: $candidate." ;;
                supervisord) fail "Ungültige PID nach dem supervisord-Neustart: $candidate." ;;
                hup) fail "Ungültige Gunicorn-PID nach HUP: $candidate." ;;
            esac
            ;;
    esac

    pid="$candidate"
    check_gunicorn_pid "$pid"
    check_gunicorn_python_environment "$pid"
    if ! RUNTIME_GENERATION=$(process_generation_token "$pid"); then
        case "$mode" in
            systemd) fail 'Prozessgeneration nach dem systemd-Neustart konnte nicht bestimmt werden.' ;;
            supervisord) fail 'Prozessgeneration nach dem supervisord-Neustart konnte nicht bestimmt werden.' ;;
            hup) fail 'Prozessgeneration nach HUP konnte nicht bestimmt werden.' ;;
        esac
    fi
    case "$mode" in
        systemd)
            [ "$RUNTIME_GENERATION" != "$expected_generation" ] || \
                fail 'systemd-Neustart hat keine neue Prozessgeneration erzeugt.'
            ;;
        supervisord)
            [ "$RUNTIME_GENERATION" != "$expected_generation" ] || \
                fail 'supervisord-Neustart hat keine neue Prozessgeneration erzeugt.'
            ;;
        hup)
            check_runtime_generation "$pid" "$expected_generation"
            ;;
    esac
    fail "Laufzeitprüfung $mode nach zehn Versuchen nicht erfolgreich."
}

# Der Fingerprint identifiziert den angewendeten Migrationsstand ohne Zeitstempel
# oder Dateninhalte. Er erlaubt einen Wiederanlauf nur mit nachweisbar passendem
# Quell-Commit und verhindert eine falsche Restore-Zuordnung.
migration_fingerprint() {
    python - "${1:-}" <<'PY'
import hashlib
import json
import os
import sys

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'tomb.settings')
import django
django.setup()
from django.db import connection
from django.db.migrations.loader import MigrationLoader

exact = len(sys.argv) > 1 and sys.argv[1] == '--exact'
loader = MigrationLoader(connection, load=False)
loader.load_disk()
known_migrations = set(loader.disk_migrations)

with connection.cursor() as cursor:
    if 'django_migrations' not in connection.introspection.table_names(cursor):
        raise RuntimeError('django_migrations-Tabelle fehlt.')
    cursor.execute('SELECT app, name FROM django_migrations ORDER BY app, name')
    rows = cursor.fetchall()
    applied_migrations = set(rows)
    unknown_migrations = sorted(applied_migrations - known_migrations)
    if unknown_migrations:
        formatted = ', '.join(f'{app}.{name}' for app, name in unknown_migrations)
        raise RuntimeError(f'Unbekannte angewendete Migrationen: {formatted}')
    if exact:
        missing_migrations = sorted(known_migrations - applied_migrations)
        if missing_migrations:
            formatted = ', '.join(f'{app}.{name}' for app, name in missing_migrations)
            raise RuntimeError(f'Nicht angewendete Migrationen: {formatted}')
    payload = json.dumps(rows, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    print(hashlib.sha256(payload).hexdigest())
PY
}

# migrate --check allein ignoriert unbekannte angewendete Migrationen. Für die
# Annahme des aktuellen Codes müssen daher beide Richtungen der Migrationsmenge
# sowie der Django-eigene Check übereinstimmen.
current_code_matches_database() {
    migration_fingerprint --exact >/dev/null 2>&1 &&
        python manage.py migrate --check >/dev/null 2>&1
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
    pid=$(systemctl --user show "$SYSTEMD_SERVICE" --property=MainPID --value) || \
        fail "Hauptprozess des systemd-Benutzerdienstes konnte nicht bestimmt werden: $SYSTEMD_SERVICE"
    case "$pid" in
        ''|*[!0-9]*|0) fail "Ungültige Haupt-PID des systemd-Benutzerdienstes: $SYSTEMD_SERVICE" ;;
    esac
    check_gunicorn_pid "$pid"
    check_gunicorn_python_environment "$pid"
elif [ -n "$SUPERVISORD_PROGRAM" ]; then
    supervisor_status=$(supervisorctl status "$SUPERVISORD_PROGRAM") || \
        fail "supervisord-Programm nicht erreichbar: $SUPERVISORD_PROGRAM"
    printf '%s\n' "$supervisor_status"
    pid=$(printf '%s\n' "$supervisor_status" | sed -n 's/.*pid \([0-9][0-9]*\).*/\1/p')
    case "$pid" in
        ''|*[!0-9]*|0) fail "PID des supervisord-Programms konnte nicht bestimmt werden: $SUPERVISORD_PROGRAM" ;;
    esac
    check_gunicorn_pid "$pid"
    check_gunicorn_python_environment "$pid"
else
    [ -f "$PID_FILE" ] || fail "PID-Datei fehlt: $PID_FILE"
    pid=$(cat "$PID_FILE")
    check_gunicorn_pid "$pid"
    check_gunicorn_python_environment "$pid"
fi

if ! INITIAL_RUNTIME_GENERATION=$(process_generation_token "$pid"); then
    fail "Prozessgeneration von Gunicorn-Master $pid ist vor Fetch nicht prüfbar."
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

# Vor jedem Backup den tatsaechlichen Migrationsstand feststellen. Bei einem
# Wiederanlauf nach einem Abbruch kann HEAD bereits dem Ziel entsprechen, waehrend
# die Datenbank noch den alten Stand hat. Dann darf SOURCE_COMMIT nicht einfach
# aus HEAD abgeleitet werden.
if ! CURRENT_MIGRATIONS_SHA256=$(migration_fingerprint); then
    fail 'Migrationstand der Datenbank konnte nicht gelesen werden.'
fi
SOURCE_COMMIT="$OLD_HEAD"
SOURCE_MIGRATIONS_SHA256="$CURRENT_MIGRATIONS_SHA256"

if [ -f "$UPDATE_STATE_FILE" ]; then
    SAVED_SOURCE_COMMIT=$(sed -n 's/^SOURCE_COMMIT=//p' "$UPDATE_STATE_FILE")
    SAVED_TARGET_COMMIT=$(sed -n 's/^TARGET_COMMIT=//p' "$UPDATE_STATE_FILE")
    SAVED_SOURCE_MIGRATIONS_SHA256=$(sed -n 's/^SOURCE_MIGRATIONS_SHA256=//p' "$UPDATE_STATE_FILE")
    [ -n "$SAVED_SOURCE_COMMIT" ] && [ -n "$SAVED_TARGET_COMMIT" ] && \
        [ -n "$SAVED_SOURCE_MIGRATIONS_SHA256" ] || \
        fail 'Gespeicherter Update-Zustand ist unvollständig.'
    [ "$SAVED_TARGET_COMMIT" = "$TARGET_COMMIT" ] || \
        fail 'Gespeicherter Update-Zustand gehört zu einem anderen Ziel. Manuelle Prüfung erforderlich.'
    git rev-parse --verify "${SAVED_SOURCE_COMMIT}^{commit}" >/dev/null 2>&1 || \
        fail 'Gespeicherter SOURCE_COMMIT ist nicht auflösbar.'
    git merge-base --is-ancestor "$SAVED_SOURCE_COMMIT" "$TARGET_COMMIT" || \
        fail 'Gespeicherter SOURCE_COMMIT gehört nicht zum Update-Pfad.'

    if [ "$CURRENT_MIGRATIONS_SHA256" = "$SAVED_SOURCE_MIGRATIONS_SHA256" ]; then
        # Die Datenbank ist seit dem ersten Backup unverändert. Der gespeicherte
        # Quell-Commit bleibt deshalb die korrekte Restore-Zuordnung.
        SOURCE_COMMIT="$SAVED_SOURCE_COMMIT"
        SOURCE_MIGRATIONS_SHA256="$SAVED_SOURCE_MIGRATIONS_SHA256"
    elif [ "$OLD_HEAD" = "$TARGET_COMMIT" ] && current_code_matches_database; then
        # Nach einer bereits erfolgten Migration passt der aktuelle Code wieder
        # zur Datenbank. Ein späterer Abbruch darf dann nicht den alten Quellstand
        # für ein neues Backup verwenden.
        SOURCE_COMMIT="$OLD_HEAD"
    else
        fail 'Datenbankstand ist weder dem gespeicherten Quellstand noch dem aktuellen Code eindeutig zuordenbar. Kein Backup mit unsicherer Restore-Zuordnung erstellt.'
    fi
else
    # Auch ohne Zustandsdatei niemals einen offensichtlich inkompatiblen
    # Code-/Datenbankstand als Restore-Quelle ausgeben. Das schützt auch einen
    # Wiederanlauf, der bereits mit einer älteren Skriptversion begonnen wurde.
    if ! current_code_matches_database; then
        fail 'Aktueller Code und Datenbankstand passen nicht exakt zusammen. Vor dem Backup ist eine manuelle Prüfung erforderlich.'
    fi
fi

# Der Zustand liegt außerhalb des Worktrees und überlebt einen Abbruch. Das
# atomare Ersetzen verhindert eine halb geschriebene Zustandsdatei.
printf 'SOURCE_COMMIT=%s\nTARGET_COMMIT=%s\nTARGET_TAG=%s\nSOURCE_MIGRATIONS_SHA256=%s\n' \
    "$SOURCE_COMMIT" "$TARGET_COMMIT" "$TARGET_TAG" "$SOURCE_MIGRATIONS_SHA256" \
    > "${UPDATE_STATE_FILE}.$$"
chmod 600 "${UPDATE_STATE_FILE}.$$"
mv -f "${UPDATE_STATE_FILE}.$$" "$UPDATE_STATE_FILE"
printf 'Backup-Quelle: %s\n' "$SOURCE_COMMIT"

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
printf 'SOURCE_COMMIT=%s\nTARGET_COMMIT=%s\nTARGET_TAG=%s\nCREATED_AT_UTC=%s\nPG_DUMP_VERSION=%s\nSOURCE_MIGRATIONS_SHA256=%s\n' \
    "$SOURCE_COMMIT" "$TARGET_COMMIT" "$TARGET_TAG" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$pg_dump_version" \
    "$SOURCE_MIGRATIONS_SHA256" > "$BACKUP_META"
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
current_code_matches_database || fail 'Migrationstand entspricht nicht exakt dem aktuellen Code.'
python manage.py compilemessages || fail 'compilemessages fehlgeschlagen.'
python manage.py collectstatic --noinput -v 0 || fail 'collectstatic fehlgeschlagen.'

printf '== Kontrollierter Neustart ==\n'
if [ -n "$SYSTEMD_SERVICE" ]; then
    check_gunicorn_pid "$pid"
    check_gunicorn_python_environment "$pid"
    check_runtime_generation "$pid" "$INITIAL_RUNTIME_GENERATION"
    systemctl --user restart "$SYSTEMD_SERVICE" || fail 'systemd-Neustart fehlgeschlagen.'
    wait_for_runtime systemd "$INITIAL_RUNTIME_GENERATION"
elif [ -n "$SUPERVISORD_PROGRAM" ]; then
    check_gunicorn_pid "$pid"
    check_gunicorn_python_environment "$pid"
    check_runtime_generation "$pid" "$INITIAL_RUNTIME_GENERATION"
    supervisorctl restart "$SUPERVISORD_PROGRAM" || fail 'supervisord-Neustart fehlgeschlagen.'
    wait_for_runtime supervisord "$INITIAL_RUNTIME_GENERATION"
else
    check_gunicorn_pid "$pid"
    check_gunicorn_python_environment "$pid"
    check_runtime_generation "$pid" "$INITIAL_RUNTIME_GENERATION"
    RUNTIME_GENERATION="$INITIAL_RUNTIME_GENERATION"
    kill -HUP "$pid" || fail 'Gunicorn-Reload fehlgeschlagen.'
    wait_for_runtime hup "$RUNTIME_GENERATION"
fi

http_code='000'
for attempt in 1 2 3 4 5; do
    check_gunicorn_pid "$pid"
    check_gunicorn_python_environment "$pid"
    check_runtime_generation "$pid" "$RUNTIME_GENERATION"
    http_code=$(curl --noproxy '*' --max-time 5 -sS -o /dev/null -w '%{http_code}' "http://127.0.0.1:${PORT}/readiness/" || true)
    [ "$http_code" = '200' ] && break
    sleep 2
done
printf 'Readiness HTTP: %s\n' "$http_code"
[ "$http_code" = '200' ] || fail 'Readiness Check einschließlich Datenbankzugriff fehlgeschlagen.'

# Die letzte Prüfung erfolgt nach dem Readiness-Ergebnis. So wird auch eine
# während des HTTP-Aufrufs persistente Abweichung vor dem Abschluss erkannt.
check_gunicorn_pid "$pid"
check_gunicorn_python_environment "$pid"
check_runtime_generation "$pid" "$RUNTIME_GENERATION"

printf '== Abschluss ==\n'
git describe --tags --exact-match HEAD 2>/dev/null || git rev-parse --short HEAD
[ -z "$(git status --porcelain)" ] || fail 'Nach dem Update gibt es unerwartete Git-Änderungen.'
rm -f "$UPDATE_STATE_FILE"
printf 'Update abgeschlossen. Backup: %s\n' "$BACKUP_FILE"
