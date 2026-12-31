#!/bin/bash
# Kontrolliertes TOMB-Update für Uberspace 8 und Legacy-Installationen
# Optionale Umgebung: TARGET_BRANCH=main, TARGET_TAG=vX.Y.Z

set -euo pipefail
umask 077

BACKUP_FILE=''
BACKUP_META=''
PARSED_GUNICORN_CMD_ARGS=()
HUP_OLD_WORKER_PIDS=()
HUP_OLD_WORKER_GENERATIONS=()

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
ACTIVE_APP_DIR=$(pwd -P)

# Der Lock liegt außerhalb des Repositories und verändert den Git-Status nicht.
command -v flock >/dev/null 2>&1 || fail 'flock wird benötigt.'
command -v realpath >/dev/null 2>&1 || fail 'realpath wird benötigt.'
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

# Auch die Python-Werkzeuge des Updates selbst dürfen nicht über geerbte
# Suchpfade oder Gunicorn-Optionen umgeleitet werden. Diese Bereinigung betrifft
# nur den Update-Prozess; die Startumgebung des laufenden Masters wird getrennt
# über /proc geprüft und niemals stillschweigend als sicher angenommen.
unset PYTHONHOME PYTHONPATH PYTHONUSERBASE GUNICORN_CMD_ARGS
export PYTHONNOUSERSITE=1

