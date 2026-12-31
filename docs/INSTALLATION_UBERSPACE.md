# Installation on Uberspace

German: [INSTALLATION_UBERSPACE.de.md](INSTALLATION_UBERSPACE.de.md)

## Requirements

- Uberspace account on version 8 and SSH access
- Python 3.11 or newer
- PostgreSQL database and database user
- Gettext with `msgfmt` for `compilemessages`
- For updates: a clean Git working tree on the intended branch

## Fresh installation with the install script

The script is intended for a new, empty application directory. It clones the
repository, creates `venv` inside the application directory, writes
`~/.tomb.conf`, and creates a new `.env` with `DEBUG=False` and a random secret
key. For the default `tomb.service`, it creates a systemd user service file.
It does not overwrite existing installations or service files. The service is
enabled only after the printed initialization steps.

Create the PostgreSQL database first using the Uberspace documentation, then run:

```bash
curl -fsSL https://raw.githubusercontent.com/achlys75/tomb/main/scripts/install.sh -o "$HOME/tomb-install.sh"
bash "$HOME/tomb-install.sh"
```

The default interpreter is `python3.14`. Override it when needed:

```bash
PYTHON_BIN=python3.12 bash "$HOME/tomb-install.sh"
```

`GIT_BRANCH` and the matching raw URL can be used for a test branch. Use `main`
for production. The script prints the remaining initialization steps. Database
credentials belong in `.env`, not in `~/.tomb.conf`.

## Manual or existing installation

### 1. Repository and virtual environment

```bash
git clone https://github.com/achlys75/tomb.git ~/tomb
cd ~/tomb
python3.14 -m venv venv
source venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
```

### 2. PostgreSQL database

```bash
uberspace tool postgresql database add "${USER}_tomb"
uberspace tool postgresql database list
```

Additional databases must start with the Uberspace username. The default
database and user are both named like the account. The corresponding PostgreSQL
password is stored in `~/.pgpass`. Use the actual names and password in the
configuration below.

### 3. Configure the environment

```bash
cp .env.example .env
chmod 600 .env
python -c "import secrets; print(secrets.token_urlsafe(50))"
```

Put the generated value in `.env` as `DJANGO_SECRET_KEY`. The key is mandatory;
there is no insecure fallback. Set at least:

```bash
DEBUG=False
DJANGO_SECRET_KEY=<generated-key>
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,yourdomain.uberspace.de
CSRF_TRUSTED_ORIGINS=https://yourdomain.uberspace.de
TOMB_LANGUAGE=de

DB_NAME=<youruser>_tomb
DB_USER=<youruser>
DB_PASSWORD=<your-db-password>
DB_HOST=localhost
DB_PORT=5432
```

`TOMB_LANGUAGE` sets the default language to `de` or `en`. Users can still switch
languages in the UI.

Secure session and CSRF cookies are available for HTTPS. Enable
`SECURE_SSL_REDIRECT`, `SECURE_PROXY_SSL_HEADER`, and `SECURE_HSTS_SECONDS` only
after verifying how the Uberspace web backend handles `X-Forwarded-Proto`.
Incorrect proxy settings can cause redirect loops or missing HSTS. HTTPS
redirection can instead be handled by the web server.

### 4. Create the update configuration

`scripts/update.sh` requires `~/.tomb.conf`:

```bash
cat > "$HOME/.tomb.conf" <<'EOF'
APP_DIR="$HOME/tomb"
VENV_DIR="$HOME/tomb/venv"
GIT_BRANCH="main"
DB_NAME="<youruser>_tomb"
DB_USER="<youruser>"
DB_HOST="localhost"
DB_PORT="5432"
PORT="8001"
PID_FILE="$HOME/tomb/gunicorn.pid"
BACKUP_DIR="$HOME/backups/tomb"
SYSTEMD_SERVICE="tomb.service"
SUPERVISORD_PROGRAM=""
EOF
chmod 600 "$HOME/.tomb.conf"
```

Keep `DB_PASSWORD` only in `.env`. On Uberspace 8, enter the actual systemd
user service name in `SYSTEMD_SERVICE`. For a manual PID installation, leave
both service names empty. Only for legacy supervisord installations, set
`SUPERVISORD_PROGRAM` and leave `SYSTEMD_SERVICE` empty. Never set both service
names. Restrict the file with `chmod 600 ~/.tomb.conf`.

