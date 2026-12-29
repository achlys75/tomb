from pathlib import Path

from django.test import SimpleTestCase


BASE_DIR = Path(__file__).resolve().parents[2]


class UpdateScriptContractTests(SimpleTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.script = (BASE_DIR / 'scripts' / 'update.sh').read_text()
        cls.install = (BASE_DIR / 'scripts' / 'install.sh').read_text()

    def test_annotated_target_is_verified_before_backup_and_merge(self):
        tag_resolution = self.script.index('TARGET_COMMIT=$(git rev-parse --verify "${TAG_REF}^{}"')
        ancestry_check = self.script.index(
            'git merge-base --is-ancestor "$OLD_HEAD" "$TARGET_COMMIT"'
        )
        first_confirmation = self.script.index('Backup und Update auf genau')
        backup = self.script.index("printf '== Datenbank-Backup ==")
        merge = self.script.index('git merge --ff-only "$TARGET_COMMIT"')
        self.assertLess(tag_resolution, ancestry_check)
        self.assertLess(ancestry_check, first_confirmation)
        self.assertLess(first_confirmation, backup)
        self.assertLess(backup, merge)
        self.assertIn("[ \"$(git cat-file -t \"$TAG_REF\" 2>/dev/null || true)\" = 'tag' ]", self.script)
        self.assertNotIn('git pull', self.script)

    def test_backup_uses_supported_options_and_records_source_and_target(self):
        self.assertNotIn("'--single-transaction'", self.script)
        self.assertIn("'--exclude-extension'", self.script)
        self.assertIn('SOURCE_COMMIT=%s\\nTARGET_COMMIT=%s\\nTARGET_TAG=%s', self.script)
        self.assertIn('BACKUP_META="${BACKUP_FILE}.meta"', self.script)
        self.assertIn('PostgreSQL database dump complete', self.script)
        self.assertIn('UPDATE_STATE_FILE="${UPDATE_STATE_FILE:-$BACKUP_DIR/.tomb-update-state}"', self.script)
        self.assertIn('SOURCE_MIGRATIONS_SHA256', self.script)
        self.assertIn('MigrationLoader(connection, load=False)', self.script)
        self.assertIn('unknown_migrations', self.script)
        self.assertIn('missing_migrations', self.script)
        self.assertIn('current_code_matches_database', self.script)
        self.assertIn('SOURCE_COMMIT="$SAVED_SOURCE_COMMIT"', self.script)
        self.assertIn('"$SOURCE_COMMIT" "$TARGET_COMMIT" "$TARGET_TAG"', self.script)
        self.assertNotIn('"$OLD_HEAD" "$TARGET_COMMIT" "$TARGET_TAG"', self.script)
        self.assertIn('rm -f "$UPDATE_STATE_FILE"', self.script)

    def test_every_run_reinstalls_and_checks_requirements(self):
        self.assertIn('python -m pip install -r "$APP_DIR/requirements.txt"', self.script)
        self.assertIn('python -m pip check', self.script)
        self.assertNotIn('Requirements unverändert', self.script)
        self.assertNotIn('git diff --quiet "$OLD_HEAD" HEAD -- requirements.txt', self.script)
        runtime_check = self.script.index('check_gunicorn_python_environment "$pid"')
        self.assertLess(runtime_check, self.script.index('git fetch origin --tags'))
        self.assertIn('ACTIVATED_VENV_DIR=', self.script)
        self.assertIn('python_path_in_active_venv', self.script)
        self.assertIn('user-lokale Python-Pakete', self.script)
        self.assertIn('MainPID', self.script)
        self.assertGreaterEqual(self.script.count('check_gunicorn_python_environment "$pid"'), 11)
        self.assertIn('check_runtime_generation "$pid" "$INITIAL_RUNTIME_GENERATION"\n    RUNTIME_GENERATION="$INITIAL_RUNTIME_GENERATION"\n    kill -HUP "$pid"', self.script)
        self.assertIn('python_user_site_path', self.script)
        self.assertIn('setproctitle', self.script)
        self.assertIn('gunicorn_cmdline_matches', self.script)
        self.assertIn('process_generation_token', self.script)
        self.assertIn('INITIAL_RUNTIME_GENERATION=', self.script)
        self.assertNotIn('ps -p "$check_pid" -o args= 2>/dev/null || true', self.script)
        self.assertIn('[ -n "$process_env" ] ||', self.script)
        self.assertIn('[ -n "$process_path" ] ||', self.script)
        self.assertIn('[ -n "$process_home" ] ||', self.script)

    def test_update_is_serialized_and_uses_readiness(self):
        self.assertIn('flock -n 9', self.script)
        self.assertIn('http://127.0.0.1:${PORT}/readiness/', self.script)
        self.assertNotIn('/accounts/login/', self.script)
        self.assertIn('[ -r "/proc/$check_pid/maps" ] ||', self.script)
        self.assertIn('|| maps_status=$?', self.script)
        self.assertIn('Prozess-Maps von Gunicorn-Master', self.script)
        self.assertIn('maps_matches=$(grep -F', self.script)
        self.assertIn('python_user_site_path "$mapped_path"', self.script)
        readiness_result = self.script.index('[ "$http_code" = \'200\' ] || fail')
        final_environment_check = self.script.index('check_gunicorn_python_environment "$pid"', readiness_result)
        final_generation_check = self.script.index('check_runtime_generation "$pid" "$RUNTIME_GENERATION"', readiness_result)
        self.assertGreater(final_environment_check, readiness_result)
        self.assertGreater(final_generation_check, readiness_result)

    def test_systemd_is_supported_without_removing_legacy_fallbacks(self):
        self.assertIn('systemctl --user is-active --quiet "$SYSTEMD_SERVICE"', self.script)
        self.assertIn('systemctl --user restart "$SYSTEMD_SERVICE"', self.script)
        self.assertIn('supervisorctl restart "$SUPERVISORD_PROGRAM"', self.script)
        self.assertIn('kill -HUP "$pid"', self.script)
        self.assertGreaterEqual(self.script.count('check_gunicorn_pid "$pid"'), 11)
        self.assertGreaterEqual(self.script.count('--property=MainPID --value'), 2)
        self.assertGreaterEqual(self.script.count('supervisorctl status "$SUPERVISORD_PROGRAM"'), 2)
        self.assertIn('Hauptprozess nach dem systemd-Neustart', self.script)
        self.assertIn('PID nach dem supervisord-Neustart', self.script)
        self.assertIn('/task/$check_pid/children', self.script)
        self.assertIn('/proc/sys/kernel/random/boot_id', self.script)
        self.assertIn('stat_fields[19]', self.script)
        self.assertIn('systemd-Neustart hat keine neue Prozessgeneration erzeugt', self.script)
        self.assertIn('supervisord-Neustart hat keine neue Prozessgeneration erzeugt', self.script)

    def test_install_creates_an_uberspace_user_service(self):
        self.assertIn('SYSTEMD_SERVICE="$SYSTEMD_UNIT"', self.install)
        self.assertIn('WantedBy=default.target', self.install)
        self.assertIn('systemctl --user enable --now $SYSTEMD_UNIT', self.install)
        self.assertIn('python -m pip check', self.install)
        self.assertIn('Systemd-Dienstdatei existiert bereits', self.install)