canonical_absolute_path() {
    local candidate="$1" canonical
    [ -n "$candidate" ] || return 1
    case "$candidate" in
        /*) ;;
        *) return 1 ;;
    esac
    case "$candidate" in
        *$'\n'*|*$'\r'*) return 1 ;;
    esac
    canonical=$(realpath -m -- "$candidate" 2>/dev/null) || return 1
    case "$canonical" in
        /*) printf '%s\n' "$canonical" ;;
        *) return 1 ;;
    esac
}

path_is_within() {
    local candidate="$1" root="$2"
    [ -n "$candidate" ] && [ -n "$root" ] || return 1
    case "$candidate" in
        "$root"|"$root"/*) return 0 ;;
        *) return 1 ;;
    esac
}

process_working_directory() {
    local check_pid="$1" cwd
    case "$check_pid" in
        ''|*[!0-9]*|0) return 1 ;;
    esac
    cwd=$(cd "/proc/$check_pid/cwd" 2>/dev/null && pwd -P) || return 1
    [ -n "$cwd" ] || return 1
    printf '%s\n' "$cwd"
}

python_path_in_active_venv() {
    local candidate active activated
    candidate=$(canonical_absolute_path "${1:-}") || return 1
    active=$(canonical_absolute_path "$ACTIVE_VENV_DIR") || return 1
    if path_is_within "$candidate" "$active"; then
        return 0
    fi
    if [ -n "${ACTIVATED_VENV_DIR:-}" ]; then
        activated=$(canonical_absolute_path "$ACTIVATED_VENV_DIR") || return 1
        if path_is_within "$candidate" "$activated"; then
            return 0
        fi
    fi
    return 1
}

gunicorn_integer_value_match() {
    local value="$1" minimum="$2" maximum="$3"
    [[ "$value" =~ ^[0-9]{1,9}$ ]] || return 1
    ((10#$value >= minimum && 10#$value <= maximum))
}

# Syntax und Wertebereiche einer kleinen, nicht codeausführenden Allowlist.
# Die kanonische Prüfung von Datei- und Pythonpfaden folgt erst, nachdem HOME
# und die vertrauten Verzeichnisse aus der konkreten Prozessumgebung bekannt
# sind. Jede Option wird geprüft, auch wenn eine spätere Option sie überschreibt.
gunicorn_options_match() {
    local -a options=("$@")
    local index=0 argument name value

    while [ "$index" -lt "${#options[@]}" ]; do
        argument="${options[$index]}"
        case "$argument" in
            *$'\n'*|*$'\r'*) return 1 ;;
        esac
        case "$argument" in
            --bind|--workers|--threads|--worker-class|--worker-connections|\
--backlog|--max-requests|--max-requests-jitter|--timeout|--graceful-timeout|\
--keep-alive|--limit-request-line|--limit-request-fields|\
--limit-request-field_size|--log-level|--pid|--pythonpath|\
--access-logfile|--error-logfile)
                name="$argument"
                index=$((index + 1))
                [ "$index" -lt "${#options[@]}" ] || return 1
                value="${options[$index]}"
                ;;
            --bind=*|--workers=*|--threads=*|--worker-class=*|\
--worker-connections=*|--backlog=*|--max-requests=*|\
--max-requests-jitter=*|--timeout=*|--graceful-timeout=*|--keep-alive=*|\
--limit-request-line=*|--limit-request-fields=*|\
--limit-request-field_size=*|--log-level=*|--pid=*|--pythonpath=*|\
--access-logfile=*|--error-logfile=*)
                name="${argument%%=*}"
                value="${argument#*=}"
                ;;
            *)
                return 1
                ;;
        esac
        [ -n "$value" ] || return 1
        case "$value" in
            *$'\n'*|*$'\r'*) return 1 ;;
            -)
                case "$name" in
                    --access-logfile|--error-logfile) ;;
                    *) return 1 ;;
                esac
                ;;
            -*) return 1 ;;
        esac
        case "$name" in
            --workers)
                gunicorn_integer_value_match "$value" 1 128 || return 1
                ;;
            --threads)
                gunicorn_integer_value_match "$value" 1 1024 || return 1
                ;;
            --worker-connections)
                gunicorn_integer_value_match "$value" 1 100000 || return 1
                ;;
            --backlog)
                gunicorn_integer_value_match "$value" 0 65535 || return 1
                ;;
            --max-requests|--max-requests-jitter)
                gunicorn_integer_value_match "$value" 0 10000000 || return 1
                ;;
            --timeout|--graceful-timeout)
                gunicorn_integer_value_match "$value" 0 86400 || return 1
                ;;
            --keep-alive)
                gunicorn_integer_value_match "$value" 0 65535 || return 1
                ;;
            --limit-request-line|--limit-request-field_size)
                gunicorn_integer_value_match "$value" 0 1048576 || return 1
                ;;
            --limit-request-fields)
                gunicorn_integer_value_match "$value" 0 1000 || return 1
                ;;
            --worker-class)
                [ "$value" = 'sync' ] || [ "$value" = 'gthread' ] || return 1
                ;;
            --log-level)
                case "$value" in
                    debug|info|warning|error|critical) ;;
                    *) return 1 ;;
                esac
                ;;
            --pythonpath)
                case "$value" in
                    ,*|*,|*,,*) return 1 ;;
                esac
                ;;
        esac
        index=$((index + 1))
    done
}

# GUNICORN_CMD_ARGS wird von Gunicorn mit shlex.split gelesen. Akzeptiert wird
# bewusst nur eine nicht quotierte Teilmenge aus whitespace-getrennten Token.
# Anführungszeichen, Backslashes und Shell-Metazeichen sind unzulässig. Dadurch
# stimmen die hier gelesenen Token für jeden akzeptierten Wert mit shlex überein;
# es gibt kein eval und keine Shell-Expansion.
parse_gunicorn_cmd_args() {
    local input="$1" token
    PARSED_GUNICORN_CMD_ARGS=()
    [ -n "$input" ] || return 0
    case "$input" in
        *$'\n'*|*$'\r'*) return 1 ;;
    esac
    read -r -a PARSED_GUNICORN_CMD_ARGS <<< "$input"
    [ "${#PARSED_GUNICORN_CMD_ARGS[@]}" -gt 0 ] || return 1
    for token in "${PARSED_GUNICORN_CMD_ARGS[@]}"; do
        case "$token" in
            *\'*|*\"*|*\\*|*';'*|*'`'*|*'$'*|*'*'|*'?'*|*'['*|*']'*|\
*'{'*|*'}'*|*'~'*|*'#'*|*'&'*|*'|'*|*'<'*|*'>'*|*'('*|*')'*)
                return 1
                ;;
        esac
    done
    gunicorn_options_match "${PARSED_GUNICORN_CMD_ARGS[@]}"
}

# Das tatsächliche site-packages wird vom vertrauten Interpreter selbst
# abgeleitet. -I ignoriert Python-Umgebungsvariablen und -S verhindert die
# automatische Ausführung von sitecustomize, usercustomize und .pth-Dateien.
# site.getsitepackages mit explizitem Präfix führt danach nur die reine
# Pfadberechnung für genau diesen Interpreter aus.
active_venv_site_packages() {
    local active_root expected_python output line canonical existing duplicate
    local printed=0
    local -a lines=()
    local -a printed_paths=()
    active_root=$(canonical_absolute_path "$ACTIVE_VENV_DIR") || return 1
    expected_python="$active_root/bin/python"
    [ -f "$expected_python" ] && [ -x "$expected_python" ] || return 1
    output=$("$expected_python" -I -S -c \
        'import site, sys; print("\n".join(site.getsitepackages([sys.argv[1]])))' \
        "$active_root" 2>/dev/null) || return 1
    [ -n "$output" ] || return 1
    mapfile -t lines <<< "$output"
    [ "${#lines[@]}" -gt 0 ] || return 1
    for line in "${lines[@]}"; do
        [ -n "$line" ] || return 1
        canonical=$(canonical_absolute_path "$line") || return 1
        path_is_within "$canonical" "$active_root" || return 1
        [ -d "$canonical" ] || continue
        duplicate=0
        for existing in "${printed_paths[@]}"; do
            if [ "$canonical" = "$existing" ]; then
                duplicate=1
            fi
        done
        [ "$duplicate" -eq 0 ] || continue
        printf '%s\n' "$canonical"
        printed_paths+=("$canonical")
        printed=1
    done
    [ "$printed" -eq 1 ]
}

# Im echten site-packages ist das installierte Gunicorn-Paket erwartet. Es muss
# ein reguläres Paket mit __init__.py direkt in diesem Verzeichnis sein.
# Konkurrierende Moduldateien oder alternative Paket-Initialisierer werden
# abgelehnt, statt sich auf die Loader-Reihenfolge zu verlassen.
gunicorn_site_packages_unambiguous() {
    local directory="$1" package_dir package_init candidate
    package_dir=$(canonical_absolute_path "$directory/gunicorn") || return 1
    [ -d "$package_dir" ] || return 1
    [ "${package_dir%/*}" = "$directory" ] || return 1
    package_init=$(canonical_absolute_path "$package_dir/__init__.py") || return 1
    [ -f "$package_init" ] || return 1
    [ "${package_init%/*}" = "$package_dir" ] || return 1
    for candidate in \
        "$directory/gunicorn.py" \
        "$directory/gunicorn.pyc" \
        "$directory/gunicorn.so" \
        "$directory"/gunicorn.*.so \
        "$package_dir/__init__.pyc" \
        "$package_dir/__init__.so" \
        "$package_dir"/__init__.*.so; do
        if [ -e "$candidate" ] || [ -L "$candidate" ]; then
            return 1
        fi
    done
    return 0
}

gunicorn_site_packages_candidate_present() {
    local directory="$1" candidate
    for candidate in \
        "$directory/gunicorn" \
        "$directory/gunicorn.py" \
        "$directory/gunicorn.pyc" \
        "$directory/gunicorn.so" \
        "$directory"/gunicorn.*.so; do
        if [ -e "$candidate" ] || [ -L "$candidate" ]; then
            return 0
        fi
    done
    return 1
}

# Die tatsächliche Importherkunft wird mit dem vertrauten Interpreter und dem
# echten PathFinder geprüft, ohne Gunicorn oder Customization-Module auszuführen.
# -I -S verhindert zunächst PYTHONPATH, CWD, sitecustomize, usercustomize und
# .pth-Ausführung. Die venv-Konfiguration muss system site-packages eindeutig
# deaktivieren. Der bereits validierte Prozess-CWD und PYTHONPATH werden
# anschließend in ihrer realen Reihenfolge ergänzt. .pth-Dateien werden nur
# lesend geparst: Pfadzeilen werden wie von site.makepath behandelt, ausführbare
# Importzeilen, nicht reguläre Dateien und nicht UTF-8-kodierte Dateien brechen
# fail-closed ab. Reine .pth-Pfadzeilen sind nur im validierten App-Baum
# oder in einem der beiden vertrauten venv-Bäume zulässig. sitecustomize und
# usercustomize werden als sichtbare Specs abgelehnt, niemals importiert. Jeder
# Gunicorn-Kandidat außerhalb der vertrauten site-packages und jede abweichende
# Gesamtherkunft bricht ab.
gunicorn_automatic_import_origin_unambiguous() {
    local active_root activated_root expected_python output site_packages_output
    local process_cwd="${1:-}" process_pythonpath="${2:-}"
    local record record_type path origin kind extra
    local selected_path selected_origin selected_kind selected_extra
    local canonical_path canonical_origin expected_origin trusted_origin=''
    local site_path duplicate site_match index
    local trusted_candidates=0
    local -a records=() site_paths=()
    local -a seen_paths=() seen_origins=() seen_kinds=()

    active_root=$(canonical_absolute_path "$ACTIVE_VENV_DIR") || return 1
    activated_root="$active_root"
    if [ -n "${ACTIVATED_VENV_DIR:-}" ]; then
        activated_root=$(canonical_absolute_path "$ACTIVATED_VENV_DIR") || return 1
    fi
    expected_python="$active_root/bin/python"
    [ -f "$expected_python" ] && [ -x "$expected_python" ] || return 1
    output=$("$expected_python" -I -S -c '
import importlib.machinery
import io
import os
import site
import stat
import sys

separator = "\x1f"
process_cwd = sys.argv[1]
process_pythonpath = sys.argv[2]
activated_root = sys.argv[3]
active_root = sys.argv[4]
config_files = []
for fullname in (
    os.path.join(active_root, "bin", "pyvenv.cfg"),
    os.path.join(active_root, "pyvenv.cfg"),
):
    try:
        status = os.lstat(fullname)
    except FileNotFoundError:
        continue
    if not stat.S_ISREG(status.st_mode):
        raise OSError("non-regular pyvenv.cfg")
    config_files.append(fullname)
if len(config_files) != 1:
    raise ValueError("ambiguous pyvenv.cfg")
with io.open_code(config_files[0]) as handle:
    config_content = handle.read().decode("utf-8")
system_site_values = []
for line in config_content.splitlines():
    if "=" in line:
        key, _, value = line.partition("=")
        if key.strip().lower() == "include-system-site-packages":
            system_site_values.append(value.strip().lower())
if system_site_values != ["false"]:
    raise ValueError("system site-packages are not unambiguously disabled")
paths = []

def absolute_path(value, label):
    if not value or not os.path.isabs(value):
        raise ValueError(label)
    if separator in value or "\n" in value or "\r" in value:
        raise ValueError("ambiguous import path")
    return value

if process_cwd:
    paths.append(absolute_path(process_cwd, "relative process cwd"))
if process_pythonpath:
    for value in process_pythonpath.split(os.pathsep):
        paths.append(absolute_path(value, "invalid PYTHONPATH entry"))
paths.extend(sys.path)

trusted_roots = []
for value in (process_cwd, activated_root, active_root):
    if value:
        root = os.path.realpath(absolute_path(value, "relative trusted root"))
        if root not in trusted_roots:
            trusted_roots.append(root)

def path_within(path, root):
    try:
        return os.path.commonpath((path, root)) == root
    except ValueError:
        return False

def path_key(path):
    return site.makepath(path)[1]

known_paths = set()
for path in paths:
    if os.path.exists(path):
        known_paths.add(path_key(path))

def read_pth(fullname):
    status = os.lstat(fullname)
    if not stat.S_ISREG(status.st_mode):
        raise OSError("non-regular .pth file")
    with io.open_code(fullname) as handle:
        content = handle.read()
    return content.decode("utf-8-sig")

def process_pth(sitedir, name):
    fullname = os.path.join(sitedir, name)
    content = read_pth(fullname)
    for line in content.splitlines():
        if line.startswith("#") or not line.strip():
            continue
        if line.startswith(("import ", "import\t")):
            raise ValueError("executable .pth line")
        line = line.rstrip()
        directory, key = site.makepath(sitedir, line)
        if key not in known_paths and os.path.exists(directory):
            canonical_directory = os.path.realpath(directory)
            if not any(
                path_within(canonical_directory, root) for root in trusted_roots
            ):
                raise ValueError("external .pth path")
            paths.append(directory)
            known_paths.add(key)

for sitedir in site.getsitepackages([active_root]):
    absolute_path(sitedir, "relative site-packages path")
    paths.append(sitedir)
    if os.path.exists(sitedir):
        known_paths.add(path_key(sitedir))
    if not os.path.isdir(sitedir):
        continue
    names = [
        name for name in os.listdir(sitedir)
        if name.endswith(".pth") and not name.startswith(".")
    ]
    for name in sorted(names):
        process_pth(sitedir, name)

records = []

def spec_values(spec):
    if spec is None:
        return "none", ""
    origin = spec.origin or ""
    locations = spec.submodule_search_locations
    if not origin:
        return "namespace", ""
    if locations is not None and os.path.basename(origin) == "__init__.py":
        return "package", origin
    return "module", origin

def add_record(record_type, path, origin, kind):
    values = (record_type, path, origin, kind)
    if any(not isinstance(value, str) for value in values):
        raise ValueError("non-string import record")
    if any(separator in value or "\n" in value or "\r" in value for value in values):
        raise ValueError("ambiguous import record")
    records.append(separator.join(values))

for path in paths:
    absolute_path(path, "relative automatic import path")
    if os.path.lexists(path):
        if not os.path.exists(path):
            raise OSError("broken automatic import path")
        if os.path.isdir(path):
            with os.scandir(path):
                pass
        elif not os.path.isfile(path):
            raise OSError("non-regular automatic import path")
        else:
            with open(path, "rb"):
                pass
    spec = importlib.machinery.PathFinder.find_spec("gunicorn", [path])
    kind, origin = spec_values(spec)
    add_record("PATH", path, origin, kind)

for module_name in ("sitecustomize", "usercustomize"):
    for path in paths:
        spec = importlib.machinery.PathFinder.find_spec(module_name, [path])
        if spec is not None:
            raise ValueError("customize module in automatic import path")

selected = importlib.machinery.PathFinder.find_spec("gunicorn", paths)
selected_kind, selected_origin = spec_values(selected)
add_record("SELECTED", "", selected_origin, selected_kind)
print(records.pop() + "\n" + "\n".join(records))
' "$process_cwd" "$process_pythonpath" "$activated_root" "$active_root" 2>/dev/null) || return 1
    [ -n "$output" ] || return 1
    mapfile -t records <<< "$output"
    [ "${#records[@]}" -gt 1 ] || return 1

    IFS=$'\x1f' read -r record_type selected_path selected_origin selected_kind selected_extra <<< "${records[0]}"
    [ "$record_type" = 'SELECTED' ] || return 1
    [ -z "$selected_path" ] && [ -z "$selected_extra" ] || return 1
    [ "$selected_kind" = 'package' ] && [ -n "$selected_origin" ] || return 1
    selected_origin=$(canonical_absolute_path "$selected_origin") || return 1

    site_packages_output=$(active_venv_site_packages) || return 1
    [ -n "$site_packages_output" ] || return 1
    mapfile -t site_paths <<< "$site_packages_output"
    [ "${#site_paths[@]}" -gt 0 ] || return 1
    site_match=1
    for site_path in "${site_paths[@]}"; do
        [ -n "$site_path" ] || return 1
        expected_origin=$(canonical_absolute_path "$site_path/gunicorn/__init__.py") || return 1
        if [ "$selected_origin" = "$expected_origin" ]; then
            site_match=0
        fi
    done
    [ "$site_match" -eq 0 ] || return 1

    for record in "${records[@]:1}"; do
        [ -n "$record" ] || return 1
        IFS=$'\x1f' read -r record_type path origin kind extra <<< "$record"
        [ "$record_type" = 'PATH' ] || return 1
        [ -n "$path" ] && [ -z "$extra" ] || return 1
        case "$kind" in
            none|namespace)
                [ -z "$origin" ] || return 1
                ;;
            package|module)
                [ -n "$origin" ] || return 1
                ;;
            *)
                return 1
                ;;
        esac
        canonical_path=$(canonical_absolute_path "$path") || return 1
        canonical_origin=''
        if [ -n "$origin" ]; then
            canonical_origin=$(canonical_absolute_path "$origin") || return 1
        fi

        duplicate=0
        for index in "${!seen_paths[@]}"; do
            if [ "$canonical_path" = "${seen_paths[$index]}" ]; then
                [ "$kind" = "${seen_kinds[$index]}" ] && \
                    [ "$canonical_origin" = "${seen_origins[$index]}" ] || return 1
                duplicate=1
                break
            fi
        done
        [ "$duplicate" -eq 0 ] || continue
        seen_paths+=("$canonical_path")
        seen_origins+=("$canonical_origin")
        seen_kinds+=("$kind")

        site_match=1
        for site_path in "${site_paths[@]}"; do
            if [ "$canonical_path" = "$site_path" ]; then
                site_match=0
                break
            fi
        done
        if [ "$site_match" -eq 0 ]; then
            [ "$kind" = 'package' ] || return 1
            expected_origin=$(canonical_absolute_path "$canonical_path/gunicorn/__init__.py") || return 1
            [ "$canonical_origin" = "$expected_origin" ] || return 1
            gunicorn_site_packages_unambiguous "$canonical_path" || return 1
            trusted_candidates=$((trusted_candidates + 1))
            trusted_origin="$canonical_origin"
        else
            [ "$kind" = 'none' ] || return 1
        fi
    done

    [ "$trusted_candidates" -eq 1 ] || return 1
    [ -n "$trusted_origin" ] && [ "$selected_origin" = "$trusted_origin" ]
}
# Python-Suchpfade müssen vorhandene, absolute und kanonisch auflösbare
# Verzeichnisse innerhalb der vertrauten App- oder venv-Bäume sein. Externe
# Pfade und user-site bleiben ausgeschlossen. Eine Gunicorn-Moduldatei oder ein
# gleichnamiges Paket in einem App- oder venv-Suchpfad wird abgelehnt. Die
# Ausnahme ist ausschließlich das vom Interpreter nachgewiesene site-packages
# der vertrauten venv mit eindeutigem installiertem Gunicorn-Paket.
pythonpath_entry_allowed() {
    local candidate="$1" process_home="$2"
    local canonical active_app root root_real relative
    local site_packages_output site_packages_line site_match
    canonical=$(canonical_absolute_path "$candidate") || return 1
    [ -d "$canonical" ] || return 1
    if python_user_site_path "$canonical" "$process_home"; then
        return 1
    fi
    active_app=$(canonical_absolute_path "${ACTIVE_APP_DIR:-${APP_DIR:-}}") || return 1
    for root in "$ACTIVE_VENV_DIR" "${ACTIVATED_VENV_DIR:-}"; do
        [ -n "$root" ] || continue
        root_real=$(canonical_absolute_path "$root") || return 1
        path_is_within "$canonical" "$root_real" || continue
        relative="${canonical#"$root_real"/}"
        if [[ "$relative" =~ ^lib(64)?/python[0-9]+(\.[0-9]+)?/site-packages$ ]]; then
            site_packages_output=$(active_venv_site_packages) || return 1
            [ -n "$site_packages_output" ] || return 1
            site_match=1
            while IFS= read -r site_packages_line; do
                [ -n "$site_packages_line" ] || return 1
                if [ "$canonical" = "$site_packages_line" ]; then
                    site_match=0
                fi
            done <<< "$site_packages_output"
            [ "$site_match" -eq 0 ] || return 1
            gunicorn_site_packages_unambiguous "$canonical" || return 1
            return 0
        fi
        ! gunicorn_module_shadow_present "$canonical"
        return
    done
    if path_is_within "$canonical" "$active_app"; then
        ! gunicorn_module_shadow_present "$canonical"
        return
    fi
    return 1
}

validate_pythonpath_list() {
    local value="$1" separator="$2" process_home="$3"
    local entry
    local -a entries=()
    [ -n "$value" ] || return 0
    case "$separator" in
        :)
            case "$value" in
                :*|*:|*::*) return 1 ;;
            esac
            IFS=':' read -r -a entries <<< "$value"
            ;;
        ,)
            case "$value" in
                ,*|*,|*,,*) return 1 ;;
            esac
            IFS=',' read -r -a entries <<< "$value"
            ;;
        *) return 1 ;;
    esac
    [ "${#entries[@]}" -gt 0 ] || return 1
    for entry in "${entries[@]}"; do
        pythonpath_entry_allowed "$entry" "$process_home" || return 1
    done
}

# Dateioptionen werden gegen das feste App-Arbeitsverzeichnis kanonisch
# ausgewertet. Logdateien dürfen weiterhin unter .local/share oder .localized
# liegen und müssen nicht bereits existieren; tatsächliche user-site-Paketpfade
# werden gesondert erkannt. Pythonpfade durchlaufen die strengere obige
# Allowlist. Sämtliche argv- und Env-Optionen werden unabhängig von ihrer
# späteren Überschreibung validiert.
validate_gunicorn_options() {
    local process_home="$1"
    shift
    local -a options=("$@")
    local index=0 argument name value canonical
    gunicorn_options_match "${options[@]}" || return 1
    while [ "$index" -lt "${#options[@]}" ]; do
        argument="${options[$index]}"
        case "$argument" in
            *=*)
                name="${argument%%=*}"
                value="${argument#*=}"
                index=$((index + 1))
                ;;
            *)
                name="$argument"
                index=$((index + 1))
                value="${options[$index]:-}"
                index=$((index + 1))
                ;;
        esac
        case "$name" in
            --pythonpath)
                validate_pythonpath_list "$value" ',' "$process_home" || return 1
                ;;
            --pid|--access-logfile|--error-logfile)
                if [ "$value" = '-' ] && [ "$name" != '--pid' ]; then
                    :
                else
                    case "$value" in
                        /*) canonical=$(canonical_absolute_path "$value") || return 1 ;;
                        *)
                            canonical=$(canonical_absolute_path \
                                "${ACTIVE_APP_DIR:-${APP_DIR:-}}/$value") || return 1
                            ;;
                    esac
                    ! python_user_site_path "$canonical" "$process_home" || return 1
                fi
                ;;
        esac
    done
}

# Bei '-m gunicorn' darf weder das Arbeitsverzeichnis noch ein Suchpfad eine
# gleichnamige Moduldatei oder ein Paket bereitstellen. Diese Prüfung sichert
# zusätzlich den festen CWD und das ausdrücklich erlaubte App-Verzeichnis.
gunicorn_module_shadow_present() {
    local directory="$1" candidate
    [ -n "$directory" ] || return 0
    for candidate in \
        "$directory/gunicorn" \
        "$directory/gunicorn.py" \
        "$directory/gunicorn.pyc" \
        "$directory/gunicorn.so" \
        "$directory"/gunicorn.*.so; do
        if [ -e "$candidate" ] || [ -L "$candidate" ]; then
            return 0
        fi
    done
    return 1
}

# Die Identität wird aus einzelnen argv-Einträgen abgeleitet, nicht aus einem
# Substring über die gesamte Commandline. Ausschließlich der eindeutige
# Modulstart mit dem Python-Interpreter der aktivierten venv ist zulässig.
# NUL-getrenntes mapfile erhält auch leere und letzte Argumente vollständig.
gunicorn_cmdline_matches() {
    local check_pid="$1"
    local argv0_base
    local -a argv=()

    [ -r "/proc/$check_pid/cmdline" ] || return 1
    if ! mapfile -d '' -t argv < "/proc/$check_pid/cmdline" 2>/dev/null; then
        return 1
    fi
    [ "${#argv[@]}" -ge 4 ] || return 1

    argv0_base="${argv[0]:-}"
    argv0_base="${argv0_base##*/}"
    [[ "$argv0_base" =~ ^python([0-9]+(\.[0-9]+)?)?$ ]] || return 1
    [ "${argv[1]:-}" = '-m' ] || return 1
    [ "${argv[2]:-}" = 'gunicorn' ] || return 1
    [ "${argv[3]:-}" = 'tomb.wsgi:application' ] || return 1
    gunicorn_options_match "${argv[@]:4}"
}

