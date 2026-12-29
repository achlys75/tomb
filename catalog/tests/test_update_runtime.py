import os
from pathlib import Path
import subprocess
import tempfile

from django.test import SimpleTestCase


BASE_DIR = Path(__file__).resolve().parents[2]


class UpdateRuntimeRegressionTests(SimpleTestCase):
    """Exercise update runtime checks without real processes or system services."""

    FUNCTION_NAMES = (
        'fail',
        'python_path_in_active_venv',
        'gunicorn_cmdline_matches',
        'check_gunicorn_pid',
        'process_generation_token',
        'check_runtime_generation',
        'python_user_site_path',
        'check_gunicorn_python_environment',
        'wait_for_runtime',
    )

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.script = (BASE_DIR / 'scripts' / 'update.sh').read_text()

    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)
        self.case_number = 0
        self.harness = self.root / 'runtime-harness.sh'
        self.harness.write_text(self._build_harness())

    def tearDown(self):
        self.temporary_directory.cleanup()

    def _extract_function(self, name):
        start = self.script.index(f'{name}() {{')
        end = self.script.index('\n}\n', start) + 3
        return self.script[start:end]

    def _fake_proc_paths(self, text):
        text = text.replace(
            "'/proc/sys/kernel/random/boot_id'",
            '"$FAKE_PROC/sys/kernel/random/boot_id"',
        )
        return text.replace('/proc/', '$FAKE_PROC/')

    def _build_harness(self):
        functions = '\n'.join(
            self._extract_function(name) for name in self.FUNCTION_NAMES
        )
        anchor = self.script.index("printf '== Git und Prozess vor dem Update ==\\n'")
        preflight_start = self.script.index(
            'if [ -n "$SYSTEMD_SERVICE" ]; then', anchor
        )
        preflight_end = self.script.index(
            'OLD_HEAD=$(git rev-parse --verify HEAD)', preflight_start
        )
        preflight = self.script[preflight_start:preflight_end]
        restart_start = self.script.index("printf '== Kontrollierter Neustart ==\\n'")
        restart = self.script[restart_start:]

        prelude = r'''#!/bin/bash
set -euo pipefail

read_value() {
    command cat "$1" 2>/dev/null || printf '0'
}

increment() {
    local file="$1" value
    value=$(read_value "$file")
    printf '%s' "$((value + 1))" > "$file"
}

ps() {
    local pid="${2:-}" status hook_pid
    status=$(read_value "$FAKE_PROC/$pid/ps_status")
    if [ -f "$FAKE_PROC/root/change_generation_on_ps" ] && \
        [ ! -f "$FAKE_PROC/root/hook_done" ]; then
        hook_pid=$(read_value "$FAKE_PROC/root/hook_pid")
        if [ "$pid" = "$hook_pid" ]; then
            command cat "$FAKE_PROC/root/hook_stat" > "$FAKE_PROC/$pid/stat"
            : > "$FAKE_PROC/root/hook_done"
        fi
    fi
    [ "$status" -eq 0 ] || return "$status"
    command cat "$FAKE_PROC/$pid/args"
}

kill() {
    local signal="${1:-}" pid="${!#}" status
    if [ "$signal" = '-HUP' ]; then
        printf 'restart\n' >> "$CALLS_FILE"
    fi
    status=$(read_value "$FAKE_PROC/$pid/kill_status")
    return "$status"
}

git() {
    case "${1:-}" in
        fetch)
            printf 'fetch\n' >> "$CALLS_FILE"
            return "$(read_value "$FAKE_PROC/root/git_fetch_status")"
            ;;
        rev-parse|describe)
            printf 'fake-commit\n'
            return 0
            ;;
        status)
            return 0
            ;;
        *)
            return 0
            ;;
    esac
}

pg_dump() {
    case "${1:-}" in
        --help) printf '%s\n' '--exclude-extension' ;;
        --version) printf '%s\n' 'pg_dump 18.0' ;;
    esac
    return 0
}

systemctl() {
    local operation="${2:-}" status
    case "$operation" in
        is-active)
            return "$(read_value "$FAKE_PROC/root/systemd_active_status")"
            ;;
        show)
            command cat "$FAKE_PROC/root/systemd_mainpid"
            return "$(read_value "$FAKE_PROC/root/systemd_show_status")"
            ;;
        restart)
            printf 'restart\n' >> "$CALLS_FILE"
            if [ -f "$FAKE_PROC/root/restart_to_new_pid" ]; then
                command cat "$FAKE_PROC/root/restart_to_new_pid" > "$FAKE_PROC/root/systemd_mainpid"
            fi
            status=$(read_value "$FAKE_PROC/root/systemd_restart_status")
            return "$status"
            ;;
        *)
            return 2
            ;;
    esac
}

supervisorctl() {
    local operation="${1:-}" status current
    case "$operation" in
        status)
            current=$(read_value "$FAKE_PROC/root/supervisor_pid")
            printf 'tomb RUNNING pid %s, uptime 0:00:01\n' "$current"
            return "$(read_value "$FAKE_PROC/root/supervisor_status_status")"
            ;;
        restart)
            printf 'restart\n' >> "$CALLS_FILE"
            if [ -f "$FAKE_PROC/root/restart_to_new_pid" ]; then
                command cat "$FAKE_PROC/root/restart_to_new_pid" > "$FAKE_PROC/root/supervisor_pid"
            fi
            status=$(read_value "$FAKE_PROC/root/supervisor_restart_status")
            return "$status"
            ;;
        *)
            return 2
            ;;
    esac
}

sleep() {
    increment "$FAKE_PROC/root/sleep_count"
}

curl() {
    increment "$FAKE_PROC/root/curl_count"
    command cat "$FAKE_PROC/root/curl_code"
    return "$(read_value "$FAKE_PROC/root/curl_status")"
}
'''
        dispatch = r'''
if [ "${CASE_NAME}" = 'wait' ]; then
    process_generation_token() {
        local count line
        count=$(read_value "$FAKE_PROC/root/generation_count")
        count=$((count + 1))
        printf '%s' "$count" > "$FAKE_PROC/root/generation_count"
        line=$(sed -n "${count}p" "$FAKE_PROC/root/generation_sequence")
        if [ -z "$line" ]; then
            line=$(tail -n 1 "$FAKE_PROC/root/generation_sequence")
        fi
        printf '%s\n' "$line"
    }
    check_gunicorn_pid() { return 0; }
    check_gunicorn_python_environment() { return 0; }
    wait_for_runtime "$WAIT_MODE" "$EXPECTED_GENERATION"
    printf 'RUNTIME_GENERATION=%s\n' "$RUNTIME_GENERATION"
elif [ "${CASE_NAME}" = 'preflight' ]; then
    run_preflight
elif [ "${CASE_NAME}" = 'preflight_and_restart' ]; then
    run_preflight
    run_restart
elif [ "${CASE_NAME}" = 'restart' ]; then
    run_restart
else
    printf 'Unknown case: %s\n' "$CASE_NAME" >&2
    exit 2
fi
'''
        return (
            prelude
            + '\n'
            + self._fake_proc_paths(functions)
            + '\nrun_preflight() {\n'
            + self._fake_proc_paths(preflight)
            + '\n}\n\nrun_restart() {\n'
            + self._fake_proc_paths(restart)
            + '\n}\n'
            + dispatch
        )

    def _new_case(self, name):
        self.case_number += 1
        self.case_dir = self.root / f'{self.case_number}-{name}'
        self.proc = self.case_dir / 'proc'
        self.home = self.case_dir / 'home'
        self.venv = self.case_dir / 'venv'
        self.calls = self.case_dir / 'calls'
        (self.proc / 'root').mkdir(parents=True)
        (self.proc / 'sys' / 'kernel' / 'random').mkdir(parents=True)
        self.home.mkdir()
        (self.venv / 'bin').mkdir(parents=True)
        self.calls.write_text('')
        (self.proc / 'sys' / 'kernel' / 'random' / 'boot_id').write_text(
            'boot-test-1\n'
        )
        for executable in ('python', 'gunicorn'):
            path = self.venv / 'bin' / executable
            path.write_text('')
            path.chmod(0o755)
        defaults = {
            'systemd_mainpid': '100\n',
            'systemd_active_status': '0',
            'systemd_show_status': '0',
            'systemd_restart_status': '0',
            'supervisor_pid': '100\n',
            'supervisor_status_status': '0',
            'supervisor_restart_status': '0',
            'git_fetch_status': '0',
            'curl_code': '200',
            'curl_status': '0',
            'curl_count': '0',
            'sleep_count': '0',
            'generation_count': '0',
        }
        for key, value in defaults.items():
            self._write_root(key, value)
        self.pid_file = self.case_dir / 'gunicorn.pid'
        self.pid_file.write_text('100\n')
        self.write_process(100)
        self.write_process(101)
        self._write_children(100, [101])
        self._write_children(101, [])

    def _write_root(self, name, value):
        path = self.proc / 'root' / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value)

    def _write_children(self, pid, children):
        path = self.proc / str(pid) / 'task' / str(pid) / 'children'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(' '.join(str(child) for child in children))

    def _valid_argv(self, interpreter=None, module=False):
        interpreter = interpreter or str(self.venv / 'bin' / 'python')
        if module:
            return [interpreter, '-m', 'gunicorn', 'tomb.wsgi:application']
        return [
            interpreter,
            str(self.venv / 'bin' / 'gunicorn'),
            'tomb.wsgi:application',
        ]

    def _valid_environment(self):
        return [
            f'VIRTUAL_ENV={self.venv}',
            f'PATH={self.venv}/bin:/usr/local/bin:/usr/bin:/bin',
            f'HOME={self.home}',
            'PYTHONNOUSERSITE=1',
            'PYTHONPATH=/opt/tomb-safe',
        ]

    def write_process(
        self,
        pid,
        argv=None,
        environ=None,
        start='100000',
        children=None,
    ):
        argv = argv or self._valid_argv()
        environ = environ or self._valid_environment()
        directory = self.proc / str(pid)
        directory.mkdir(parents=True, exist_ok=True)
        (directory / 'cmdline').write_bytes(
            b'\0'.join(os.fsencode(argument) for argument in argv) + b'\0'
        )
        (directory / 'environ').write_bytes(
            b'\0'.join(os.fsencode(entry) for entry in environ) + b'\0'
        )
        (directory / 'args').write_text(' '.join(argv) + '\n')
        (directory / 'stat').write_text(
            f'{pid} (python) S 1 1 1 0 0 0 0 0 0 0 0 0 0 0 20 0 1 0 {start}\n'
        )
        (directory / 'maps').write_text('')
        (directory / 'ps_status').write_text('0')
        (directory / 'kill_status').write_text('0')
        if children is not None:
            self._write_children(pid, children)

    def _environment(self, case_name):
        environment = os.environ.copy()
        environment.update({
            'FAKE_PROC': str(self.proc),
            'FAKE_HOME': str(self.home),
            'FAKE_VENV': str(self.venv),
            'ACTIVATED_VENV_DIR': str(self.venv),
            'ACTIVE_VENV_DIR': str(self.venv),
            'HOME': str(self.home),
            'CALLS_FILE': str(self.calls),
            'CASE_NAME': case_name,
            'MASTER_PID': '100',
            'WORKER_PID': '101',
            'NEW_PID': '102',
            'pid': '100',
            'PORT': '8001',
            'PID_FILE': str(self.pid_file),
            'UPDATE_STATE_FILE': str(self.case_dir / 'update-state'),
            'SYSTEMD_SERVICE': '',
            'SUPERVISORD_PROGRAM': '',
            'BACKUP_FILE': '',
            'BACKUP_META': '',
            'INITIAL_RUNTIME_GENERATION': '',
            'RUNTIME_GENERATION': '',
        })
        return environment

    def run_case(self, case_name, environment_updates=None):
        environment = self._environment(case_name)
        if environment_updates:
            environment.update(environment_updates)
        return subprocess.run(
            ['bash', str(self.harness)],
            env=environment,
            text=True,
            capture_output=True,
            timeout=15,
            check=False,
        )

    def _calls(self):
        return self.calls.read_text().splitlines()

    def assert_aborts_without_fetch_or_restart(self, result):
        self.assertNotEqual(
            result.returncode,
            0,
            msg=f'stdout:\n{result.stdout}\nstderr:\n{result.stderr}',
        )
        self.assertNotIn('fetch', self._calls())
        self.assertNotIn('restart', self._calls())

    def assert_valid_combined_run(self, result):
        self.assertEqual(
            result.returncode,
            0,
            msg=f'stdout:\n{result.stdout}\nstderr:\n{result.stderr}',
        )
        self.assertEqual(self._calls().count('fetch'), 1)
        self.assertEqual(self._calls().count('restart'), 1)
        self.assertIn('Update abgeschlossen', result.stdout)

    def test_f01_helper_invocations_abort_before_fetch_and_restart(self):
        cases = {
            'helper_direct_arg': lambda: [
                str(self.venv / 'bin' / 'python'),
                '/tmp/helper.py',
                str(self.venv / 'bin' / 'gunicorn'),
                'tomb.wsgi:application',
            ],
            'helper_module_arg': lambda: [
                str(self.venv / 'bin' / 'python'),
                '/tmp/helper.py',
                '-m',
                'gunicorn',
                'tomb.wsgi:application',
            ],
            'preflight_helper_module': lambda: [
                str(self.venv / 'bin' / 'python'),
                '/tmp/helper.py',
                '-m',
                'gunicorn',
                'tomb.wsgi:application',
            ],
        }
        for name, argv_factory in cases.items():
            with self.subTest(name=name):
                self._new_case(name)
                argv = argv_factory()
                self.write_process(100, argv=argv, children=[101])
                self.write_process(101, argv=argv, children=[])
                result = self.run_case('preflight_and_restart')
                self.assert_aborts_without_fetch_or_restart(result)

    def test_f02_false_interpreters_abort_before_fetch_and_restart(self):
        for name in (
            'direct_gunicorn_argv0',
            'python_helper_argv0',
            'python3_distinct_inode',
        ):
            with self.subTest(name=name):
                self._new_case(name)
                if name == 'direct_gunicorn_argv0':
                    argv = [
                        str(self.venv / 'bin' / 'gunicorn'),
                        'tomb.wsgi:application',
                    ]
                elif name == 'python_helper_argv0':
                    interpreter = self.venv / 'bin' / 'python-helper'
                    interpreter.write_text('')
                    interpreter.chmod(0o755)
                    argv = self._valid_argv(interpreter=str(interpreter))
                else:
                    interpreter = self.venv / 'bin' / 'python3'
                    interpreter.write_text('')
                    interpreter.chmod(0o755)
                    argv = self._valid_argv(interpreter=str(interpreter))
                self.write_process(100, argv=argv, children=[101])
                self.write_process(101, argv=argv, children=[])
                result = self.run_case('preflight_and_restart')
                self.assert_aborts_without_fetch_or_restart(result)

    def test_f03_worker_environment_aborts_before_fetch_and_restart(self):
        for name in (
            'worker_system_python',
            'worker_wrong_venv',
            'worker_missing_pythonnousersite',
            'master_missing_pythonnousersite',
            'second_worker_system_python',
        ):
            with self.subTest(name=name):
                self._new_case(name)
                children = [101]
                if name == 'worker_system_python':
                    self.write_process(
                        101,
                        argv=self._valid_argv(interpreter='/usr/bin/python'),
                        children=[],
                    )
                elif name == 'worker_wrong_venv':
                    environment = self._valid_environment()
                    environment[0] = f'VIRTUAL_ENV={self.case_dir}/other-venv'
                    self.write_process(101, environ=environment, children=[])
                elif name == 'worker_missing_pythonnousersite':
                    environment = [
                        entry for entry in self._valid_environment()
                        if not entry.startswith('PYTHONNOUSERSITE=')
                    ]
                    self.write_process(101, environ=environment, children=[])
                elif name == 'master_missing_pythonnousersite':
                    environment = [
                        entry for entry in self._valid_environment()
                        if not entry.startswith('PYTHONNOUSERSITE=')
                    ]
                    self.write_process(100, environ=environment, children=[101])
                else:
                    children = [101, 102]
                    self._write_children(100, children)
                    self.write_process(
                        102,
                        argv=self._valid_argv(interpreter='/usr/bin/python'),
                        children=[],
                    )
                result = self.run_case('preflight_and_restart')
                self.assert_aborts_without_fetch_or_restart(result)

    def test_f04_nonnumeric_generation_aborts_before_fetch_and_restart(self):
        for start in ('abc', '-1', '12.5', ''):
            with self.subTest(start=start):
                self._new_case(f'generation-{start or "empty"}')
                self.write_process(100, start=start, children=[101])
                self.write_process(101, start=start, children=[])
                result = self.run_case('preflight_and_restart')
                self.assert_aborts_without_fetch_or_restart(result)

    def test_f05_stable_generation_passes_first_attempt(self):
        self._new_case('wait-stable')
        self._write_root('generation_sequence', 'boot-test-1:200000\n')
        self._write_root('systemd_mainpid', '102\n')
        result = self.run_case('wait', {
            'WAIT_MODE': 'systemd',
            'EXPECTED_GENERATION': 'boot-test-1:100000',
            'SYSTEMD_SERVICE': 'tomb',
        })
        self.assertEqual(result.returncode, 0, msg=result.stderr)
        self.assertIn('Versuch 1 von 10 bestanden', result.stdout)
        self.assertIn('RUNTIME_GENERATION=boot-test-1:200000', result.stdout)
        self.assertNotIn('fetch', self._calls())
        self.assertNotIn('restart', self._calls())

    def test_f05_incoherent_generation_is_retried(self):
        self._new_case('wait-incoherent')
        self._write_root(
            'generation_sequence',
            'boot-test-1:200000\nboot-test-1:300000\nboot-test-1:300000\n',
        )
        self._write_root('systemd_mainpid', '102\n')
        result = self.run_case('wait', {
            'WAIT_MODE': 'systemd',
            'EXPECTED_GENERATION': 'boot-test-1:100000',
            'SYSTEMD_SERVICE': 'tomb',
        })
        self.assertEqual(result.returncode, 0, msg=result.stderr)
        self.assertIn('Versuch 2 von 10 bestanden', result.stdout)
        self.assertIn('RUNTIME_GENERATION=boot-test-1:300000', result.stdout)
        self.assertEqual((self.proc / 'root' / 'sleep_count').read_text(), '1')
        self.assertNotIn('fetch', self._calls())
        self.assertNotIn('restart', self._calls())

    def test_f05_persistent_generation_changes_abort_after_retry_limit(self):
        self._new_case('wait-persistent-incoherent')
        sequence = ['boot-test-1:200000', 'boot-test-1:300000'] * 20
        self._write_root('generation_sequence', '\n'.join(sequence) + '\n')
        self._write_root('systemd_mainpid', '102\n')
        result = self.run_case('wait', {
            'WAIT_MODE': 'systemd',
            'EXPECTED_GENERATION': 'boot-test-1:100000',
            'SYSTEMD_SERVICE': 'tomb',
        })
        self.assertNotEqual(result.returncode, 0, msg=result.stdout)
        self.assertNotIn('bestanden', result.stdout)
        self.assertEqual((self.proc / 'root' / 'sleep_count').read_text(), '9')
        self.assertNotIn('fetch', self._calls())
        self.assertNotIn('restart', self._calls())

    def test_f05_generation_change_before_restart_prevents_restart(self):
        self._new_case('restart-generation-change')
        self.write_process(100, start='200000', children=[101])
        result = self.run_case('restart', {
            'INITIAL_RUNTIME_GENERATION': 'boot-test-1:100000',
        })
        self.assert_aborts_without_fetch_or_restart(result)

    def test_valid_python_invocations_complete_preflight_and_hup(self):
        for name in ('script', 'module', 'relative', 'python3_symlink'):
            with self.subTest(name=name):
                self._new_case(f'valid-{name}')
                if name == 'script':
                    argv = self._valid_argv()
                elif name == 'module':
                    argv = self._valid_argv(module=True)
                elif name == 'relative':
                    argv = self._valid_argv(interpreter='python')
                else:
                    interpreter = self.venv / 'bin' / 'python3'
                    interpreter.symlink_to(self.venv / 'bin' / 'python')
                    argv = self._valid_argv(interpreter=str(interpreter))
                self.write_process(100, argv=argv, children=[101])
                self.write_process(101, argv=argv, children=[])
                result = self.run_case('preflight_and_restart')
                self.assert_valid_combined_run(result)
