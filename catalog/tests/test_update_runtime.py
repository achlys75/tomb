import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import sysconfig
import tempfile
import zipfile

from django.test import SimpleTestCase


BASE_DIR = Path(__file__).resolve().parents[2]


class UpdateRuntimeRegressionTests(SimpleTestCase):
    """Exercise update runtime checks without real processes or system services."""

    FUNCTION_NAMES = (
        'fail',
        'canonical_absolute_path',
        'path_is_within',
        'process_working_directory',
        'python_path_in_active_venv',
        'gunicorn_integer_value_match',
        'gunicorn_options_match',
        'parse_gunicorn_cmd_args',
        'active_venv_site_packages',
        'gunicorn_site_packages_unambiguous',
        'gunicorn_site_packages_candidate_present',
        'gunicorn_automatic_import_origin_unambiguous',
        'pythonpath_entry_allowed',
        'validate_pythonpath_list',
        'validate_gunicorn_options',
        'gunicorn_module_shadow_present',
        'gunicorn_cmdline_matches',
        'gunicorn_worker_pids',
        'capture_hup_worker_generations',
        'hup_old_worker_token',
        'hup_worker_snapshot_unchanged',
        'check_gunicorn_pid',
        'check_runtime_process_identity',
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

PARSED_GUNICORN_CMD_ARGS=()
HUP_OLD_WORKER_PIDS=()
HUP_OLD_WORKER_GENERATIONS=()

read_value() {
    command cat "$1" 2>/dev/null || printf '0'
}

increment() {
    local file="$1" value
    value=$(read_value "$file")
    printf '%s' "$((value + 1))" > "$file"
}

ps() {
    local pid="${2:-}" status hook_pid count parent_path relative parent children child
    count=$(read_value "$FAKE_PROC/root/ps_count")
    printf '%s' "$((count + 1))" > "$FAKE_PROC/root/ps_count"
    if [ "${1:-}" = '-eo' ] && [ "${2:-}" = 'pid=,ppid=' ]; then
        if [ -f "$FAKE_PROC/root/ps_table_override" ]; then
            command cat "$FAKE_PROC/root/ps_table_override"
            return "$(read_value "$FAKE_PROC/root/ps_table_status")"
        fi
        for parent_path in "$FAKE_PROC"/*/args; do
            [ -f "$parent_path" ] || continue
            relative=${parent_path#"$FAKE_PROC"/}
            printf '%s 1\n' "${relative%%/*}"
        done
        for parent_path in "$FAKE_PROC"/*/task/*/children; do
            [ -r "$parent_path" ] || continue
            relative=${parent_path#"$FAKE_PROC"/}
            parent=${relative%%/*}
            children=$(command cat "$parent_path") || return 1
            for child in $children; do
                printf '%s %s\n' "$child" "$parent"
            done
        done
        return 0
    fi
    status=$(read_value "$FAKE_PROC/$pid/ps_status")
    if [ -f "$FAKE_PROC/root/change_generation_on_ps" ] && \
        [ ! -f "$FAKE_PROC/root/hook_done" ]; then
        hook_pid=$(read_value "$FAKE_PROC/root/hook_pid")
        if [ "$pid" = "$hook_pid" ]; then
            command cat "$FAKE_PROC/root/hook_stat" > "$FAKE_PROC/$pid/stat"
            : > "$FAKE_PROC/root/hook_done"
        fi
    fi
    if declare -F on_ps >/dev/null; then
        on_ps "$pid" "$((count + 1))"
    fi
    [ "$status" -eq 0 ] || return "$status"
    command cat "$FAKE_PROC/$pid/args"
}

kill() {
    local signal="${1:-}" pid="${!#}" status
    if [ "$signal" = '-HUP' ]; then
        printf 'restart\n' >> "$CALLS_FILE"
        if [ -f "$FAKE_PROC/root/default_hup_worker" ]; then
            command cat "$FAKE_PROC/root/default_hup_worker" > \
                "$FAKE_PROC/$pid/task/$pid/children"
        fi
        if declare -F on_kill >/dev/null; then
            on_kill "$pid"
        fi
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
    if declare -F on_sleep >/dev/null; then
        on_sleep "$1"
    fi
}

curl() {
    increment "$FAKE_PROC/root/curl_count"
    command cat "$FAKE_PROC/root/curl_code"
    return "$(read_value "$FAKE_PROC/root/curl_status")"
}
'''
        dispatch = r'''
if [ "${CASE_NAME}" = 'worker_transient_readiness' ] || \
    [ "${CASE_NAME}" = 'worker_old_valid_drain' ]; then
    on_kill() {
        printf '%s %s\n' "$WORKER_PID" "$NEW_PID" > \
            "$FAKE_PROC/$MASTER_PID/task/$MASTER_PID/children"
        if [ "${CASE_NAME}" = 'worker_transient_readiness' ]; then
            : > "$FAKE_PROC/$WORKER_PID/cmdline"
        fi
    }
    on_sleep() {
        printf '%s\n' "$NEW_PID" > \
            "$FAKE_PROC/$MASTER_PID/task/$MASTER_PID/children"
    }
fi
if [ "${CASE_NAME}" = 'worker_persistent' ]; then
    on_kill() {
        printf '%s %s\n' "$WORKER_PID" "$NEW_PID" > \
            "$FAKE_PROC/$MASTER_PID/task/$MASTER_PID/children"
        : > "$FAKE_PROC/$WORKER_PID/cmdline"
    }
fi
if [ "${CASE_NAME}" = 'worker_unknown_invalid' ]; then
    on_kill() {
        printf '%s %s\n' "$NEW_PID" 103 > \
            "$FAKE_PROC/$MASTER_PID/task/$MASTER_PID/children"
        : > "$FAKE_PROC/103/cmdline"
    }
fi
if [ "${CASE_NAME}" = 'worker_no_new' ]; then
    on_kill() {
        printf '%s\n' "$WORKER_PID" > \
            "$FAKE_PROC/$MASTER_PID/task/$MASTER_PID/children"
    }
fi
if [ "${CASE_NAME}" = 'worker_generation_unreadable' ]; then
    on_kill() {
        printf '%s %s\n' "$WORKER_PID" "$NEW_PID" > \
            "$FAKE_PROC/$MASTER_PID/task/$MASTER_PID/children"
        : > "$FAKE_PROC/$WORKER_PID/stat"
    }
fi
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
elif [ "${CASE_NAME}" = 'preflight_and_restart' ] || \
    [ "${CASE_NAME}" = 'worker_transient_readiness' ] || \
    [ "${CASE_NAME}" = 'worker_old_valid_drain' ] || \
    [ "${CASE_NAME}" = 'worker_unknown_invalid' ] || \
    [ "${CASE_NAME}" = 'worker_no_new' ] || \
    [ "${CASE_NAME}" = 'worker_generation_unreadable' ] || \
    [ "${CASE_NAME}" = 'worker_persistent' ]; then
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
        self.app_dir = self.case_dir / 'app'
        self.calls = self.case_dir / 'calls'
        (self.proc / 'root').mkdir(parents=True)
        (self.proc / 'sys' / 'kernel' / 'random').mkdir(parents=True)
        self.home.mkdir()
        self.app_dir.mkdir()
        (self.venv / 'bin').mkdir(parents=True)
        self.calls.write_text('')
        (self.proc / 'sys' / 'kernel' / 'random' / 'boot_id').write_text(
            'boot-test-1\n'
        )
        python = self.venv / 'bin' / 'python'
        python.write_text(r'''#!/bin/bash
set -euo pipefail
if [ "${1:-}" != '-I' ] || [ "${2:-}" != '-S' ]; then
    exit 0
fi
for last_arg in "$@"; do :; done

emit() {
    printf '%s\x1f%s\x1f%s\x1f%s\n' "$1" "$2" "$3" "$4"
}

spec() {
    local path="$1" candidate
    SPEC_KIND='none'
    SPEC_ORIGIN=''
    if [ -f "$path/gunicorn/__init__.py" ]; then
        SPEC_KIND='package'
        SPEC_ORIGIN="$path/gunicorn/__init__.py"
        return
    fi
    for candidate in \
        "$path/gunicorn/__init__.pyc" \
        "$path/gunicorn/__init__.so" \
        "$path"/gunicorn/__init__.*.so \
        "$path/gunicorn.py" \
        "$path/gunicorn.pyc" \
        "$path/gunicorn.so" \
        "$path"/gunicorn.*.so; do
        if [ -f "$candidate" ]; then
            SPEC_KIND='module'
            SPEC_ORIGIN="$candidate"
            return
        fi
    done
    if [ -d "$path/gunicorn" ]; then
        SPEC_KIND='namespace'
    fi
}

if [[ "$*" == *'PathFinder.find_spec'* ]]; then
    paths=()
    if [ -f "$last_arg/bin/import-paths" ]; then
        mapfile -t paths < "$last_arg/bin/import-paths"
    else
        paths=(
            "$last_arg/lib/python312.zip"
            "$last_arg/lib/python3.12"
            "$last_arg/lib/python3.12/lib-dynload"
            "$last_arg/lib/python3.12/site-packages"
        )
    fi
    selected_kind='none'
    selected_origin=''
    kinds=()
    origins=()
    for path in "${paths[@]}"; do
        spec "$path"
        kinds+=("$SPEC_KIND")
        origins+=("$SPEC_ORIGIN")
        if [ "$selected_kind" = 'none' ] && [ "$SPEC_KIND" != 'none' ]; then
            selected_kind="$SPEC_KIND"
            selected_origin="$SPEC_ORIGIN"
        fi
    done
    emit 'SELECTED' '' "$selected_origin" "$selected_kind"
    for index in "${!paths[@]}"; do
        emit 'PATH' "${paths[$index]}" "${origins[$index]}" "${kinds[$index]}"
    done
else
    if [ -f "$last_arg/bin/site-paths" ]; then
        command cat "$last_arg/bin/site-paths"
    else
        printf '%s/lib/python3.12/site-packages\n' "$last_arg"
    fi
fi
''')
        python.chmod(0o755)
        gunicorn = self.venv / 'bin' / 'gunicorn'
        gunicorn.write_text('')
        gunicorn.chmod(0o755)
        default_package = (
            self.venv / 'lib' / 'python3.12' / 'site-packages' / 'gunicorn'
        )
        default_package.mkdir(parents=True, exist_ok=True)
        (default_package / '__init__.py').write_text('')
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
            'ps_count': '0',
        }
        for key, value in defaults.items():
            self._write_root(key, value)
        self.pid_file = self.case_dir / 'gunicorn.pid'
        self.pid_file.write_text('100\n')
        self.write_process(100)
        self.write_process(101)
        self.write_process(102)
        self._write_children(100, [101])
        self._write_children(101, [])
        self._write_children(102, [])
        self._write_root('default_hup_worker', '102\n')

    def _write_root(self, name, value):
        path = self.proc / 'root' / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value)

    def _write_children(self, pid, children):
        path = self.proc / str(pid) / 'task' / str(pid) / 'children'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(' '.join(str(child) for child in children))

    def _valid_argv(self, interpreter=None, module=True):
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
        ]

    def write_process(
        self,
        pid,
        argv=None,
        environ=None,
        start='100000',
        children=None,
    ):
        argv = self._valid_argv() if argv is None else argv
        environ = self._valid_environment() if environ is None else environ
        directory = self.proc / str(pid)
        directory.mkdir(parents=True, exist_ok=True)
        cwd = directory / 'cwd'
        if cwd.is_symlink():
            cwd.unlink()
        cwd.symlink_to(self.app_dir, target_is_directory=True)
        (directory / 'cmdline').write_bytes(
            b'\0'.join(os.fsencode(argument) for argument in argv)
            + (b'\0' if argv else b'')
        )
        (directory / 'environ').write_bytes(
            b'\0'.join(os.fsencode(entry) for entry in environ)
            + (b'\0' if environ else b'')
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

    def write_pair(self, argv=None, environ=None):
        self.write_process(100, argv=argv, environ=environ, children=[101])
        self.write_process(101, argv=argv, environ=environ, children=[])

    def set_process_cwd(self, pid, directory):
        cwd = self.proc / str(pid) / 'cwd'
        if cwd.is_symlink():
            cwd.unlink()
        cwd.symlink_to(directory, target_is_directory=True)

    def _environment(self, case_name):
        environment = os.environ.copy()
        environment.update({
            'FAKE_PROC': str(self.proc),
            'FAKE_HOME': str(self.home),
            'FAKE_VENV': str(self.venv),
            'ACTIVATED_VENV_DIR': str(self.venv),
            'ACTIVE_VENV_DIR': str(self.venv),
            'APP_DIR': str(self.app_dir),
            'ACTIVE_APP_DIR': str(self.app_dir),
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

        table_cases = {
            'nonnumeric_ppid': ('100 1\n101 invalid\n', 0),
            'extra_column': ('100 1\n101 100 unexpected\n', 0),
            'partial_output_with_error': ('100 1\n101 100\n', 1),
            'empty_table': ('', 0),
        }
        for name, (table, status) in table_cases.items():
            with self.subTest(name=name):
                self._new_case(f'worker-table-{name}')
                self.write_pair()
                self._write_root('ps_table_override', table)
                self._write_root('ps_table_status', str(status))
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

    def test_f08_only_unambiguous_module_invocations_complete_preflight_and_hup(self):
        for name in (
            'absolute',
            'allowed_options',
            'relative_file_options',
            'safe_additional_options',
            'safe_pythonpath',
            'trusted_subdirectory_pythonpath',
            'canonical_app_pythonpath',
            'safe_gunicorn_cmd_args',
            'relative',
            'python3_symlink',
            'empty_pythonpath',
            'missing_virtual_env',
            'empty_gunicorn_cmd_args',
        ):
            with self.subTest(name=name):
                self._new_case(f'valid-{name}')
                argv = self._valid_argv()
                environ = self._valid_environment()
                site_packages = self.venv / 'lib' / 'python3.12' / 'site-packages'
                if name in (
                    'safe_additional_options', 'safe_pythonpath',
                    'safe_gunicorn_cmd_args',
                ):
                    package = site_packages / 'gunicorn'
                    package.mkdir(parents=True, exist_ok=True)
                    (package / '__init__.py').write_text('')
                if name == 'allowed_options':
                    access_dir = self.home / '.local' / 'share' / 'tomb'
                    error_dir = self.home / '.localized' / 'tomb'
                    access_dir.mkdir(parents=True)
                    error_dir.mkdir(parents=True)
                    argv += [
                        '--bind', '127.0.0.1:8001',
                        '--workers=2',
                        '--pid', str(self.app_dir / 'gunicorn.pid'),
                        '--access-logfile', str(access_dir / 'access.log'),
                        '--error-logfile=' + str(error_dir / 'error.log'),
                    ]
                elif name == 'relative_file_options':
                    argv += [
                        '--pid', 'gunicorn.pid',
                        '--access-logfile', 'logs/access.log',
                        '--error-logfile=-',
                    ]
                elif name == 'safe_additional_options':
                    argv += [
                        '--backlog', '128',
                        '--worker-class', 'gthread',
                        '--threads=2',
                        '--worker-connections', '100',
                        '--max-requests', '1000',
                        '--max-requests-jitter=50',
                        '--timeout', '30',
                        '--graceful-timeout', '20',
                        '--keep-alive=5',
                        '--limit-request-line', '4094',
                        '--limit-request-fields', '50',
                        '--limit-request-field_size=8190',
                        '--log-level', 'info',
                        '--pythonpath', f'{self.app_dir},{site_packages}',
                    ]
                elif name == 'safe_pythonpath':
                    environ.append(f'PYTHONPATH={self.app_dir}:{site_packages}')
                elif name == 'trusted_subdirectory_pythonpath':
                    app_plugins = self.app_dir / 'plugins'
                    venv_helpers = self.venv / 'helpers'
                    app_plugins.mkdir()
                    venv_helpers.mkdir()
                    environ.append(f'PYTHONPATH={app_plugins}:{venv_helpers}')
                elif name == 'canonical_app_pythonpath':
                    environ.append(
                        f'PYTHONPATH={self.app_dir}/../{self.app_dir.name}'
                    )
                elif name == 'safe_gunicorn_cmd_args':
                    environ.append(
                        'GUNICORN_CMD_ARGS=--workers 3 --timeout 30 '
                        f'--pythonpath {self.app_dir}'
                    )
                    argv += ['--workers', '2']
                elif name == 'relative':
                    argv = self._valid_argv(interpreter='python')
                elif name == 'python3_symlink':
                    interpreter = self.venv / 'bin' / 'python3'
                    interpreter.symlink_to(self.venv / 'bin' / 'python')
                    argv = self._valid_argv(interpreter=str(interpreter))
                elif name == 'empty_pythonpath':
                    environ.append('PYTHONPATH=')
                elif name == 'missing_virtual_env':
                    environ = [
                        entry for entry in environ
                        if not entry.startswith('VIRTUAL_ENV=')
                    ]
                elif name == 'empty_gunicorn_cmd_args':
                    environ.append('GUNICORN_CMD_ARGS=')
                self.write_pair(argv=argv, environ=environ)
                result = self.run_case('preflight_and_restart')
                self.assert_valid_combined_run(result)

    def test_f08_script_shebang_and_ambiguous_argv_abort_before_fetch_and_restart(self):
        for name in (
            'python_script',
            'direct_shebang',
            'app_without_colon',
            'options_before_app',
            'trailing_empty_argument',
            'extra_positional',
        ):
            with self.subTest(name=name):
                self._new_case(f'invalid-{name}')
                if name == 'python_script':
                    argv = self._valid_argv(module=False)
                elif name == 'direct_shebang':
                    argv = [
                        str(self.venv / 'bin' / 'gunicorn'),
                        'tomb.wsgi:application',
                    ]
                elif name == 'app_without_colon':
                    argv = [
                        str(self.venv / 'bin' / 'python'),
                        '-m', 'gunicorn', 'tomb.wsgi',
                    ]
                elif name == 'options_before_app':
                    argv = [
                        str(self.venv / 'bin' / 'python'),
                        '-m', 'gunicorn', '--bind', '127.0.0.1:8001',
                        'tomb.wsgi:application',
                    ]
                elif name == 'trailing_empty_argument':
                    argv = self._valid_argv() + ['']
                else:
                    argv = self._valid_argv() + ['tomb.wsgi:application']
                self.write_pair(argv=argv)
                result = self.run_case('preflight_and_restart')
                self.assert_aborts_without_fetch_or_restart(result)

    def test_f06_gunicorn_options_and_environment_abort_before_fetch_and_restart(self):
        option_cases = {
            'user_site_pythonpath': lambda: [
                '--pythonpath=' + str(
                    self.home / '.local' / 'lib' / 'python3.12' / 'site-packages'
                )
            ],
            'external_pythonpath': lambda: [
                '--pythonpath=' + str(self.case_dir / 'external')
            ],
            'config': lambda: ['--config=' + str(self.app_dir / 'settings.py')],
            'chdir': lambda: ['--chdir=/tmp'],
            'daemon': lambda: ['--daemon'],
            'raw_env': lambda: ['--raw-env=SECRET=value'],
            'reload': lambda: ['--reload'],
            'preload': lambda: ['--preload'],
            'log_config': lambda: ['--log-config=/tmp/logging.json'],
            'paste': lambda: ['--paste=tomb.wsgi:application'],
            'foreign_worker_class': lambda: ['--worker-class=foreign'],
            'unknown': lambda: ['--unknown=value'],
            'missing_option_value': lambda: ['--bind'],
            'workers_zero': lambda: ['--workers=0'],
            'threads_zero': lambda: ['--threads=0'],
            'timeout_negative': lambda: ['--timeout=-1'],
            'log_level_verbose': lambda: ['--log-level=verbose'],
            'empty_pythonpath': lambda: ['--pythonpath='],
            'too_many_request_fields': lambda: ['--limit-request-fields=1001'],
            'limit_request_field_size_hyphen': lambda: [
                '--limit-request-field-size=8190'
            ],
        }
        for name, options_factory in option_cases.items():
            with self.subTest(kind='argv', name=name):
                self._new_case(f'option-{name}')
                (self.case_dir / 'external').mkdir()
                user_site = (
                    self.home / '.local' / 'lib' / 'python3.12' / 'site-packages'
                )
                user_site.mkdir(parents=True)
                self.write_pair(argv=self._valid_argv() + options_factory())
                result = self.run_case('preflight_and_restart')
                self.assert_aborts_without_fetch_or_restart(result)

        for target in (100, 101):
            for name in (
                'gunicorn_cmd_args_config',
                'gunicorn_cmd_args_external_pythonpath',
                'gunicorn_cmd_args_quoted',
                'gunicorn_cmd_args_semicolon',
                'gunicorn_cmd_args_overridden_invalid',
                'pythonhome',
                'empty_pythonhome',
                'pythonsafepath',
                'empty_pythonsafepath',
                'pythonplatlibdir',
                'empty_pythonplatlibdir',
                'duplicate_pythonsafepath',
                'duplicate_pythonplatlibdir',
                'duplicate_pythonnousersite',
                'duplicate_path',
                'duplicate_gunicorn_cmd_args',
            ):
                with self.subTest(kind='environment', target=target, name=name):
                    self._new_case(f'env-{target}-{name}')
                    external = self.case_dir / 'external'
                    external.mkdir()
                    environ = self._valid_environment()
                    if name == 'gunicorn_cmd_args_config':
                        environ.append('GUNICORN_CMD_ARGS=--config=/tmp/gunicorn.py')
                    elif name == 'gunicorn_cmd_args_external_pythonpath':
                        environ.append(
                            f'GUNICORN_CMD_ARGS=--pythonpath {external}'
                        )
                    elif name == 'gunicorn_cmd_args_quoted':
                        environ.append(
                            "GUNICORN_CMD_ARGS=--bind '127.0.0.1:8001'"
                        )
                    elif name == 'gunicorn_cmd_args_semicolon':
                        environ.append(
                            'GUNICORN_CMD_ARGS=--workers 2;--timeout 30'
                        )
                    elif name == 'gunicorn_cmd_args_overridden_invalid':
                        environ.append(
                            'GUNICORN_CMD_ARGS=--workers invalid --workers 2'
                        )
                    elif name == 'pythonhome':
                        environ.append('PYTHONHOME=/tmp')
                    elif name == 'empty_pythonhome':
                        environ.append('PYTHONHOME=')
                    elif name == 'pythonsafepath':
                        environ.append('PYTHONSAFEPATH=1')
                    elif name == 'empty_pythonsafepath':
                        environ.append('PYTHONSAFEPATH=')
                    elif name == 'pythonplatlibdir':
                        environ.append('PYTHONPLATLIBDIR=lib64')
                    elif name == 'empty_pythonplatlibdir':
                        environ.append('PYTHONPLATLIBDIR=')
                    elif name == 'duplicate_pythonsafepath':
                        environ.extend(['PYTHONSAFEPATH=1', 'PYTHONSAFEPATH=1'])
                    elif name == 'duplicate_pythonplatlibdir':
                        environ.extend(['PYTHONPLATLIBDIR=lib', 'PYTHONPLATLIBDIR=lib'])
                    elif name == 'duplicate_pythonnousersite':
                        environ.append('PYTHONNOUSERSITE=1')
                    elif name == 'duplicate_path':
                        environ.append(f'PATH={self.venv}/bin:/usr/bin:/bin')
                    else:
                        environ.extend([
                            'GUNICORN_CMD_ARGS=', 'GUNICORN_CMD_ARGS='
                        ])
                    self.write_process(100, children=[101])
                    self.write_process(101, children=[])
                    self.write_process(
                        target,
                        environ=environ,
                        children=[101] if target == 100 else [],
                    )
                    result = self.run_case('preflight_and_restart')
                    self.assert_aborts_without_fetch_or_restart(result)

    def test_f06_cwd_config_and_module_shadow_abort_before_fetch_and_restart(self):
        for name in (
            'cwd_master',
            'cwd_worker',
            'config_file',
            'module_file',
            'module_package',
            'module_extension',
        ):
            with self.subTest(name=name):
                self._new_case(f'layout-{name}')
                self.write_pair()
                if name in ('cwd_master', 'cwd_worker'):
                    other = self.case_dir / 'other'
                    other.mkdir()
                    self.set_process_cwd(100 if name == 'cwd_master' else 101, other)
                elif name == 'config_file':
                    (self.app_dir / 'gunicorn.conf.py').write_text('')
                elif name == 'module_file':
                    (self.app_dir / 'gunicorn.py').write_text('')
                elif name == 'module_package':
                    (self.app_dir / 'gunicorn').mkdir()
                    (self.app_dir / 'gunicorn' / '__init__.py').write_text('')
                else:
                    (self.app_dir / 'gunicorn.cpython-312-x86_64-linux-gnu.so').write_text('')
                result = self.run_case('preflight_and_restart')
                self.assert_aborts_without_fetch_or_restart(result)

    def test_f07_pythonpath_and_noncanonical_paths_abort_before_fetch_and_restart(self):
        cases = {
            'user_site': lambda: str(self.user_site),
            'dotdot_user_site': lambda: str(
                self.home / 'work' / '..' / '.local' / 'lib'
                / 'python3.12' / 'site-packages'
            ),
            'relative_parent': lambda: '../.local/lib/python3.12/site-packages',
            'external_path': lambda: str(self.case_dir / 'external'),
            'localized_path': lambda: str(self.home / '.localized' / 'python'),
            'missing_app_subdirectory': lambda: str(self.app_dir / 'missing'),
            'empty_leading': lambda: f':{self.app_dir}',
            'empty_trailing': lambda: f'{self.app_dir}:',
            'empty_middle': lambda: f'{self.app_dir}::{self.venv}',
        }
        for target in (100, 101):
            for name, value_factory in cases.items():
                with self.subTest(target=target, name=name):
                    self._new_case(f'pythonpath-{target}-{name}')
                    self.user_site = (
                        self.home / '.local' / 'lib' / 'python3.12' / 'site-packages'
                    )
                    self.user_site.mkdir(parents=True)
                    (self.case_dir / 'external').mkdir()
                    (self.home / '.localized' / 'python').mkdir(parents=True)
                    (self.app_dir / 'plugins').mkdir()
                    (self.venv / 'lib' / 'python3.12').mkdir(
                        parents=True, exist_ok=True
                    )
                    environ = self._valid_environment()
                    environ.append(f'PYTHONPATH={value_factory()}')
                    self.write_process(100, children=[101])
                    self.write_process(101, children=[])
                    self.write_process(
                        target,
                        environ=environ,
                        children=[101] if target == 100 else [],
                    )
                    result = self.run_case('preflight_and_restart')
                    self.assert_aborts_without_fetch_or_restart(result)

        for name in ('app_shadow_pythonpath', 'venv_shadow_pythonpath'):
            with self.subTest(name=name):
                self._new_case(name)
                if name == 'app_shadow_pythonpath':
                    shadow_dir = self.app_dir / 'plugins'
                else:
                    shadow_dir = self.venv / 'helpers'
                shadow_dir.mkdir()
                (shadow_dir / 'gunicorn.py').write_text('')
                environ = self._valid_environment()
                environ.append(f'PYTHONPATH={shadow_dir}')
                self.write_pair(environ=environ)
                result = self.run_case('preflight_and_restart')
                self.assert_aborts_without_fetch_or_restart(result)

        for name in ('argv_dotdot_user_site', 'maps_dotdot_user_site'):
            with self.subTest(name=name):
                self._new_case(name)
                user_site = (
                    self.home / '.local' / 'lib' / 'python3.12' / 'site-packages'
                )
                user_site.mkdir(parents=True)
                noncanonical = str(
                    self.home / 'work' / '..' / '.local' / 'lib'
                    / 'python3.12' / 'site-packages' / 'foreign.so'
                )
                self.write_pair()
                if name == 'argv_dotdot_user_site':
                    argv = self._valid_argv() + ['--access-logfile=' + noncanonical]
                    self.write_pair(argv=argv)
                else:
                    (self.proc / '100' / 'maps').write_text(
                        '00400000-00452000 r-xp 00000000 08:02 12345 '
                        + noncanonical + '\n'
                    )
                result = self.run_case('preflight_and_restart')
                self.assert_aborts_without_fetch_or_restart(result)

    def test_f10_foreign_versioned_site_packages_abort_before_fetch_and_restart(self):
        self._new_case('f10-foreign-versioned-site-packages')
        foreign = self.venv / 'lib' / 'python3.99' / 'site-packages'
        foreign.mkdir(parents=True)
        marker = self.case_dir / 'foreign-imported'
        (foreign / 'gunicorn.py').write_text(
            'from pathlib import Path\n'
            f'Path({str(marker)!r}).write_text("foreign-shadow")\n'
            'VALUE = "foreign-shadow"\n'
        )

        control_environment = os.environ.copy()
        for key in ('PYTHONHOME', 'PYTHONUSERBASE', 'GUNICORN_CMD_ARGS'):
            control_environment.pop(key, None)
        control_environment.update({
            'PYTHONPATH': str(foreign),
            'PYTHONNOUSERSITE': '1',
            'PYTHONDONTWRITEBYTECODE': '1',
        })
        control = subprocess.run(
            [
                sys.executable,
                '-s',
                '-c',
                'import gunicorn; assert gunicorn.VALUE == "foreign-shadow"',
            ],
            env=control_environment,
            text=True,
            capture_output=True,
            timeout=15,
            check=False,
        )
        self.assertEqual(
            control.returncode,
            0,
            msg=f'stdout:\n{control.stdout}\nstderr:\n{control.stderr}',
        )
        self.assertTrue(marker.exists())
        marker.unlink()

        environ = self._valid_environment()
        environ.append(f'PYTHONPATH={foreign}')
        self.write_pair(environ=environ)
        result = self.run_case('preflight_and_restart')
        self.assert_aborts_without_fetch_or_restart(result)
        self.assertFalse(marker.exists())

    def test_f10_actual_site_packages_reject_ambiguous_gunicorn(self):
        for name in (
            'module_file',
            'module_file_implicit',
            'missing_package_implicit',
            'package_initializer_extension',
            'external_package_symlink',
        ):
            with self.subTest(name=name):
                self._new_case(f'f10-actual-site-{name}')
                site_packages = (
                    self.venv / 'lib' / 'python3.12' / 'site-packages'
                )
                package = site_packages / 'gunicorn'
                package.mkdir(parents=True, exist_ok=True)
                (package / '__init__.py').write_text('')
                if name in ('module_file', 'module_file_implicit'):
                    (site_packages / 'gunicorn.py').write_text('')
                elif name == 'missing_package_implicit':
                    (package / '__init__.py').unlink()
                    package.rmdir()
                elif name == 'package_initializer_extension':
                    (
                        package / '__init__.cpython-312-x86_64-linux-gnu.so'
                    ).write_text('')
                else:
                    external = self.case_dir / 'external-package'
                    external.mkdir()
                    (external / '__init__.py').write_text('')
                    (package / '__init__.py').unlink()
                    package.rmdir()
                    package.symlink_to(external, target_is_directory=True)
                environ = self._valid_environment()
                if not name.endswith('_implicit'):
                    environ.append(f'PYTHONPATH={site_packages}')
                self.write_pair(environ=environ)
                result = self.run_case('preflight_and_restart')
                self.assert_aborts_without_fetch_or_restart(result)

    def test_f10_duplicate_canonical_site_paths_are_counted_once(self):
        self._new_case('f10-duplicate-canonical-site-paths')
        (self.venv / 'lib64').symlink_to(
            self.venv / 'lib', target_is_directory=True
        )
        site_packages = (
            self.venv / 'lib64' / 'python3.12' / 'site-packages'
        )
        canonical_site_packages = (
            self.venv / 'lib' / 'python3.12' / 'site-packages'
        )
        (self.venv / 'bin' / 'site-paths').write_text(
            f'{site_packages}\n{canonical_site_packages}\n'
        )
        (self.venv / 'bin' / 'import-paths').write_text(
            f'{self.venv}/lib/python312.zip\n'
            f'{self.venv}/lib/python3.12\n'
            f'{self.venv}/lib/python3.12/lib-dynload\n'
            f'{site_packages}\n{canonical_site_packages}\n'
        )
        environ = self._valid_environment()
        environ.append(f'PYTHONPATH={site_packages}')
        self.write_pair(environ=environ)
        result = self.run_case('preflight_and_restart')
        self.assert_valid_combined_run(result)

    def test_f10_nested_venv_site_packages_and_app_shadows(self):
        for name in (
            'lib',
            'lib64',
            'app_root',
            'app_subdirectory',
            'venv_subdirectory',
        ):
            with self.subTest(name=name):
                self._new_case(f'f10-nested-{name}')
                nested_venv = self.app_dir / '.venv'
                self.venv.rename(nested_venv)
                self.venv = nested_venv
                environ = self._valid_environment()
                if name in ('lib', 'lib64'):
                    if name == 'lib64':
                        (self.venv / 'lib64').symlink_to(
                            self.venv / 'lib', target_is_directory=True
                        )
                    site_packages = (
                        self.venv / name / 'python3.12' / 'site-packages'
                    )
                    environ.append(f'PYTHONPATH={site_packages}')
                else:
                    if name == 'app_root':
                        shadow_dir = self.app_dir
                    elif name == 'app_subdirectory':
                        shadow_dir = self.app_dir / 'plugins'
                    else:
                        shadow_dir = self.venv / 'helpers'
                    shadow_dir.mkdir(exist_ok=True)
                    (shadow_dir / 'gunicorn.py').write_text('')
                    environ.append(f'PYTHONPATH={shadow_dir}')
                self.write_pair(environ=environ)
                self.write_process(102, environ=environ, children=[])
                result = self.run_case('preflight_and_restart')
                if name in ('lib', 'lib64'):
                    self.assert_valid_combined_run(result)
                else:
                    self.assert_aborts_without_fetch_or_restart(result)

    def test_f12_automatic_sys_path_shadow_aborts_before_fetch_and_restart(self):
        cases = {
            'zip': 'lib/python312.zip',
            'stdlib': 'lib/python3.12',
            'dynload': 'lib/python3.12/lib-dynload',
        }
        for name, relative in cases.items():
            with self.subTest(name=name):
                self._new_case(f'f12-{name}')
                foreign_directory = self.venv / relative
                foreign_directory.mkdir(parents=True, exist_ok=True)
                marker = self.case_dir / f'{name}-executed'
                (foreign_directory / 'gunicorn.py').write_text(
                    'from pathlib import Path\n'
                    f'Path({str(marker)!r}).write_text("executed")\n'
                )
                self.write_pair()
                result = self.run_case('preflight_and_restart')
                self.assert_aborts_without_fetch_or_restart(result)
                self.assertFalse(marker.exists())

    def test_f10_automatic_external_path_aborts_before_fetch_and_restart(self):
        self._new_case('f10-automatic-external-path')
        foreign = self.case_dir / 'foreign-auto'
        foreign.mkdir()
        marker = self.case_dir / 'foreign-executed'
        (foreign / 'gunicorn.py').write_text(
            'from pathlib import Path\n'
            f'Path({str(marker)!r}).write_text("executed")\n'
        )
        site_packages = self.venv / 'lib' / 'python3.12' / 'site-packages'
        (self.venv / 'bin' / 'import-paths').write_text(
            f'{foreign}\n'
            f'{self.venv}/lib/python312.zip\n'
            f'{self.venv}/lib/python3.12\n'
            f'{self.venv}/lib/python3.12/lib-dynload\n'
            f'{site_packages}\n'
        )
        self.write_pair()
        result = self.run_case('preflight_and_restart')
        self.assert_aborts_without_fetch_or_restart(result)
        self.assertFalse(marker.exists())

    def _clean_python_environment(self):
        environment = os.environ.copy()
        for key in list(environment):
            if key.startswith('PYTHON'):
                environment.pop(key)
        environment['PYTHONDONTWRITEBYTECODE'] = '1'
        return environment

    def _copy_python_base(self, base):
        major, minor = sys.version_info.major, sys.version_info.minor
        binary_name = f'python{major}.{minor}'
        bin_directory = base / 'bin'
        bin_directory.mkdir(parents=True)
        binary = bin_directory / binary_name
        shutil.copy2(sys.executable, binary)
        for name in dict.fromkeys(('python', 'python3', f'python{major}')):
            (bin_directory / name).symlink_to(binary_name)

        base_prefix = Path(sys.base_prefix)
        stdlib = Path(sysconfig.get_path('stdlib'))
        relative_stdlib = stdlib.relative_to(base_prefix)
        shutil.copytree(
            stdlib,
            base / relative_stdlib,
            ignore=shutil.ignore_patterns(
                '__pycache__', '*.pyc', 'site-packages'
            ),
        )

        library_directory = Path(
            sysconfig.get_config_var('LIBDIR') or base_prefix / 'lib'
        )
        for key in ('LDLIBRARY', 'INSTSONAME'):
            name = sysconfig.get_config_var(key)
            if not name:
                continue
            source = library_directory / name
            if source.is_file():
                destination = base / 'lib' / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, destination)
        return binary, base / relative_stdlib

    def test_f12_real_loader_rejects_automatic_path_shadowing(self):
        environment = self._clean_python_environment()
        base = self.root / 'python-home'
        base_python, stdlib = self._copy_python_base(base)
        environment['LD_LIBRARY_PATH'] = str(base / 'lib')
        venv = self.root / 'real-venv'
        created = subprocess.run(
            [
                str(base_python), '-I', '-B', '-m', 'venv',
                '--without-pip', str(venv),
            ],
            env=environment,
            text=True,
            capture_output=True,
            timeout=60,
            check=False,
        )
        self.assertEqual(
            created.returncode,
            0,
            msg=f'stdout:\n{created.stdout}\nstderr:\n{created.stderr}',
        )
        python = venv / 'bin' / 'python'
        queried = subprocess.run(
            [
                str(python), '-I', '-S', '-B', '-c',
                'import json, site, sys; '
                'print(json.dumps({"paths": sys.path, '
                '"site": site.getsitepackages([sys.argv[1]])}))',
                str(venv),
            ],
            env=environment,
            text=True,
            capture_output=True,
            timeout=15,
            check=False,
        )
        self.assertEqual(
            queried.returncode,
            0,
            msg=f'stdout:\n{queried.stdout}\nstderr:\n{queried.stderr}',
        )
        query = json.loads(queried.stdout)
        automatic_paths = [Path(value) for value in query['paths']]
        site_paths = [Path(value) for value in query['site']]
        self.assertGreater(len(site_paths), 0)
        package = site_paths[0] / 'gunicorn'
        package.mkdir(parents=True)
        (package / '__init__.py').write_text('')

        function_names = (
            'canonical_absolute_path',
            'path_is_within',
            'active_venv_site_packages',
            'gunicorn_site_packages_unambiguous',
            'gunicorn_automatic_import_origin_unambiguous',
        )
        functions = '\n'.join(
            self._extract_function(name) for name in function_names
        )
        harness = self.root / 'f12-real-harness.sh'
        harness.write_text(
            '#!/bin/bash\nset -euo pipefail\n'
            + functions
            + '\nACTIVE_VENV_DIR="$1"\n'
            + 'ACTIVATED_VENV_DIR="$1"\n'
            + 'gunicorn_automatic_import_origin_unambiguous\n'
        )

        def run_harness():
            return subprocess.run(
                ['bash', '--noprofile', '--norc', str(harness), str(venv)],
                env=environment,
                text=True,
                capture_output=True,
                timeout=20,
                check=False,
            )

        positive = run_harness()
        self.assertEqual(
            positive.returncode,
            0,
            msg=f'stdout:\n{positive.stdout}\nstderr:\n{positive.stderr}',
        )

        major, minor = sys.version_info.major, sys.version_info.minor
        zip_path = stdlib.parent / f'python{major}{minor}.zip'
        dynload = stdlib / 'lib-dynload'
        self.assertIn(zip_path, automatic_paths)
        self.assertIn(stdlib, automatic_paths)
        self.assertIn(dynload, automatic_paths)
        cases = (
            ('zip-directory', zip_path),
            ('stdlib', stdlib),
            ('dynload', dynload),
            ('zip-archive', zip_path),
        )
        for name, path in cases:
            with self.subTest(name=name):
                marker = self.root / f'{name}-executed'
                foreign = None
                created_directory = False
                try:
                    foreign_code = (
                        'from pathlib import Path\n'
                        f'Path({str(marker)!r}).write_text("executed")\n'
                    )
                    if name == 'zip-archive':
                        self.assertFalse(path.exists())
                        with zipfile.ZipFile(path, 'w') as archive:
                            archive.writestr('gunicorn.py', foreign_code)
                        foreign = path
                    else:
                        created_directory = not path.exists()
                        path.mkdir(parents=True, exist_ok=True)
                        foreign = path / 'gunicorn.py'
                        foreign.write_text(foreign_code)

                    control = subprocess.run(
                        [str(python), '-I', '-B', '-c', 'import gunicorn'],
                        env=environment,
                        text=True,
                        capture_output=True,
                        timeout=15,
                        check=False,
                    )
                    self.assertEqual(
                        control.returncode,
                        0,
                        msg=(
                            f'stdout:\n{control.stdout}\n'
                            f'stderr:\n{control.stderr}'
                        ),
                    )
                    self.assertTrue(
                        marker.exists(),
                        'Der Kontrollimport lud nicht das Fremdmodul.',
                    )
                    marker.unlink()

                    result = run_harness()
                    self.assertNotEqual(
                        result.returncode,
                        0,
                        msg=(
                            f'stdout:\n{result.stdout}\n'
                            f'stderr:\n{result.stderr}'
                        ),
                    )
                    self.assertFalse(
                        marker.exists(),
                        'Die Loader-Prüfung führte Fremdcode aus.',
                    )
                finally:
                    marker.unlink(missing_ok=True)
                    if foreign is not None:
                        foreign.unlink(missing_ok=True)
                    if created_directory:
                        path.rmdir()

                positive = run_harness()
                self.assertEqual(
                    positive.returncode,
                    0,
                    msg=(
                        f'stdout:\n{positive.stdout}\n'
                        f'stderr:\n{positive.stderr}'
                    ),
                )

    def test_f10_real_pth_and_process_path_regressions(self):
        environment = self._clean_python_environment()
        base = self.root / 'f10-python-home'
        base_python, stdlib = self._copy_python_base(base)
        environment['LD_LIBRARY_PATH'] = str(base / 'lib')
        venv = self.root / 'f10-real-venv'
        created = subprocess.run(
            [
                str(base_python), '-I', '-B', '-m', 'venv',
                '--without-pip', str(venv),
            ],
            env=environment,
            text=True,
            capture_output=True,
            timeout=60,
            check=False,
        )
        self.assertEqual(
            created.returncode,
            0,
            msg=f'stdout:\n{created.stdout}\nstderr:\n{created.stderr}',
        )
        python = venv / 'bin' / 'python'
        queried = subprocess.run(
            [
                str(python), '-I', '-S', '-B', '-c',
                'import json, site, sys; '
                'print(json.dumps(site.getsitepackages([sys.argv[1]])))',
                str(venv),
            ],
            env=environment,
            text=True,
            capture_output=True,
            timeout=15,
            check=False,
        )
        self.assertEqual(
            queried.returncode,
            0,
            msg=f'stdout:\n{queried.stdout}\nstderr:\n{queried.stderr}',
        )
        site_paths = [Path(value) for value in json.loads(queried.stdout)]
        self.assertGreater(len(site_paths), 0)
        package = site_paths[0] / 'gunicorn'
        package.mkdir(parents=True)
        (package / '__init__.py').write_text('')
        app = self.root / 'f10-app'
        app.mkdir()

        function_names = (
            'canonical_absolute_path',
            'path_is_within',
            'active_venv_site_packages',
            'gunicorn_site_packages_unambiguous',
            'gunicorn_automatic_import_origin_unambiguous',
        )
        functions = '\n'.join(
            self._extract_function(name) for name in function_names
        )
        harness = self.root / 'f10-real-harness.sh'
        harness.write_text(
            '#!/bin/bash\nset -euo pipefail\n'
            + functions
            + '\nACTIVE_VENV_DIR="$1"\n'
            + 'ACTIVATED_VENV_DIR="$1"\n'
            + 'gunicorn_automatic_import_origin_unambiguous "$2" "$3"\n'
        )

        def run_harness(pythonpath=''):
            return subprocess.run(
                [
                    'bash', '--noprofile', '--norc', str(harness),
                    str(venv), str(app), pythonpath,
                ],
                env=environment,
                text=True,
                capture_output=True,
                timeout=20,
                check=False,
            )

        def run_control(
            code,
            extra_environment=None,
            isolated=False,
            enable_user_site=False,
            executable=None,
        ):
            control_environment = environment.copy()
            if extra_environment:
                control_environment.update(extra_environment)
            arguments = [str(executable or python)]
            if isolated:
                arguments.append('-I')
            elif not enable_user_site:
                arguments.append('-s')
            if enable_user_site:
                control_environment.pop('PYTHONNOUSERSITE', None)
            else:
                control_environment['PYTHONNOUSERSITE'] = '1'
            arguments.extend(['-B', '-c', code])
            return subprocess.run(
                arguments,
                cwd=app,
                env=control_environment,
                text=True,
                capture_output=True,
                timeout=15,
                check=False,
            )

        def assert_control(result, markers=()):
            self.assertEqual(
                result.returncode,
                0,
                msg=f'stdout:\n{result.stdout}\nstderr:\n{result.stderr}',
            )
            for marker in markers:
                self.assertTrue(marker.exists(), f'Kontrollmarker fehlt: {marker}')
                marker.unlink()

        def assert_rejected(result, markers=()):
            self.assertNotEqual(
                result.returncode,
                0,
                msg=f'stdout:\n{result.stdout}\nstderr:\n{result.stderr}',
            )
            for marker in markers:
                self.assertFalse(
                    marker.exists(),
                    f'Die Loader-Prüfung führte Fremdcode aus: {marker}',
                )

        positive = run_harness()
        self.assertEqual(
            positive.returncode,
            0,
            msg=f'stdout:\n{positive.stdout}\nstderr:\n{positive.stderr}',
        )

        helpers = venv / 'helpers'
        helpers.mkdir()
        (helpers / 'pth_helper.py').write_text('VALUE = "safe-pth"\n')
        pth = site_paths[0] / 'zz-regression.pth'
        try:
            pth.write_text(os.path.relpath(helpers, site_paths[0]) + '\n')
            assert_control(run_control(
                'import pth_helper; assert pth_helper.VALUE == "safe-pth"',
                isolated=True,
            ))
            positive = run_harness()
            self.assertEqual(
                positive.returncode,
                0,
                msg=f'stdout:\n{positive.stdout}\nstderr:\n{positive.stderr}',
            )
        finally:
            pth.unlink(missing_ok=True)

        external = self.root / 'external-pth'
        external.mkdir()
        external_marker = self.root / 'external-helper-executed'
        (external / 'external_helper.py').write_text(
            'from pathlib import Path\n'
            f'Path({str(external_marker)!r}).write_text("executed")\n'
        )
        try:
            pth.write_text(str(external) + '\n')
            assert_control(
                run_control('import external_helper', isolated=True),
                (external_marker,),
            )
            assert_rejected(run_harness(), (external_marker,))
        finally:
            pth.unlink(missing_ok=True)
            external_marker.unlink(missing_ok=True)

        foreign = self.root / 'foreign-auto'
        foreign.mkdir()
        foreign_marker = self.root / 'foreign-auto-executed'
        (foreign / 'gunicorn.py').write_text(
            'from pathlib import Path\n'
            f'Path({str(foreign_marker)!r}).write_text("executed")\n'
            'VALUE = "foreign-auto"\n'
        )
        pth_marker = self.root / 'executable-pth-executed'
        try:
            pth.write_text(
                'import pathlib, sys; '
                f'pathlib.Path({str(pth_marker)!r}).write_text("executed"); '
                f'sys.path.insert(0, {str(foreign)!r})\n'
            )
            assert_control(
                run_control(
                    'import gunicorn; assert gunicorn.VALUE == "foreign-auto"',
                    isolated=True,
                ),
                (pth_marker, foreign_marker),
            )
            assert_rejected(run_harness(), (pth_marker, foreign_marker))
        finally:
            pth.unlink(missing_ok=True)
            pth_marker.unlink(missing_ok=True)
            foreign_marker.unlink(missing_ok=True)

        real_pth = self.root / 'external-real.pth'
        real_pth.write_text(str(external) + '\n')
        try:
            pth.symlink_to(real_pth)
            assert_control(
                run_control('import external_helper', isolated=True),
                (external_marker,),
            )
            assert_rejected(run_harness(), (external_marker,))
        finally:
            pth.unlink(missing_ok=True)
            real_pth.unlink(missing_ok=True)
            external_marker.unlink(missing_ok=True)

        try:
            pth.write_bytes(b'\xff\xfe\x00')
            assert_rejected(run_harness())
        finally:
            pth.unlink(missing_ok=True)

        sitecustomize = site_paths[0] / 'sitecustomize.py'
        customize_marker = self.root / 'sitecustomize-executed'
        try:
            sitecustomize.write_text(
                'from pathlib import Path\n'
                f'Path({str(customize_marker)!r}).write_text("executed")\n'
            )
            assert_control(
                run_control('import gunicorn', isolated=True),
                (customize_marker,),
            )
            assert_rejected(run_harness(), (customize_marker,))
        finally:
            sitecustomize.unlink(missing_ok=True)
            customize_marker.unlink(missing_ok=True)

        usercustomize = site_paths[0] / 'usercustomize.py'
        customize_marker = self.root / 'usercustomize-executed'
        user_base = self.root / 'f10-user-base'
        major, minor = sys.version_info.major, sys.version_info.minor
        user_site = (
            user_base / 'lib' / f'python{major}.{minor}' / 'site-packages'
        )
        user_site.mkdir(parents=True)
        try:
            usercustomize.write_text(
                'from pathlib import Path\n'
                f'Path({str(customize_marker)!r}).write_text("executed")\n'
            )
            assert_control(
                run_control(
                    'import gunicorn',
                    extra_environment={
                        'PYTHONUSERBASE': str(user_base),
                        'PYTHONPATH': str(site_paths[0]),
                    },
                    enable_user_site=True,
                    executable=base_python,
                ),
                (customize_marker,),
            )
            assert_rejected(run_harness(), (customize_marker,))
        finally:
            usercustomize.unlink(missing_ok=True)
            customize_marker.unlink(missing_ok=True)

        config = venv / 'pyvenv.cfg'
        original_config = config.read_text()
        system_site_queried = subprocess.run(
            [
                str(base_python), '-I', '-S', '-B', '-c',
                'import json, site; print(json.dumps(site.getsitepackages()))',
            ],
            env=environment,
            text=True,
            capture_output=True,
            timeout=15,
            check=False,
        )
        self.assertEqual(
            system_site_queried.returncode,
            0,
            msg=(
                f'stdout:\n{system_site_queried.stdout}\n'
                f'stderr:\n{system_site_queried.stderr}'
            ),
        )
        base_site_paths = [
            Path(value) for value in json.loads(system_site_queried.stdout)
        ]
        self.assertGreater(len(base_site_paths), 0)
        base_site_paths[0].mkdir(parents=True, exist_ok=True)
        base_sitecustomize = base_site_paths[0] / 'sitecustomize.py'
        system_site_marker = self.root / 'system-sitecustomize-executed'
        try:
            enabled_config = original_config.replace(
                'include-system-site-packages = false',
                'include-system-site-packages = true',
            )
            self.assertNotEqual(enabled_config, original_config)
            config.write_text(enabled_config)
            base_sitecustomize.write_text(
                'from pathlib import Path\n'
                f'Path({str(system_site_marker)!r}).write_text("executed")\n'
            )
            assert_control(
                run_control('import gunicorn', isolated=True),
                (system_site_marker,),
            )
            assert_rejected(run_harness(), (system_site_marker,))
        finally:
            config.write_text(original_config)
            base_sitecustomize.unlink(missing_ok=True)
            system_site_marker.unlink(missing_ok=True)

        cwd_marker = self.root / 'cwd-foreign-executed'
        cwd_foreign = app / 'gunicorn.py'
        try:
            cwd_foreign.write_text(
                'from pathlib import Path\n'
                f'Path({str(cwd_marker)!r}).write_text("executed")\n'
            )
            assert_control(
                run_control('import gunicorn'),
                (cwd_marker,),
            )
            assert_rejected(run_harness(), (cwd_marker,))
        finally:
            cwd_foreign.unlink(missing_ok=True)
            cwd_marker.unlink(missing_ok=True)

        pythonpath_foreign = self.root / 'pythonpath-foreign'
        pythonpath_foreign.mkdir()
        pythonpath_marker = self.root / 'pythonpath-foreign-executed'
        (pythonpath_foreign / 'gunicorn.py').write_text(
            'from pathlib import Path\n'
            f'Path({str(pythonpath_marker)!r}).write_text("executed")\n'
        )
        try:
            assert_control(
                run_control(
                    'import gunicorn',
                    extra_environment={'PYTHONPATH': str(pythonpath_foreign)},
                ),
                (pythonpath_marker,),
            )
            assert_rejected(
                run_harness(str(pythonpath_foreign)),
                (pythonpath_marker,),
            )
        finally:
            pythonpath_marker.unlink(missing_ok=True)

        assert_control(run_control(
            'import pth_helper; assert pth_helper.VALUE == "safe-pth"',
            extra_environment={'PYTHONPATH': str(helpers)},
        ))
        positive = run_harness(str(helpers))
        self.assertEqual(
            positive.returncode,
            0,
            msg=f'stdout:\n{positive.stdout}\nstderr:\n{positive.stderr}',
        )
        positive = run_harness()
        self.assertEqual(
            positive.returncode,
            0,
            msg=f'stdout:\n{positive.stdout}\nstderr:\n{positive.stderr}',
        )

    def test_f09_known_old_workers_drain_before_strict_readiness(self):
        for case_name in ('worker_transient_readiness', 'worker_old_valid_drain'):
            with self.subTest(case=case_name):
                self._new_case(case_name.replace('_', '-'))
                result = self.run_case(case_name)
                self.assert_valid_combined_run(result)
                self.assertIn(
                    'Laufzeitprüfung hup nach Versuch 2 von 10 bestanden',
                    result.stdout,
                )
                self.assertEqual(
                    (self.proc / 'root' / 'sleep_count').read_text(), '1'
                )
                self.assertEqual(
                    (self.proc / 'root' / 'curl_count').read_text(), '1'
                )

    def test_f09_persistent_known_old_worker_aborts_after_retry_limit(self):
        self._new_case('worker-persistent')
        result = self.run_case('worker_persistent')
        self.assertNotEqual(result.returncode, 0, msg=result.stdout)
        self.assertNotIn('Update abgeschlossen', result.stdout)
        self.assertEqual(self._calls().count('fetch'), 1)
        self.assertEqual(self._calls().count('restart'), 1)
        self.assertEqual((self.proc / 'root' / 'sleep_count').read_text(), '9')
        self.assertEqual((self.proc / 'root' / 'curl_count').read_text(), '0')

    def test_f09_unknown_invalid_worker_and_missing_new_worker_abort(self):
        for case_name in (
            'worker_unknown_invalid', 'worker_no_new', 'worker_generation_unreadable'
        ):
            with self.subTest(case=case_name):
                self._new_case(case_name.replace('_', '-'))
                if case_name == 'worker_unknown_invalid':
                    self.write_process(103, children=[])
                result = self.run_case(case_name)
                self.assertNotEqual(result.returncode, 0, msg=result.stdout)
                self.assertNotIn('Update abgeschlossen', result.stdout)
                self.assertEqual(self._calls().count('fetch'), 1)
                self.assertEqual(self._calls().count('restart'), 1)
                self.assertEqual(
                    (self.proc / 'root' / 'sleep_count').read_text(), '9'
                )
                self.assertEqual(
                    (self.proc / 'root' / 'curl_count').read_text(), '0'
                )