# /proc/.../children ist ein optionales Kernel-Interface und fehlt auf manchen
# Linux-Systemen. ps wird bereits für die Prozessidentität benötigt und liefert
# die Elternbeziehung ebenfalls. Nur eine eindeutige zweispaltige Ausgabe wird
# akzeptiert; fehlerhafte oder mehrspaltige Zeilen brechen die Ermittlung ab.
gunicorn_worker_pids() {
    local master_pid="$1" process_table pid ppid remainder output=''
    case "$master_pid" in
        ''|*[!0-9]*|0) return 1 ;;
    esac
    if ! process_table=$(ps -eo pid=,ppid= 2>/dev/null); then
        return 1
    fi
    [ -n "${process_table//[[:space:]]/}" ] || return 1
    while read -r pid ppid remainder; do
        [ -n "${pid}${ppid}${remainder}" ] || continue
        case "$pid" in
            ''|*[!0-9]*|0) return 1 ;;
        esac
        case "$ppid" in
            ''|*[!0-9]*) return 1 ;;
        esac
        [ -z "$remainder" ] || return 1
        if [ "$ppid" -eq "$master_pid" ]; then
            output+="${output:+ }$pid"
        fi
    done <<< "$process_table"
    [ -z "$output" ] || printf '%s\n' "$output"
}

