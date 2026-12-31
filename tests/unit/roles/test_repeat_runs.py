# SPDX-License-Identifier: GPL-3.0-or-later
"""Offline checks that a repeat run of a role has nothing of its own to report as a change."""
from pathlib import Path
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[3]


def tasks_of(relative_path):
    """Every task of a file, those inside block/rescue/always included."""
    def walk(tasks):
        for task in tasks:
            yield task
            for section in ('block', 'rescue', 'always'):
                yield from walk(task.get(section, []))
    return list(walk(yaml.safe_load((ROOT / relative_path).read_text())))


class RepeatRuns(unittest.TestCase):
    def test_homepage_config_belongs_to_the_container_user(self):
        # The container gives /app/config to PUID:PGID at start-up; another owner here is rewritten
        # by the next run, which restarts Homepage. The config can carry keys: never world-readable.
        includes = [task['vars'] for task in tasks_of('roles/service_homepage/tasks/main.yml')
                    if task.get('vars', {}).get('deployment_config_destination', '').endswith('/config')]
        self.assertEqual(len(includes), 1)
        self.assertEqual(includes[0]['deployment_config_file_owner'], '{{ homepage_puid }}')
        self.assertEqual(includes[0]['deployment_config_file_group'], '{{ homepage_pgid }}')
        self.assertEqual(includes[0]['deployment_config_file_mode'], '0640')

    def test_scrape_job_is_checked_without_reporting_a_change(self):
        # The candidate goes to the container on stdin: a host copy would hold its credential.
        tasks = tasks_of('roles/config_metrics/tasks/scrape_job.yml')
        written = [task['ansible.builtin.copy']['dest'] for task in tasks if 'ansible.builtin.copy' in task]
        self.assertEqual(written, ['{{ _cmj_path }}'])
        checks = [task for task in tasks if 'ansible.builtin.command' in task]
        self.assertEqual(len(checks), 1)
        self.assertIs(checks[0].get('changed_when'), False)
        self.assertIs(checks[0].get('no_log'), True)


if __name__ == '__main__':
    unittest.main()
