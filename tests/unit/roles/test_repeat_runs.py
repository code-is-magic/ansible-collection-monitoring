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

    def test_scrape_job_scratch_file_is_never_a_change(self):
        scratch = '/tmp/config-metrics-{{ config_metrics_owner }}-job.yml'
        touching = []
        for task in tasks_of('roles/config_metrics/tasks/scrape_job.yml'):
            args = task.get('ansible.builtin.copy') or task.get('ansible.builtin.file') or {}
            if scratch in (args.get('dest'), args.get('path')):
                touching.append(task)
        self.assertEqual(len(touching), 2)  # staged, then removed
        for task in touching:
            self.assertIs(task.get('changed_when'), False, task['name'])


if __name__ == '__main__':
    unittest.main()