# Vor HUP werden alle alten Worker samt Generationstoken festgehalten. Nur
# genau diese Prozesse dürfen während des begrenzten Graceful Shutdown
# unvollständig sein. Eine numerisch wiederverwendete PID gilt als neuer Worker.
capture_hup_worker_generations() {
    local master_pid="$1" children child token
    local -a child_pids=()
    HUP_OLD_WORKER_PIDS=()
    HUP_OLD_WORKER_GENERATIONS=()
    children=$(gunicorn_worker_pids "$master_pid") || return 1
    read -r -a child_pids <<< "$children"
    [ "${#child_pids[@]}" -gt 0 ] || return 1
    for child in "${child_pids[@]}"; do
        case "$child" in
            ''|*[!0-9]*|0) return 1 ;;
        esac
        token=$(process_generation_token "$child" 2>/dev/null) || return 1
        HUP_OLD_WORKER_PIDS+=("$child")
        HUP_OLD_WORKER_GENERATIONS+=("$token")
    done
}

hup_old_worker_token() {
    local candidate="$1" index
    for index in "${!HUP_OLD_WORKER_PIDS[@]}"; do
        if [ "${HUP_OLD_WORKER_PIDS[$index]}" = "$candidate" ]; then
            printf '%s\n' "${HUP_OLD_WORKER_GENERATIONS[$index]}"
            return 0
        fi
    done
    return 1
}

