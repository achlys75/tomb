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
        self.assertIn(
            'unset PYTHONHOME PYTHONPATH PYTHONUSERBASE GUNICORN_CMD_ARGS',
            self.script,
        )
        self.assertIn('export PYTHONNOUSERSITE=1', self.script)
        self.assertIn('python_path_in_active_venv', self.script)
        self.assertIn('user-lokale Python-Pakete', self.script)
        self.assertIn('MainPID', self.script)
        self.assertIn('check_runtime_process_identity "$candidate" "$mode"', self.script)
        self.assertIn('capture_hup_worker_generations "$pid"', self.script)
        self.assertIn('hup_worker_snapshot_unchanged "$pid"', self.script)
        self.assertIn('check_runtime_generation "$pid" "$INITIAL_RUNTIME_GENERATION"\n    capture_hup_worker_generations "$pid"', self.script)
        self.assertIn('python_user_site_path', self.script)
        self.assertIn('setproctitle', self.script)
        self.assertIn('gunicorn_cmdline_matches', self.script)
        self.assertIn('[ "${argv[1]:-}" = \'-m\' ] || return 1', self.script)
        self.assertIn('[ "${argv[2]:-}" = \'gunicorn\' ] || return 1', self.script)
        self.assertIn('[ "${argv[3]:-}" = \'tomb.wsgi:application\' ] || return 1', self.script)
        self.assertNotIn('"$ACTIVATED_VENV_DIR/bin/gunicorn"|"$ACTIVE_VENV_DIR/bin/gunicorn"', self.script)
        for option in (
            '--bind', '--workers', '--threads', '--worker-class',
            '--worker-connections', '--backlog', '--max-requests',
            '--max-requests-jitter', '--timeout', '--graceful-timeout',
            '--keep-alive', '--limit-request-line', '--limit-request-fields',
            '--limit-request-field_size', '--log-level', '--pid',
            '--pythonpath', '--access-logfile', '--error-logfile',
        ):
            self.assertIn(option, self.script)
        self.assertNotIn('--limit-request-field-size', self.script)
        for forbidden in (
            '--config', '--chdir', '--daemon', '--raw-env', '--reload',
            '--preload', '--log-config', '--paste',
        ):
            self.assertNotIn(f'{forbidden}|', self.script)
        self.assertIn('gunicorn_options_match', self.script)
        self.assertIn('gunicorn_module_shadow_present', self.script)
        self.assertIn('active_venv_site_packages', self.script)
        self.assertIn('site.getsitepackages([sys.argv[1]])', self.script)
        self.assertIn('gunicorn_site_packages_unambiguous "$canonical"', self.script)
        self.assertIn('gunicorn_site_packages_candidate_present', self.script)
        self.assertIn('[ "$site_package_candidates" -eq 1 ]', self.script)
        self.assertIn('canonical_absolute_path', self.script)
        self.assertIn('mapfile -d \'\' -t argv', self.script)
        self.assertIn('mapfile -d \'\' -t env_entries', self.script)
        self.assertIn('process_generation_token', self.script)
        self.assertIn('INITIAL_RUNTIME_GENERATION=', self.script)
        self.assertNotIn('ps -p "$check_pid" -o args= 2>/dev/null || true', self.script)
        self.assertIn('[ "${#env_entries[@]}" -gt 0 ] ||', self.script)
        self.assertIn('[ -n "$process_path" ] ||', self.script)
        self.assertIn('[ -n "$process_home" ] ||', self.script)
        self.assertIn('[ "$pythonhome_seen" -eq 0 ] ||', self.script)
        self.assertIn('validate_pythonpath_list "$process_pythonpath"', self.script)
        self.assertIn('parse_gunicorn_cmd_args "$process_gunicorn_cmd_args"', self.script)
        self.assertIn('validate_gunicorn_options "$process_home_real"', self.script)

    def test_f12_automatic_import_origin_uses_the_real_loader(self):
        start = self.script.index(
            'gunicorn_automatic_import_origin_unambiguous() {'
        )
        end = self.script.index('\n}\n', start) + 3
        function = self.script[start:end]
        self.assertIn('"$expected_python" -I -S -c', function)
        self.assertIn('paths.extend(sys.path)', function)
        self.assertIn('site.getsitepackages([active_root])', function)
        self.assertIn('io.open_code(fullname)', function)
        self.assertIn('os.path.join(active_root, "pyvenv.cfg")', function)
        self.assertIn('if system_site_values != ["false"]:', function)
        self.assertIn('site.makepath(sitedir, line)', function)
        self.assertIn('raise ValueError("executable .pth line")', function)
        self.assertIn('raise ValueError("external .pth path")', function)
        self.assertIn('path_within(canonical_directory, root)', function)
        self.assertIn(
            'for module_name in ("sitecustomize", "usercustomize"):',
            function,
        )
        self.assertIn(
            'PathFinder.find_spec("gunicorn", [path])', function
        )
        self.assertIn('PathFinder.find_spec("gunicorn", paths)', function)
        self.assertIn('seen_paths', function)
        self.assertIn('trusted_candidates', function)
        check = self.script.index(
            'if ! gunicorn_automatic_import_origin_unambiguous '
            '"$process_cwd_real" "$process_pythonpath"; then'
        )
        self.assertLess(check, self.script.index('git fetch origin --tags'))
        self.assertIn('[ "$pythonsafepath_seen" -eq 0 ]', self.script)
        self.assertIn('[ "$pythonplatlibdir_seen" -eq 0 ]', self.script)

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
        readiness_loop = self.script[
            self.script.index("http_code='000'"):readiness_result
        ]
        self.assertIn('check_gunicorn_pid "$pid" strict', readiness_loop)
        final_checks = self.script[readiness_result:]
        self.assertIn('\ncheck_gunicorn_pid "$pid"\ncheck_gunicorn_python_environment "$pid"', final_checks)
        self.assertNotIn('check_gunicorn_pid "$pid" strict', final_checks)

    def test_systemd_is_supported_without_removing_legacy_fallbacks(self):
        self.assertIn('systemctl --user is-active --quiet "$SYSTEMD_SERVICE"', self.script)
        self.assertIn('systemctl --user restart "$SYSTEMD_SERVICE"', self.script)
        self.assertIn('supervisorctl restart "$SUPERVISORD_PROGRAM"', self.script)
        self.assertIn('kill -HUP "$pid"', self.script)
        self.assertIn('wait_for_runtime systemd "$INITIAL_RUNTIME_GENERATION"', self.script)
        self.assertIn('wait_for_runtime supervisord "$INITIAL_RUNTIME_GENERATION"', self.script)
        self.assertIn('wait_for_runtime hup "$RUNTIME_GENERATION"', self.script)
        self.assertNotIn('sleep 3', self.script)
        self.assertIn('Hauptprozess nach dem systemd-Neustart', self.script)
        self.assertIn('PID nach dem supervisord-Neustart', self.script)
        self.assertIn('ps -eo pid=,ppid=', self.script)
        self.assertIn('gunicorn_worker_pids "$check_pid"', self.script)
        self.assertNotIn('/task/$check_pid/children', self.script)
        self.assertIn('/proc/sys/kernel/random/boot_id', self.script)
        self.assertIn('stat_fields[19]', self.script)
        self.assertIn('systemd-Neustart hat keine neue Prozessgeneration erzeugt', self.script)
        self.assertIn('supervisord-Neustart hat keine neue Prozessgeneration erzeugt', self.script)

        wait_start = self.script.index('wait_for_runtime() {')
        wait_end = self.script.index('\n}\n\n# Der Fingerprint', wait_start)
        wait = self.script[wait_start:wait_end]
        loop_start = wait.index('    for attempt in 1 2 3 4 5 6 7 8 9 10; do')
        loop_end = wait.index('\n    done', loop_start)
        retry_loop = wait[loop_start:loop_end]
        self.assertIn('candidate=$(systemctl --user show "$SYSTEMD_SERVICE" --property=MainPID --value', retry_loop)
        self.assertIn('supervisor_status=$(supervisorctl status "$SUPERVISORD_PROGRAM"', retry_loop)
        self.assertIn('candidate="$pid"', retry_loop)
        self.assertIn('process_generation_token "$candidate"', retry_loop)
        self.assertIn('[ "$candidate_generation" != "$expected_generation" ]', retry_loop)
        self.assertIn('[ "$candidate_generation" = "$expected_generation" ]', retry_loop)
        self.assertIn('check_runtime_process_identity "$candidate" "$mode"', retry_loop)
        self.assertIn('check_gunicorn_pid "$check_pid" hup-transition', self.script)
        self.assertIn('check_gunicorn_pid "$check_pid" strict', self.script)
        self.assertIn('[ "$attempt" -eq 10 ] || sleep 1', retry_loop)

        final_checks = wait[loop_end:]
        self.assertIn('pid="$candidate"\n    check_gunicorn_pid "$pid"\n    check_gunicorn_python_environment "$pid"', final_checks)
        self.assertIn('RUNTIME_GENERATION=$(process_generation_token "$pid")', final_checks)
        self.assertIn('fail "Laufzeitprüfung $mode nach zehn Versuchen nicht erfolgreich."', final_checks)
        self.assertNotIn('( check_gunicorn_pid "$candidate" && check_gunicorn_python_environment "$candidate" ) 2>/dev/null', final_checks)

    def test_install_creates_an_uberspace_user_service(self):
        self.assertIn('SYSTEMD_SERVICE="$SYSTEMD_UNIT"', self.install)
        self.assertIn('WantedBy=default.target', self.install)
        self.assertIn('systemctl --user enable --now $SYSTEMD_UNIT', self.install)
        self.assertIn('python -m pip check', self.install)
        self.assertIn('Systemd-Dienstdatei existiert bereits', self.install)
        self.assertIn(
            'unset PYTHONHOME PYTHONPATH PYTHONUSERBASE GUNICORN_CMD_ARGS',
            self.install,
        )
        self.assertIn('export PYTHONNOUSERSITE=1', self.install)
        self.assertIn('Environment=PYTHONNOUSERSITE=1', self.install)
        self.assertIn('Environment=PYTHONPATH=', self.install)
        self.assertIn('Environment=GUNICORN_CMD_ARGS=', self.install)
        self.assertIn('Environment=VIRTUAL_ENV=$APP_DIR/venv', self.install)
        self.assertIn('UnsetEnvironment=PYTHONHOME', self.install)
        self.assertIn('UnsetEnvironment=PYTHONUSERBASE', self.install)
        self.assertIn('WorkingDirectory=$APP_DIR', self.install)
        self.assertIn(
            'ExecStart=$APP_DIR/venv/bin/python -m gunicorn tomb.wsgi:application',
            self.install,
        )
        self.assertNotIn(
            'ExecStart=$APP_DIR/venv/bin/gunicorn tomb.wsgi:application',
            self.install,
        )
