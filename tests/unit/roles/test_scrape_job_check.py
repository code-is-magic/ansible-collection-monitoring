# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs config_metrics' scrape_job entrypoint against a fake docker and promtool.

The fake docker runs the role's own check script in a local shell. Every case stops at the promtool
gate or runs under --check, so nothing is installed and no Prometheus is needed.
"""
from pathlib import Path
import json
import os
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[3]
SECRET = 'fixture-hunter2'  # secret-scan:allow - made up, so the tests can look for it in the output

DOCKER = {
    # docker exec -i <container> sh -c <script>. Input is always read to its end: Ansible stops on a
    # broken pipe, and would leave before the script has cleaned up.
    'works': 'shift 3; exec "$@"',
    'copy lost': 'shift 3; cat > /dev/null; exec "$@" < /dev/null',
    'copy cut short': 'shift 3; { head -c 40; cat > /dev/null; } | "$@"',
    'no container': 'echo "Error response from daemon: No such container: $3" >&2; exit 1',
}
# Like the real one: a scrape_config_files entry that matches no file is accepted.
PROMTOOL = '''
touch "$FAKE_STATE/promtool-ran"
job=$(sed -n 's/^  - //p' "$3")
[ -e "$job" ] || exit 0
cp "$job" "$FAKE_STATE/seen.yml"
if grep -q bogus_key "$job"; then
  echo "  line 3: field bogus_key not found in type config.ScrapeConfig" >&2
  echo "  parse \\"http://user:fixture-hunter2@[bad\\": missing ']' in host" >&2
  exit 1
fi
'''


@pytest.fixture
def run_role(tmp_path):
    bin_dir, scratch, jobs = (tmp_path / name for name in ('bin', 'scratch', 'jobs'))
    for directory in (bin_dir, scratch, jobs):
        directory.mkdir()

    def run(docker, job, *args):
        for name, body in (('docker', 'export TMPDIR="$FAKE_STATE/scratch"\n' + DOCKER[docker]), ('promtool', PROMTOOL)):
            (bin_dir / name).write_text('#!/bin/sh\n' + body + '\n')
            (bin_dir / name).chmod(0o755)
        play = [{
            'hosts': 'localhost', 'connection': 'local', 'gather_facts': False,
            'vars': {'ansible_python_interpreter': sys.executable},
            'tasks': [{
                'ansible.builtin.include_role': {'name': 'config_metrics', 'tasks_from': 'scrape_job'},
                'vars': {
                    'config_metrics_owner': 'unit',
                    'config_metrics_job': dict(job, job_name='unit'),
                    'config_metrics_job_secret': SECRET,
                    'config_metrics_job_dir': str(jobs),
                },
            }],
        }]
        (tmp_path / 'play.yml').write_text(json.dumps(play))
        env = dict(
            os.environ, PATH='%s:%s' % (bin_dir, os.environ['PATH']), FAKE_STATE=str(tmp_path),
            HOME=str(tmp_path), ANSIBLE_ROLES_PATH=str(ROOT / 'roles'),
            ANSIBLE_LOCAL_TEMP=str(tmp_path / 'local'), ANSIBLE_REMOTE_TEMP=str(tmp_path / 'remote'),
            ANSIBLE_NOCOLOR='1',
        )
        done = subprocess.run(
            [sys.executable, '-m', 'ansible.cli.playbook', '-vvv', '-i', 'localhost,', *args, 'play.yml'],
            cwd=tmp_path, env=env, capture_output=True, text=True, check=False,
        )
        output = done.stdout + done.stderr
        # Whatever the outcome: nothing installed, no candidate left behind, no credential shown.
        assert list(jobs.iterdir()) == [], output
        assert list(scratch.iterdir()) == [], output
        assert SECRET not in output
        return done.returncode, ' '.join(output.split())

    return run


def test_invalid_job_is_refused(run_role, tmp_path):
    code, output = run_role('works', {'bogus_key': 1})
    assert code != 0
    assert 'promtool rejected the scrape job' in output
    assert 'field bogus_key not found in type config.ScrapeConfig' in output
    assert SECRET in (tmp_path / 'seen.yml').read_text()  # promtool read the real candidate


@pytest.mark.parametrize('docker', ['copy lost', 'copy cut short', 'no container'])
def test_candidate_that_does_not_arrive_fails(run_role, tmp_path, docker):
    code, output = run_role(docker, {})
    assert code != 0
    assert 'did not reach container' in output
    assert not (tmp_path / 'promtool-ran').exists()


def test_preview_refuses_an_invalid_job(run_role):
    code, output = run_role('works', {'bogus_key': 1}, '--check')
    assert code != 0
    assert 'promtool rejected the scrape job' in output


def test_preview_without_a_container_says_not_validated(run_role):
    # The rest of a preview needs root (it owns the job file), so only the message is judged.
    output = run_role('no container', {}, '--check')[1]
    assert 'was NOT validated' in output
    assert 'promtool accepted' not in output