hup_worker_snapshot_unchanged() {
    local master_pid="$1" children child token found index
    local current_count=0
    local -a child_pids=()
    children=$(gunicorn_worker_pids "$master_pid") || return 1
    read -r -a child_pids <<< "$children"
    [ "${#child_pids[@]}" -eq "${#HUP_OLD_WORKER_PIDS[@]}" ] || return 1
    for child in "${child_pids[@]}"; do
        current_count=$((current_count + 1))
        token=$(process_generation_token "$child" 2>/dev/null) || return 1
        found=1
        for index in "${!HUP_OLD_WORKER_PIDS[@]}"; do
            if [ "${HUP_OLD_WORKER_PIDS[$index]}" = "$child" ] && \
                [ "${HUP_OLD_WORKER_GENERATIONS[$index]}" = "$token" ]; then
                found=0
                break
            fi
        done
        [ "$found" -eq 0 ] || return 1
    done
    [ "$current_count" -eq "${#HUP_OLD_WORKER_PIDS[@]}" ]
}

check_gunicorn_pid() {
    local check_pid="$1"
    local mode="${2:-strict}"
    local process_args children child old_token current_token
    local valid_workers=0 valid_new_workers=0
    local transition_workers=0 old_workers_remaining=0
    local -a child_pids=()

    case "$mode" in
        strict|hup-transition) ;;
        *) fail "Unbekannter Prüfmodus für Worker: $mode." ;;
    esac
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
    # Master wird deshalb zusätzlich über seine Worker-Kindprozesse nachgewiesen.
    if ! children=$(gunicorn_worker_pids "$check_pid"); then
        fail "Worker-Kindprozesse von Gunicorn-Master $check_pid sind nicht ermittelbar."
    fi
    [ -n "${children//[[:space:]]/}" ] || \
        fail "PID $check_pid ist kein nachweisbarer TOMB-Gunicorn-Master mit Worker-Kindprozess."
    read -r -a child_pids <<< "$children"
    for child in "${child_pids[@]}"; do
        case "$child" in
            ''|*[!0-9]*|0)
                if [ "$mode" = 'hup-transition' ]; then
                    transition_workers=$((transition_workers + 1))
                    continue
                fi
                fail "Ungültige Worker-PID in den Prozessdaten von $check_pid."
                ;;
        esac
        if [ "$mode" = 'hup-transition' ]; then
            old_token=''
            current_token=''
            if old_token=$(hup_old_worker_token "$child" 2>/dev/null); then
                if ! current_token=$(process_generation_token "$child" 2>/dev/null); then
                    transition_workers=$((transition_workers + 1))
                    continue
                fi
                if [ "$current_token" = "$old_token" ]; then
                    old_workers_remaining=$((old_workers_remaining + 1))
                    if ! ( gunicorn_cmdline_matches "$child" && \
                        check_gunicorn_python_environment "$child" ) 2>/dev/null; then
                        transition_workers=$((transition_workers + 1))
                    fi
                    continue
                fi
            elif ! current_token=$(process_generation_token "$child" 2>/dev/null); then
                transition_workers=$((transition_workers + 1))
                continue
            fi
            # Unknown und numerisch wiederverwendete PIDs sind neue Worker.
            # Die Generation muss lesbar und numerisch sein, damit ein alter
            # Prozess nicht durch einen unprüfbaren Token als neu gilt.
            if ( gunicorn_cmdline_matches "$child" && \
                check_gunicorn_python_environment "$child" ) 2>/dev/null; then
                valid_new_workers=$((valid_new_workers + 1))
            else
                transition_workers=$((transition_workers + 1))
            fi
        else
            if ! gunicorn_cmdline_matches "$child"; then
                fail "Worker-Kindprozess $child von Gunicorn-Master $check_pid hat keine eindeutige TOMB-Gunicorn-Identität."
            fi
            check_gunicorn_python_environment "$child"
            valid_workers=$((valid_workers + 1))
        fi
    done
    if [ "$mode" = 'hup-transition' ]; then
        [ "$valid_new_workers" -ge 1 ] || return 2
        [ "$old_workers_remaining" -eq 0 ] || return 2
        [ "$transition_workers" -eq 0 ] || return 2
        return 0
    fi
    [ "$valid_workers" -ge 1 ] || \
        fail "PID $check_pid ist kein nachweisbarer TOMB-Gunicorn-Master mit passendem Worker-Kindprozess."
}

