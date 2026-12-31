# SPDX-License-Identifier: GPL-3.0-or-later
"""Offline regression checks for the account and alert delivery entrypoints."""
from pathlib import Path
import ast
import unittest

ROOT = Path(__file__).resolve().parents[3]


class DeliveryContracts(unittest.TestCase):
    def test_account_spec_has_explicit_defaults_and_required_secret(self):
        source = (ROOT / 'roles/config_grafana_service_account/meta/argument_specs.py').read_text()
        tree = ast.parse(source)
        options = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.Dict):
                for key, value in zip(node.keys, node.values):
                    if isinstance(key, ast.Constant) and str(key.value).startswith('grafana_service_account_'):
                        options[key.value] = {item.arg: ast.literal_eval(item.value) for item in value.keywords}
        password = options.pop('grafana_service_account_admin_password')
        self.assertTrue(password['required'])
        self.assertTrue(password['no_log'])
        self.assertNotIn('default', password)
        self.assertEqual(options['grafana_service_account_role']['default'], 'Viewer')
        self.assertTrue(all('default' in option for option in options.values()))
        defaults = (ROOT / 'roles/config_grafana_service_account/defaults/main.yml').read_text()
        for name in options:
            self.assertIn(name + '__default:', defaults)
        self.assertNotIn('grafana_service_account_admin_password', defaults)

    def test_account_check_mode_never_enters_write_blocks(self):
        tasks = (ROOT / 'roles/config_grafana_service_account/tasks/main.yml').read_text()
        self.assertIn('_grafana_sa_replace and not ansible_check_mode', tasks)
        self.assertIn('when: not ansible_check_mode\n  block:', tasks)
        self.assertIn('status_code: [401]', tasks)
        self.assertIn('status_code: [401, 403]', tasks)
        self.assertIn('secrets_manager_action: list', tasks)
        self.assertIn('rescue:', tasks)
        self.assertLess(tasks.index('Authenticate the stored replacement'), tasks.index('Revoke other account tokens'))

    def test_proof_has_cleanup_and_two_sided_inhibition(self):
        tasks = (ROOT / 'roles/service_alert_manager/tasks/prove_delivery.yml').read_text()
        self.assertIn('when: not ansible_check_mode', tasks)
        self.assertIn('      always:', tasks)
        self.assertIn("[alertmanager_proof_child].state == 'suppressed'", tasks)
        self.assertIn("[alertmanager_proof_other_child].state == 'active'", tasks)
        self.assertIn('(_sent1[0] | float) - (_sent0 | first | default(0) | float) >= 2', tasks)
        self.assertIn("'endsAt': _resolve_at", tasks)

    def test_proof_is_not_in_normal_role(self):
        main = (ROOT / 'roles/service_alert_manager/tasks/main.yml').read_text()
        self.assertNotIn('prove_delivery', main)


class FixtureBehavior(unittest.TestCase):
    @staticmethod
    def handler(relative_path):
        import json
        from datetime import datetime, timezone
        from http.server import BaseHTTPRequestHandler
        from urllib.parse import urlsplit

        tree = ast.parse((ROOT / relative_path).read_text())
        cls = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == 'Handler')
        namespace = {'json': json, 'datetime': datetime, 'timezone': timezone,
                     'BaseHTTPRequestHandler': BaseHTTPRequestHandler, 'urlsplit': urlsplit}
        exec(compile(ast.Module(body=[cls], type_ignores=[]), relative_path, 'exec'), namespace)
        return namespace['Handler']

    @staticmethod
    def post(handler, path, body):
        import io
        import json

        request = handler.__new__(handler)
        payload = json.dumps(body).encode()
        request.path = path
        request.headers = {'Content-Length': str(len(payload))}
        request.rfile = io.BytesIO(payload)
        request.reply = lambda code, result: (code, result)
        return request.do_POST()

    def test_grafana_rejects_duplicate_token_names(self):
        handler = self.handler('roles/config_grafana_service_account/molecule/default/fake_grafana.py')
        self.assertEqual(self.post(handler, '/api/serviceaccounts/1/tokens', {'name': 'example'})[0], 200)
        self.assertEqual(self.post(handler, '/api/serviceaccounts/1/tokens', {'name': 'example'})[0], 409)
        self.assertEqual(len(handler.tokens), 1)

    def test_alertmanager_resolution_requires_current_or_past_end(self):
        from datetime import datetime, timedelta, timezone

        handler = self.handler('roles/service_alert_manager/molecule/default/fake_alertmanager.py')
        now = datetime.now(timezone.utc)

        def stamp(value):
            return value.isoformat().replace('+00:00', 'Z')

        initial = [{'labels': {'id': str(i)}, 'endsAt': stamp(now + timedelta(hours=2))} for i in range(3)]
        self.post(handler, '/api/v2/alerts', initial)
        future = [dict(alert, endsAt=stamp(now + timedelta(hours=1))) for alert in initial]
        self.post(handler, '/api/v2/alerts', future)
        self.assertFalse(handler.resolved)
        past = [dict(alert, endsAt=stamp(now - timedelta(seconds=1))) for alert in initial]
        self.post(handler, '/api/v2/alerts', past)
        self.assertTrue(handler.resolved)


if __name__ == '__main__':
    unittest.main()
