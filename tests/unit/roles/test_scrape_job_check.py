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
    # RUN is the script with the container's /etc/prometheus moved to a scratch directory.
    'works': 'sh -c "$RUN"',
    'copy lost': 'cat > /dev/null; sh -c "$RUN" < /dev/null',
    'copy cut short': '{ head -c 40; cat > /dev/null; } | sh -c "$RUN"',
    'no container': 'echo "Error response from daemon: No such container: $3" >&2; exit 1',
}
DOCKER_SETUP = '''
export TMPDIR="$FAKE_STATE/scratch"
RUN=$(printf '%s' "$6" | sed "s#/etc/prometheus#$FAKE_STATE/etc#g")
'''
# Like the real one: a scrape_config_files entry that matches no file is accepted.
PROMTOOL = '''
touch "$FAKE_STATE/promtool-ran"
job=$(sed -n 's/^  - //p' "$3")
[ -e "$job" ] || exit 0
cp "$job" "$FAKE_STATE/seen.yml"
cp "$3" "$FAKE_STATE/main.yml"
cd "$(dirname "$job")" && cat beside.pem .hidden.pem ../secrets/above.pem > "$FAKE_STATE/neighbours"
if grep -q bogus_key "$job"; then
  echo "  line 3: field bogus_key not found in type config.ScrapeConfig" >&2
  echo "  parse \\"http://user:fixture-hunter2@[bad\\": missing ']' in host" >&2
  exit 1
fi
'''


@pytest.fixture
def run_role(tmp_path):
    bin_dir, scratch, jobs = (tmp_path / name for name in ('bin', 'scratch', 'jobs'))
    server = tmp_path / 'etc'
    for directory in (bin_dir, scratch, jobs, server / 'scrape_jobs', server / 'secrets'):
        directory.mkdir(parents=True)
    (server / 'prometheus.yml').write_text(
        'global:\n  scrape_interval: 15s\n\nscrape_config_files:\n  - /live/*.yml\n')
    (server / 'scrape_jobs' / 'candidate.yml').write_text('another owner')
    (server / 'scrape_jobs' / 'beside.pem').write_text('beside ')
    (server / 'scrape_jobs' / '.hidden.pem').write_text('hidden ')
    (server / 'secrets' / 'above.pem').write_text('above')

    def run(docker, job, *args):
        for name, body in (('docker', DOCKER_SETUP + DOCKER[docker]), ('promtool', PROMTOOL)):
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
        assert (server / 'scrape_jobs' / 'candidate.yml').read_text() == 'another owner'
        return done.returncode, ' '.join(output.split())

    return run


def test_invalid_job_is_refused(run_role, tmp_path):
    code, output = run_role('works', {'bogus_key': 1})
    assert code != 0
    assert 'promtool rejected the scrape job' in output
    assert 'field bogus_key not found in type config.ScrapeConfig' in output
    assert SECRET in (tmp_path / 'seen.yml').read_text()  # promtool read the real candidate


def test_valid_job_is_judged_as_the_server_would(run_role, tmp_path):
    # A preview: installing needs root, which owns the job file.
    output = run_role('works', {}, '--check')[1]
    assert 'promtool accepted the scrape job' in output
    assert SECRET in (tmp_path / 'seen.yml').read_text()
    config = (tmp_path / 'main.yml').read_text()
    assert 'scrape_interval: 15s' in config
    assert '/live/' not in config  # only the candidate is judged, not the installed jobs
    assert (tmp_path / 'neighbours').read_text() == 'beside hidden above'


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