check_runtime_process_identity() {
    local check_pid="$1" mode="$2" status
    if [ "$mode" = 'hup' ]; then
        check_gunicorn_pid "$check_pid" hup-transition || {
            status=$?
            return "$status"
        }
    else
        check_gunicorn_pid "$check_pid" strict || {
            status=$?
            return "$status"
        }
    fi
    check_gunicorn_python_environment "$check_pid"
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
    local candidate user_home
    candidate=$(canonical_absolute_path "${1:-}") || return 1
    user_home=$(canonical_absolute_path "${2:-}") || return 1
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
    local process_args env_line
    local process_virtual_env='' process_path='' process_pythonpath='' process_pythonuserbase='' process_home=''
    local process_pythonnousersite='' process_gunicorn_cmd_args='' process_pythonhome=''
    local process_pythonsafepath='' process_pythonplatlibdir=''
    local virtual_env_seen=0 path_seen=0 pythonpath_seen=0 pythonuserbase_seen=0
    local home_seen=0 pythonnousersite_seen=0 gunicorn_cmd_args_seen=0 pythonhome_seen=0
    local pythonsafepath_seen=0 pythonplatlibdir_seen=0
    local argv0='' argv0_base='' resolved='' resolved_dir='' expected_python='' expected_bin_dir=''
    local process_venv_real='' active_venv_real='' activated_venv_real=''
    local process_cwd_real='' active_app_dir='' process_home_real='' canonical_entry=''
    local maps_status maps_matches='' maps_line mapped_path=''
    local map_address map_perms map_offset map_dev map_inode
    local site_packages_output='' site_packages_line=''
    local site_package_candidates=0
    local -a argv=()
    local -a env_entries=()
    local -a env_gunicorn_args=()

    if ! process_args=$(ps -p "$check_pid" -o args= 2>/dev/null); then
        fail "Python-Umgebung von Gunicorn-Master $check_pid ist nicht prüfbar."
    fi
    [ -n "$process_args" ] || \
        fail "Python-Umgebung von Gunicorn-Master $check_pid ist nicht prüfbar."
    [ -r "/proc/$check_pid/cmdline" ] && [ -r "/proc/$check_pid/environ" ] || \
        fail "Python-Umgebung von Gunicorn-Master $check_pid ist nicht eindeutig über /proc prüfbar. Update abgebrochen."

    if ! mapfile -d '' -t argv < "/proc/$check_pid/cmdline" 2>/dev/null; then
        fail "Startbefehl von Gunicorn-Master $check_pid ist nicht lesbar."
    fi
    if ! mapfile -d '' -t env_entries < "/proc/$check_pid/environ" 2>/dev/null; then
        fail "Prozessumgebung von Gunicorn-Master $check_pid ist nicht lesbar."
    fi
    [ "${#argv[@]}" -gt 0 ] || fail "Startbefehl von Gunicorn-Master $check_pid ist leer."
    [ "${#env_entries[@]}" -gt 0 ] || \
        fail "Prozessumgebung von Gunicorn-Master $check_pid ist leer oder nicht auswertbar."
    if ! gunicorn_cmdline_matches "$check_pid"; then
        fail "Startbefehl von Gunicorn-Master $check_pid ist nicht eindeutig als TOMB-Modulstart nachweisbar."
    fi
    argv0="${argv[0]:-}"
    [ -n "$argv0" ] || fail "Startbefehl von Gunicorn-Master $check_pid ist leer."

    # Sicherheitsrelevante Umgebungswerte werden eindeutig gelesen. Doppelte
    # Schlüssel werden abgelehnt, statt abhängig von der Lesereihenfolge einen
    # scheinbar sicheren ersten oder letzten Wert zu akzeptieren.
    for env_line in "${env_entries[@]}"; do
        case "$env_line" in
            VIRTUAL_ENV=*)
                [ "$virtual_env_seen" -eq 0 ] || fail "Doppelte VIRTUAL_ENV-Angabe bei Gunicorn-Master $check_pid."
                process_virtual_env="${env_line#*=}"; virtual_env_seen=1
                ;;
            PATH=*)
                [ "$path_seen" -eq 0 ] || fail "Doppelte PATH-Angabe bei Gunicorn-Master $check_pid."
                process_path="${env_line#*=}"; path_seen=1
                ;;
            HOME=*)
                [ "$home_seen" -eq 0 ] || fail "Doppelte HOME-Angabe bei Gunicorn-Master $check_pid."
                process_home="${env_line#*=}"; home_seen=1
                ;;
            PYTHONPATH=*)
                [ "$pythonpath_seen" -eq 0 ] || fail "Doppelte PYTHONPATH-Angabe bei Gunicorn-Master $check_pid."
                process_pythonpath="${env_line#*=}"; pythonpath_seen=1
                ;;
            PYTHONUSERBASE=*)
                [ "$pythonuserbase_seen" -eq 0 ] || fail "Doppelte PYTHONUSERBASE-Angabe bei Gunicorn-Master $check_pid."
                process_pythonuserbase="${env_line#*=}"; pythonuserbase_seen=1
                ;;
            PYTHONNOUSERSITE=*)
                [ "$pythonnousersite_seen" -eq 0 ] || fail "Doppelte PYTHONNOUSERSITE-Angabe bei Gunicorn-Master $check_pid."
                process_pythonnousersite="${env_line#*=}"; pythonnousersite_seen=1
                ;;
            GUNICORN_CMD_ARGS=*)
                [ "$gunicorn_cmd_args_seen" -eq 0 ] || fail "Doppelte GUNICORN_CMD_ARGS-Angabe bei Gunicorn-Master $check_pid."
                process_gunicorn_cmd_args="${env_line#*=}"; gunicorn_cmd_args_seen=1
                ;;
            PYTHONHOME=*)
                [ "$pythonhome_seen" -eq 0 ] || fail "Doppelte PYTHONHOME-Angabe bei Gunicorn-Master $check_pid."
                process_pythonhome="${env_line#*=}"; pythonhome_seen=1
                ;;
            PYTHONSAFEPATH=*)
                [ "$pythonsafepath_seen" -eq 0 ] || fail "Doppelte PYTHONSAFEPATH-Angabe bei Gunicorn-Master $check_pid."
                process_pythonsafepath="${env_line#*=}"; pythonsafepath_seen=1
                ;;
            PYTHONPLATLIBDIR=*)
                [ "$pythonplatlibdir_seen" -eq 0 ] || fail "Doppelte PYTHONPLATLIBDIR-Angabe bei Gunicorn-Master $check_pid."
                process_pythonplatlibdir="${env_line#*=}"; pythonplatlibdir_seen=1
                ;;
        esac
    done

    [ -n "$process_path" ] || \
        fail "PATH von Gunicorn-Master $check_pid ist nicht auswertbar. Update abgebrochen."
    [ -n "$process_home" ] || \
        fail "HOME von Gunicorn-Master $check_pid ist nicht auswertbar. Update abgebrochen."
    [ "$process_pythonnousersite" = '1' ] || \
        fail "PYTHONNOUSERSITE=1 von Gunicorn-Master $check_pid fehlt oder ist nicht eindeutig. Update abgebrochen."
    if ! process_home_real=$(canonical_absolute_path "$process_home"); then
        fail "HOME von Gunicorn-Master $check_pid ist nicht absolut und eindeutig auflösbar."
    fi
    [ "$pythonhome_seen" -eq 0 ] || \
        fail "PYTHONHOME ist bei Gunicorn-Master $check_pid bereits als Schlüssel vorhanden und nicht zulässig."
    [ "$pythonsafepath_seen" -eq 0 ] || \
        fail "PYTHONSAFEPATH ist bei Gunicorn-Master $check_pid nicht für die eindeutige Suchpfad-Rekonstruktion zulässig."
    [ "$pythonplatlibdir_seen" -eq 0 ] || \
        fail "PYTHONPLATLIBDIR ist bei Gunicorn-Master $check_pid nicht für die eindeutige site-packages-Rekonstruktion zulässig."

    # Der Standardsuchpfad für gunicorn.conf.py und die Modulauflösung von
    # '-m gunicorn' müssen eindeutig sein. Ein wechselnder Arbeitsordner,
    # Daemon-Modus, Konfigurationsdateien und Modul-Shadowing sind deshalb
    # in der Start-Allowlist beziehungsweise im festen APP_DIR ausgeschlossen.
    if ! process_cwd_real=$(process_working_directory "$check_pid"); then
        fail "Arbeitsverzeichnis von Gunicorn-Master $check_pid ist nicht prüfbar."
    fi
    if ! active_app_dir=$(canonical_absolute_path "${ACTIVE_APP_DIR:-${APP_DIR:-$ACTIVE_VENV_DIR}}"); then
        fail "APP_DIR ist nicht eindeutig auflösbar."
    fi
    [ "$process_cwd_real" = "$active_app_dir" ] || \
        fail "Arbeitsverzeichnis von Gunicorn-Master $check_pid entspricht nicht APP_DIR $active_app_dir."
    if [ -e "$active_app_dir/gunicorn.conf.py" ] || [ -L "$active_app_dir/gunicorn.conf.py" ]; then
        fail "Gunicorn-Konfigurationsdatei $active_app_dir/gunicorn.conf.py ist nicht zulässig."
    fi
    if gunicorn_module_shadow_present "$active_app_dir"; then
        fail "APP_DIR $active_app_dir enthält eine mehrdeutige Gunicorn-Moduldatei oder ein gleichnamiges Paket."
    fi

    # Alle Optionsquellen werden semantisch geprüft, auch wenn argv einen
    # Env-Wert später überschreibt. Pythonpfade müssen vorhandene, kanonische
    # Verzeichnisse aus der kleinen Vertrauens-Allowlist sein.
    if ! validate_gunicorn_options "$process_home_real" "${argv[@]:4}"; then
        fail "Gunicorn-Master $check_pid verwendet unzulässige, nicht kanonische oder mehrdeutige Optionswerte."
    fi
    if [ -n "$process_pythonpath" ] && \
        ! validate_pythonpath_list "$process_pythonpath" ':' "$process_home_real"; then
        fail "PYTHONPATH von Gunicorn-Master $check_pid enthält einen unzulässigen, relativen, nicht vorhandenen oder nicht kanonischen Suchpfad."
    fi
    if [ -n "$process_gunicorn_cmd_args" ]; then
        if ! parse_gunicorn_cmd_args "$process_gunicorn_cmd_args"; then
            fail "GUNICORN_CMD_ARGS von Gunicorn-Master $check_pid ist nicht eindeutig oder enthält unzulässige Optionen, Quotierung oder Metazeichen."
        fi
        env_gunicorn_args=("${PARSED_GUNICORN_CMD_ARGS[@]}")
        if ! validate_gunicorn_options "$process_home_real" "${env_gunicorn_args[@]}"; then
            fail "GUNICORN_CMD_ARGS von Gunicorn-Master $check_pid enthält unzulässige oder nicht kanonische Optionswerte."
        fi
    fi

    if [ -n "$process_virtual_env" ]; then
        if ! process_venv_real=$(canonical_absolute_path "$process_virtual_env") || \
            ! active_venv_real=$(canonical_absolute_path "$ACTIVE_VENV_DIR"); then
            fail "VIRTUAL_ENV von Gunicorn-Master $check_pid ist nicht auflösbar."
        fi
        activated_venv_real=''
        if [ -n "${ACTIVATED_VENV_DIR:-}" ]; then
            activated_venv_real=$(canonical_absolute_path "$ACTIVATED_VENV_DIR") || \
                fail "Aktivierte VENV_DIR ist nicht auflösbar."
        fi
        if [ "$process_venv_real" != "$active_venv_real" ] && \
            [ "$process_venv_real" != "$activated_venv_real" ]; then
            fail "Laufende Python-Umgebung von Gunicorn-Master $check_pid passt nicht zur konfigurierten VENV_DIR $ACTIVE_VENV_DIR. Update abgebrochen."
        fi
    fi

    # argv0 muss tatsächlich der erwartete Python-Interpreter der aktivierten
    # venv sein. Der Elternpfad wird physikalisch aufgelöst, ohne den
    # Interpreter-Symlink selbst aufzulösen. Der inode-Vergleich bindet argv0
    # an venv/bin/python.
    argv0_base="${argv0##*/}"
    if [[ ! "$argv0_base" =~ ^python([0-9]+(\.[0-9]+)?)?$ ]]; then
        fail "Python-Interpreter von Gunicorn-Master $check_pid ist nicht eindeutig als venv/bin/python nachweisbar. Update abgebrochen."
    fi
    if [[ "$argv0" = /* ]]; then
        resolved="$argv0"
    else
        if ! resolved=$(cd "/proc/$check_pid/cwd" 2>/dev/null && PATH="$process_path" type -P "$argv0" 2>/dev/null); then
            fail "Python-Interpreter von Gunicorn-Master $check_pid ist über PATH nicht eindeutig auflösbar. Update abgebrochen."
        fi
        case "$resolved" in
            /*) ;;
            *) resolved="$process_cwd_real/$resolved" ;;
        esac
    fi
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

    # Das eigentliche site-packages steht auch ohne PYTHONPATH automatisch im
    # Import-Suchpfad. Über alle vom Interpreter gemeldeten vorhandenen Pfade
    # darf genau ein Gunicorn-Kandidat existieren und dieser muss ein eindeutiges
    # reguläres Paket sein. Fehlende, doppelte oder konkurrierende Kandidaten
    # brechen vor Fetch und Restart ab.
    if ! site_packages_output=$(active_venv_site_packages); then
        fail "Tatsächliches site-packages des vertrauten Python-Interpreters ist nicht nachweisbar. Update abgebrochen."
    fi
    [ -n "$site_packages_output" ] || \
        fail "Tatsächliches site-packages des vertrauten Python-Interpreters ist leer. Update abgebrochen."
    while IFS= read -r site_packages_line; do
        [ -n "$site_packages_line" ] || \
            fail "Interpreter-Suchpfad enthält eine leere site-packages-Angabe. Update abgebrochen."
        if gunicorn_site_packages_candidate_present "$site_packages_line"; then
            site_package_candidates=$((site_package_candidates + 1))
            if ! gunicorn_site_packages_unambiguous "$site_packages_line"; then
                fail "Tatsächliches site-packages $site_packages_line enthält kein eindeutiges reguläres Gunicorn-Paket. Update abgebrochen."
            fi
        fi
    done <<< "$site_packages_output"
    [ "$site_package_candidates" -eq 1 ] || \
        fail "Gunicorn ist in den tatsächlichen site-packages nicht genau einmal eindeutig nachweisbar. Update abgebrochen."
    if ! gunicorn_automatic_import_origin_unambiguous "$process_cwd_real" "$process_pythonpath"; then
        fail "Automatische Python-Suchpfade oder die reale Gunicorn-Loader-Herkunft sind nicht eindeutig. Update abgebrochen."
    fi

    if ! gunicorn_options_match "${argv[@]:4}"; then
        fail "Gunicorn-Master $check_pid verwendet unzulässige oder mehrdeutige Optionen nach der App."
    fi

    if [ -n "$process_pythonuserbase" ] && ! python_path_in_active_venv "$process_pythonuserbase"; then
        fail "Laufender Gunicorn-Master $check_pid verwendet eine abweichende Python-Basis statt der konfigurierten VENV_DIR $ACTIVE_VENV_DIR. Update abgebrochen."
    fi

    # Die Maps-Prüfung ergänzt argv und Umgebung um bereits geladene native
    # Module. Alle Zeilen mit Namensteil .local werden vor dem Vergleich
    # kanonisiert; .local/share und .localized werden dabei nicht pauschal
    # als Paketpfade gewertet.
    [ -r "/proc/$check_pid/maps" ] || \
        fail "Geladene Module von Gunicorn-Master $check_pid sind über /proc/$check_pid/maps nicht prüfbar. Update abgebrochen."
    maps_matches=''
    maps_status=0
    maps_matches=$(grep -F -e '.local' "/proc/$check_pid/maps" 2>/dev/null) || maps_status=$?
    case "$maps_status" in
        0)
            [ -n "$maps_matches" ] || \
                fail "Prozess-Maps von Gunicorn-Master $check_pid enthalten widersprüchliche Daten. Update abgebrochen."
            while IFS= read -r maps_line; do
                [ -n "$maps_line" ] || continue
                mapped_path=''
                if ! read -r map_address map_perms map_offset map_dev map_inode mapped_path <<< "$maps_line"; then
                    fail "Prozess-Maps von Gunicorn-Master $check_pid sind nicht auswertbar. Update abgebrochen."
                fi
                [ -n "$mapped_path" ] || \
                    fail "Prozess-Maps von Gunicorn-Master $check_pid enthalten einen nicht auswertbaren Pfad. Update abgebrochen."
                case "$mapped_path" in
                    *' (deleted)') mapped_path="${mapped_path:0:${#mapped_path}-10}" ;;
                esac
                if python_user_site_path "$mapped_path" "$process_home_real"; then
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
            ( check_runtime_process_identity "$candidate" "$mode" ) 2>/dev/null; then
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
    capture_hup_worker_generations "$pid" || \
        fail 'Ausgangszustand der Gunicorn-Worker vor HUP konnte nicht erfasst werden.'
    hup_worker_snapshot_unchanged "$pid" || \
        fail 'Workerbestand hat sich vor HUP verändert. Update abgebrochen.'
    RUNTIME_GENERATION="$INITIAL_RUNTIME_GENERATION"
    kill -HUP "$pid" || fail 'Gunicorn-Reload fehlgeschlagen.'
    wait_for_runtime hup "$RUNTIME_GENERATION"
fi

http_code='000'
for attempt in 1 2 3 4 5; do
    http_code='000'
    # Die HUP-Transition einschließlich Drain-Warten ist bereits abgeschlossen.
    # Readiness und Abschluss kennen deshalb keine Ausnahme mehr für Worker.
    if ( check_gunicorn_pid "$pid" strict && \
        check_gunicorn_python_environment "$pid" && \
        check_runtime_generation "$pid" "$RUNTIME_GENERATION" ) 2>/dev/null; then
        http_code=$(curl --noproxy '*' --max-time 5 -sS -o /dev/null -w '%{http_code}' "http://127.0.0.1:${PORT}/readiness/" || true)
    fi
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