### 5. Initialize the database and static files

```bash
cd ~/tomb
source venv/bin/activate
python manage.py check
python manage.py migrate
python manage.py migrate --check
python manage.py compilemessages
python manage.py seed_genres
python manage.py createsuperuser
python manage.py collectstatic --noinput
```

`seed_genres` adds the curated list. `reset_genres` is destructive: it deletes all
genres and their media assignments. Use it only after a backup and explicit
confirmation.

### 6. Start Gunicorn

After the initialization steps, load and start the service prepared by the
install script:

```bash
systemctl --user daemon-reload
systemctl --user enable --now tomb.service
systemctl --user status tomb.service
```

For a manual installation without an existing service file, create the service
as described in the Uberspace guide. This command also starts and enables it:

```bash
uberspace service add tomb \
  "$HOME/tomb/venv/bin/python -m gunicorn tomb.wsgi:application --bind 0.0.0.0:8001 --workers 2" \
  --workdir "$HOME/tomb" \
  --directive Environment=PYTHONNOUSERSITE=1 \
  --directive Environment=PYTHONPATH= \
  --directive Environment=GUNICORN_CMD_ARGS= \
  --directive Environment=VIRTUAL_ENV="$HOME/tomb/venv" \
  --directive UnsetEnvironment=PYTHONHOME \
  --directive UnsetEnvironment=PYTHONUSERBASE \
  --directive Restart=always --directive RestartSec=5
```

For an installation without systemd, start Gunicorn with a PID file instead:

```bash
cd "$HOME/tomb"
source venv/bin/activate
unset PYTHONPATH PYTHONUSERBASE GUNICORN_CMD_ARGS PYTHONHOME
export PYTHONNOUSERSITE=1
mkdir -p "$HOME/.local/share/tomb"
nohup "$HOME/tomb/venv/bin/python" -m gunicorn tomb.wsgi:application \
  --bind 0.0.0.0:8001 --workers 2 --pid "$HOME/tomb/gunicorn.pid" \
  >> "$HOME/.local/share/tomb/gunicorn.log" 2>&1 &
```

The start deliberately uses the activated venv's Python interpreter and
`-m gunicorn`. The update rejects direct execution of `venv/bin/gunicorn`, the
script form `venv/bin/python venv/bin/gunicorn`, and `--daemon`.
`PYTHONNOUSERSITE=1` must be visible in the environment of the master and every
worker. `PYTHONPATH`, `--pythonpath`, and `GUNICORN_CMD_ARGS` may be absent or
empty. Set values are subject to the allowlist, canonicalization, and parsing
rules below. External, relative, and actual user-site package paths are
prohibited, and `PYTHONHOME` must not be set. For an existing installation,
adjust the service or start configuration accordingly and restart the service
in a controlled manner before updating.

Uberspace 8 uses systemd user services, not supervisord. Legacy supervisord
configurations are supported by the update script only as a fallback.

### 7. Configure the web backend and verify

```bash
uberspace web backend add yourdomain.uberspace.de/ port 8001
uberspace web backend list
curl --noproxy '*' -i http://127.0.0.1:8001/readiness/
```

Expect HTTP 200 and `{"status": "ok"}`. The endpoint runs `SELECT 1` on the
configured database and reports a database outage as HTTP 503. Every response,
including HTTP 405, contains `Cache-Control: no-store`. The endpoint is exempt
from HTTPS redirection so that the local check also works with
`SECURE_SSL_REDIRECT=True`. Then open https://yourdomain.uberspace.de in a
browser.

## Updates

For a stable release, specify the annotated tag explicitly:

```bash
cd ~/tomb
TARGET_TAG=v0.1.4 bash scripts/update.sh
```

For the first update to 0.1.4, download the new script directly from the release
so that the old update procedure is not used:

```bash
curl -fsSL https://raw.githubusercontent.com/achlys75/tomb/v0.1.4/scripts/update.sh -o /tmp/tomb-update.sh
TARGET_TAG=v0.1.4 bash /tmp/tomb-update.sh
```

