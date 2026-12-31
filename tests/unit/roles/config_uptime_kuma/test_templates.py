# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare rendered Liquid with an explicitly supplied source play, without storing it."""
import json
import os
import re
import unittest
from pathlib import Path

import yaml
from jinja2 import Environment, StrictUndefined

ROOT = Path(__file__).resolve().parents[4]
DEFAULTS = ROOT / 'roles/config_uptime_kuma/defaults/main.yml'


@unittest.skipUnless(os.environ.get('KUMA_SOURCE_PLAY'), 'KUMA_SOURCE_PLAY is not set')
class SourceTemplates(unittest.TestCase):
    def test_four_rendered_templates_match_source(self):
        source = yaml.safe_load(Path(os.environ['KUMA_SOURCE_PLAY']).read_text())[0]['vars']
        defaults = yaml.safe_load(DEFAULTS.read_text())
        env = Environment(undefined=StrictUndefined, keep_trailing_newline=True, trim_blocks=True)
        env.filters['to_json'] = lambda value: json.dumps(value, ensure_ascii=True)

        def render(value, context):
            return env.from_string(value).render(context)

        source_label = 'example source'
        expected_title = render(source['_kuma_title_tpl'], {'_kuma_source': source_label})
        expected_body = render(source['_kuma_body_tpl'], {'_kuma_source': source_label})
        expected_apprise = render(source['_kuma_webhook_body_tpl'], {
            '_kuma_title_tpl': expected_title, '_kuma_body_tpl': expected_body,
        })
        expected_am = render(source['_kuma_am_webhook_body_tpl'], {})
        labels_part = expected_am.split('"instance": {{ hostnameOrURL | json }}, ', 1)[1]
        labels_part = labels_part.split('}, "annotations":', 1)[0]
        label_pairs = re.findall(r'"([^"\\]+)": "([^"\\]*)"', labels_part)
        labels = dict(label_pairs)
        origin = labels.pop('alert_origin')
        summary = expected_am.split('"summary": ', 1)[1].split(', "description": ', 1)[0]
        description = expected_am.split(', "description": ', 1)[1].split('}, {% if heartbeatJSON', 1)[0]
        instruction = expected_body.split('\nTo investigate: ', 1)[1]
        context = {
            'config_uptime_kuma_source': source_label,
            'config_uptime_kuma_investigate': instruction,
            'config_uptime_kuma_extra_labels': labels,
            'config_uptime_kuma_alert_origin': origin,
            'config_uptime_kuma_alert_summary': summary,
            'config_uptime_kuma_alert_description': description,
        }
        for name, expected in (
            ('title', expected_title), ('body', expected_body),
            ('apprise', expected_apprise), ('alertmanager', expected_am),
        ):
            key = f'config_uptime_kuma_{name}_template'
            actual = render(defaults[key + '__default'], context)
            with self.subTest(template=name):
                self.assertTrue(actual == expected, f'{name} differs from the source')
            context[key] = actual