Without `TARGET_TAG`, the current head of `origin/$GIT_BRANCH` is the target.
Specifying the tag is recommended for production releases. If the branch has
advanced beyond the tag, `TARGET_TAG` still selects exactly the resolved tag
commit.

The backup requires `pg_dump` with `--exclude-extension`. The extension option
is available since PostgreSQL 17. On Uberspace 8, use the version provided by
the manual; the manual currently specifies PostgreSQL 18. The script checks
this option before `git fetch`. Run `pg_dump --version` to display the installed
version.

By default, `pg_dump` creates a consistent snapshot even while the database is
in use. `--single-transaction` is not a `pg_dump` option; it is used separately
for restoration with `psql`. See the
[PostgreSQL 18 documentation for `pg_dump`](https://www.postgresql.org/docs/18/app-pgdump.html).

The script performs these controlled steps:

1. Check the branch, clean working tree, virtual environment, application process,
   and `pg_dump` capabilities. Before `git fetch`, compare the Python environment
   of the running Gunicorn master with the activated `VENV_DIR`. This applies to
   PID, systemd, and supervisord operation. Only
   `venv/bin/python -m gunicorn tomb.wsgi:application` is accepted, with options
   only after the app. The allowlist contains only `--bind`, `--workers`,
   `--threads`, `--worker-class` (`sync` or `gthread`), `--worker-connections`,
   `--backlog`, `--max-requests`, `--max-requests-jitter`, `--timeout`,
   `--graceful-timeout`, `--keep-alive`, `--limit-request-line`,
   `--limit-request-fields`, `--limit-request-field_size`, `--log-level`, `--pid`,
   `--pythonpath`, `--access-logfile`, and `--error-logfile`, each with exactly
   one value and the ranges defined in the script. Helper scripts, script and
   shebang starts, `--daemon`, `--config`, `--chdir`, unknown options, and extra
   arguments are rejected. argv0 must
   be provably identical to `venv/bin/python` by path and inode. Every worker
   child undergoes the same identity, interpreter, and environment checks as the
   master. A different interpreter or `VIRTUAL_ENV`, missing
   `PYTHONNOUSERSITE=1`, invalid `PYTHONPATH` or `GUNICORN_CMD_ARGS` values, set
   `PYTHONHOME`, `PYTHONSAFEPATH`, or `PYTHONPLATLIBDIR`, duplicate
   security-relevant environment keys, user-local package paths, a `ps` error
   status, an empty environment, missing `PATH` or `HOME`, or
   ambiguous `/proc` data abort before fetch, backup, merge, and restart.
   The spelling `--limit-request-field_size` with an underscore between
   `field` and `size` is intentional and matches the Gunicorn parser.
   The script accepts only site-packages paths reported by `venv/bin/python`
   itself. Exactly one regular Gunicorn package without a competing module
   file must be provable across these paths. It also checks every automatic
   `sys.path` component, including `pythonXY.zip`, the standard library,
   `lib-dynload`, and paths added by `.pth` files. The validated process CWD and
   `PYTHONPATH` are reconstructed in their actual order. Exactly one regular
   `pyvenv.cfg` must unambiguously set `include-system-site-packages = false`;
   missing, duplicate, non-regular, or different configuration aborts. Using
   `-I -S`, `io.open_code`, `site.makepath`, and `PathFinder.find_spec`, the
   script determines the loader origin per path and for the complete search order
   without executing Gunicorn or customization modules. `.pth` files are
   processed read-only. Plain path entries are allowed only inside the validated
   app tree or one of the two trusted venv trees. Executable import lines,
   non-regular or non-UTF-8 `.pth` files, external paths, and visible
   `sitecustomize` or `usercustomize` specs abort fail-closed. Paths are
   canonicalized and deduplicated. Every foreign Gunicorn candidate and every
   diverging overall origin aborts before fetch and restart.
   The generation is derived from
   the kernel boot ID and a numeric process start time and detects PID reuse.
   Identity, environment, and generation are checked before restart, before
   every readiness request, and again after HTTP 200. After systemd and
   supervisord restarts, the new PID is checked as well; after HUP, the existing
   master generation is checked again. `flock` prevents a second concurrent update.
2. Update remote references and tags with `git fetch`. Resolve a specified
   annotated tag to a commit and verify its membership in the target branch
   before making any further changes.
3. Verify fast-forward ancestry from the current head to the exact target commit.
   A wrong tag, version mismatch, or missing ancestry aborts before backup,
   merge, package installation, and process changes.
4. After the first `yes`, fingerprint the migration state and back up the public
   database schema using the consistent `pg_dump` snapshot to `~/backups/tomb/`.
   Unknown applied migrations are rejected. Before treating the code and
   database as matching, all migrations known to the code must also be applied
   and `migrate --check` must succeed. `migrate --check` alone is insufficient
   because Django ignores unknown applied entries. An ambiguous state aborts
   before a new backup and preserves an existing state file. Validate gzip
   integrity, content, and the dump completion marker. A `.meta` sidecar records
   source commit, target commit, tag, time, and the migration fingerprint.
5. Check out only the verified commit with
   `git merge --ff-only "$TARGET_COMMIT"`. There is no `git pull` and no
   automatic stash.
6. Install requirements and run `pip check` on every invocation. A rerun can
   therefore repair a previously interrupted package installation.
7. Check `DEBUG=False`, PostgreSQL, Django checks, migration consistency, and
   data integrity. Only after the second `yes`, migrate and compile translations
   and static files.
8. Restart the configured systemd user service. Legacy supervisord and PID
   installations remain supported only when explicitly configured. After the
   restart or HUP, up to ten runtime checks run one second apart. For systemd
   and supervisord, the service PID is read again on every attempt. Identity,
   Python environment, and generation must all match in the same attempt. The
   generation is read again after the identity and environment checks. A change
   causes another attempt, never success with a stale token. The acceptance
   criteria are not relaxed. Systemd and supervisord restarts must
   produce a new generation, while HUP must preserve the existing master
   generation. After ten failed attempts, the original checks run without error
   suppression and abort fail-closed with the concrete error. The subsequent
   readiness rechecks remain in place. Only after HUP are the old worker PIDs
   and their generation tokens captured before the signal. During the bounded
   drain, only these known old workers may be incomplete while their tokens
   remain unchanged. At least one fully valid new worker is required, and every
   old worker must have disappeared before success. Unknown or numerically
   reused PIDs are checked strictly and must have a readable numeric generation.
   Systemd, supervisord, and readiness have no
   worker exception. Before fetch and restart, and for the final check, the mode
   remains strict: every existing worker must pass.
9. Check `/readiness/`, including database access. Identity, environment, and
   generation are checked before every request and again after HTTP 200. A
   persistent environment change or worker finding during the request therefore
   aborts before completion. Residual risk R-01: a state change after the final check still cannot be
   excluded atomically. There is no `pkill` and no automatic rollback.

The retry attempts bridge startup phases in which MainPID has changed but argv,
the worker child process, or other process data are not fully visible yet. A
later successful attempt does not replace any of the checks. A change after the
final readiness check remains impossible to exclude atomically.

A HUP alone does not update the Python packages of an already running master.
If the runtime check aborts, first align the actual start command, package base,
and `VENV_DIR`. Do not change a divergent production environment during an
isolated acceptance run.

The identity check evaluates the position of individual argv tokens, not a
substring of the whole command line. argv0 must match `python`,
`python<major>`, or `python<major>.<minor>` and must be confirmed as
`venv/bin/python` by the environment check. argv1 must be `-m`, argv2 must be
`gunicorn`, and argv3 must be exactly `tomb.wsgi:application`. Only the allowlist
options listed above may follow. Helper scripts, Python options before the
invocation, app names used as option values, direct starter scripts as argv0,
empty extra arguments, and every other start form are rejected fail-closed.
Because master and worker can have identical argv without `setproctitle`, at
least one worker child process must be present. Every existing worker
additionally undergoes the same interpreter and environment checks as the master.

The process CWD must canonically match `ACTIVE_APP_DIR`. `gunicorn.conf.py` and
any module file or package named `gunicorn` in that directory are prohibited.
This prevents redirection of both the default configuration and module resolution
for `-m gunicorn`. `realpath -m` canonicalizes paths before comparison. Worker
children are enumerated with `ps -eo pid=,ppid=` because `/proc/.../children`
is an optional kernel interface. A `ps` error status, including one with partial
output, and empty or ambiguous table rows abort the check.

The argv, environment, and maps checks recognize actual Python user-site paths,
including option values and paths containing `..` after normalization. An access
log or another non-package file under `.local/share` is not a package finding;
`.localized` is not confused with `.local` either. Entries in `PYTHONPATH` and
`--pythonpath` must be existing absolute directories whose canonical paths are
inside the active app or venv tree. Relative, empty, missing, external, and actual
user-site paths are rejected. The trusted venv's actual `site-packages` is
allowed. Other app or venv search paths containing a Gunicorn module file or a
package of the same name are rejected. PID and log paths are canonicalized,
with relative values resolved against `ACTIVE_APP_DIR`; the files do not need to
exist yet. Actual user-site package paths remain prohibited there.
`GUNICORN_CMD_ARGS` may be absent or empty. A set value is read with `shlex` by
Gunicorn, but only an unquoted, whitespace-separated subset of the allowlist is
accepted. Quotes, backslashes, and shell metacharacters are prohibited. Every
argv and environment option is validated, even when a later option overrides it.
An empty process environment, missing `PATH` or `HOME`, missing or different
`PYTHONNOUSERSITE=1`, invalid `GUNICORN_CMD_ARGS`, set `PYTHONHOME`,
`PYTHONSAFEPATH`, or `PYTHONPLATLIBDIR`, duplicate security-relevant environment
variables, or a `ps` error status aborts. The presence of `PYTHONSAFEPATH` or
`PYTHONPLATLIBDIR` is rejected even with an empty value because either variable
can change search-path reconstruction. `VIRTUAL_ENV` may be absent with an
absolutely verified interpreter from the activated venv. The process start time in the generation token must contain
digits only; empty, negative, and nonnumeric values are rejected.

`setproctitle` can replace the start command with a process title such as
`gunicorn: master [...]`. If the interpreter can no longer be resolved
unambiguously, the script aborts intentionally. Start Gunicorn for an update so
that the interpreter and `tomb.wsgi` remain unambiguous in the process data.
Readiness alone does not prove the Python environment.

On failure, stop and record the error, Git head, database state, and backup path.
After fixing the error, rerun the same update command. Use the restoration
guide and sidecar metadata before any manual rollback. An interruption after
the merge is not automatically atomic; Git, Python, and database states can
then differ.

For a rerun, the script creates `.tomb-update-state` in the configured
`BACKUP_DIR` after the first confirmation, by default
`~/backups/tomb/.tomb-update-state`. It records the original `SOURCE_COMMIT`,
the update target, and the migration fingerprint. On a subsequent run, the
commit is used only when the current fingerprint matches the saved source state
or the current code verifiably matches an already migrated database. Otherwise,
the script aborts before creating a backup. Do not delete this file after an
interruption; it is removed automatically after a successful update. This check
is deliberately fail-closed: TOMB currently uses no squashes or replacements.
If those are introduced later or migration entries are changed manually, the
check must be adapted and tested separately before approval; until then the
script aborts safely rather than assigning a backup to the wrong source.

## Backup restoration

The update backup contains only the `public` schema, including the
`django_migrations` table. It does not contain `.env`, the virtual environment,
uploaded media, or a complete server backup. The `<backup>.sql.gz.meta` file
uses `SOURCE_COMMIT` to identify the code matching the backed-up data and
`TARGET_COMMIT` to identify the planned update target. `SOURCE_MIGRATIONS_SHA256`
records the corresponding migration state and supports verification after a rerun.

On Uberspace, the automatically installed PostGIS objects are excluded from the
dump following the official backup guide. The target database must therefore
already contain these extensions. A fresh Uberspace database satisfies this
requirement. The backup is not a complete dump for an arbitrary empty database
server.

Because `pg_dump --clean --if-exists` includes drop statements, restoration is
destructive. Always rehearse it first in a fresh, prepared target database with
the matching code, not in an already migrated database. New tables and foreign
keys can otherwise abort a restore into a later changed schema.

### Rehearse a restore in a separate database

1. Stop the application in a controlled manner and verify the backup and sidecar.
2. Create a new database whose name starts with the Uberspace username.
3. Check out `SOURCE_COMMIT` in a separate worktree and install its requirements.
4. Restore transactionally, then verify migrations and integrity with the
   environment pointed at the test database.

```bash
source "$HOME/.tomb.conf"
export BACKUP_FILE="$HOME/backups/tomb/tomb_YYYYMMDD_HHMMSS_PID.sql.gz"
export RESTORE_DB="${USER}_tomb_restore"
cat "${BACKUP_FILE}.meta"
uberspace tool postgresql database add "$RESTORE_DB"

SOURCE_COMMIT=$(sed -n 's/^SOURCE_COMMIT=//p' "${BACKUP_FILE}.meta")
git -C "$APP_DIR" worktree add "$HOME/tomb-restore" "$SOURCE_COMMIT"
cd "$HOME/tomb-restore"
python3.14 -m venv venv
source venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
cp "$APP_DIR/.env" .env
chmod 600 .env

set -o pipefail
gunzip -c "$BACKUP_FILE" | psql -v ON_ERROR_STOP=1 --single-transaction \
  --dbname="$RESTORE_DB" --host="${DB_HOST:-localhost}" \
  --port="${DB_PORT:-5432}" --username="$DB_USER"

DB_NAME="$RESTORE_DB" python manage.py migrate --check
DB_NAME="$RESTORE_DB" python manage.py check_integrity
```

`ON_ERROR_STOP=1` aborts on SQL errors, `--single-transaction` makes the restore
transactional, and `pipefail` also reports a `gunzip` failure. Setting
`DB_NAME="$RESTORE_DB"` overrides the copied `.env` value when Django starts,
without changing the production file.

### Perform the production restore

Only after a successful rehearsal, stop the application again, use exactly the
same `SOURCE_COMMIT` and its requirements in the production application
directory, and explicitly verify the backup and target database again. Then run
the same transactional `psql` command with the production `DB_NAME`. Afterwards
verify migrations, integrity, application startup, login, and readiness. Create
an additional backup of the current state before the production restore.

Before using 0.1.4 in production for the first time, rehearse both update and
restoration on a PostgreSQL test system with a copy of the data.

## Releases

```bash
bash ~/tomb/scripts/release.sh v0.1.4
```

The version is explicit. Stable releases use `vMAJOR.MINOR.PATCH`. Test releases
use an odd patch number and a beta suffix, for example `v0.2.1-beta.1`, and must
be marked as pre-releases on GitHub.

Before releasing, merge the pull request, update `main`, and complete acceptance.
The script creates and pushes an annotated tag. Create the GitHub release from
that tag in the web interface.

## Troubleshooting

### 400 Bad Request

- Check `DJANGO_ALLOWED_HOSTS` in `.env`.
- The external hostname must be listed.

### 403 CSRF failed

- `CSRF_TRUSTED_ORIGINS` must contain `https://yourdomain.uberspace.de`.
- Check HTTPS and proxy headers when secure cookies are enabled.

### Port already in use

- Check with `lsof -i :8001` and configure another port if needed.
- The update script does not kill unrelated processes.

### Gunicorn is not listening on 0.0.0.0

- Uberspace web backends require `0.0.0.0` or `::`.
- The local readiness check against `127.0.0.1` also works when bound to `0.0.0.0`.

### Update aborts before the merge

- Usual causes are a dirty working tree, missing virtual environment, missing
  service or PID configuration, a process that is not running, a wrong tag, or
  missing fast-forward ancestry.
- Do not automatically stash or overwrite local changes.

## Sources

- [Uberspace 8: PostgreSQL, credentials, and dumps](https://u8manual.uberspace.de/database_postgresql/)
- [Uberspace 8: systemd user services](https://u8manual.uberspace.de/services_systemd/)
- [Uberspace 8: Web backends](https://u8manual.uberspace.de/web_backends/)
- [Uberspace 8: Python and virtual environments](https://u8manual.uberspace.de/lang_python/)

## Genre seed list

See [genres.md](genres.md). Import with `python manage.py seed_genres`.
