# SPDX-License-Identifier: GPL-3.0-or-later
import contextlib
import io
import json
import os
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / 'roles/config_uptime_kuma/files'))
import reconcile_kuma  # noqa: E402 — import the role's standalone script.
import api_key  # noqa: E402 — import the role's standalone script.


class FakeApi:
    calls = []
    notifications = []
    monitors = []
    keys = []

    def __init__(self, url):
        pass

    def login(self, username, password):
        pass

    def disconnect(self):
        pass

    def get_notifications(self):
        return self.notifications

    def get_monitors(self):
        return self.monitors

    def get_api_keys(self):
        return self.keys

    def _build_monitor_data(self, **kwargs):
        return kwargs

    def __getattr__(self, name):
        if name.startswith(('add_', 'edit_', 'delete_', 'test_')):
            def mutation(*args, **kwargs):
                self.calls.append(name)
                return {'id': 3, 'monitorID': 4}
            return mutation
        raise AttributeError(name)


class Enum:
    SMTP = 'smtp'

    def __new__(cls, value):
        return value


def input_from_env(env):
    data = {'url': env['KUMA_URL'], 'username': env['KUMA_USERNAME'], 'password': env['KUMA_PASSWORD']}
    if 'KUMA_API_KEY_NAME' in env:
        data.update(name=env['KUMA_API_KEY_NAME'], action=env.get('KUMA_API_KEY_ACTION', 'status'))
    else:
        data.update(notifications=json.loads(env['KUMA_NOTIFICATIONS_JSON']), monitors=json.loads(env['KUMA_MONITORS_JSON']),
                    check=env.get('KUMA_CHECK') == '1', test_notifications=env.get('KUMA_TEST_NOTIFICATIONS') == '1')
    return patch('sys.stdin', io.StringIO(json.dumps(data)))


class OfflineCheck(unittest.TestCase):
    def setUp(self):
        FakeApi.calls = []
        FakeApi.keys = []
        FakeApi.notifications = []
        FakeApi.monitors = [{'id': 7, 'name': 'old', 'type': 'push'}]
        module = types.ModuleType('uptime_kuma_api')
        module.UptimeKumaApi = FakeApi
        module.UptimeKumaException = RuntimeError
        module.MonitorType = Enum
        module.NotificationType = Enum
        providers = types.ModuleType('uptime_kuma_api.notification_providers')
        providers.notification_provider_options = {'smtp': {}}
        self.modules = patch.dict(sys.modules, {'uptime_kuma_api': module,
                                               'uptime_kuma_api.notification_providers': providers})
        self.modules.start()
        self.addCleanup(self.modules.stop)

    def test_check_predicts_create_and_delete_without_mutation_or_test(self):
        env = {'KUMA_URL': 'https://example.com', 'KUMA_USERNAME': 'admin',
               'KUMA_PASSWORD': 'dummy', 'KUMA_CHECK': '1', 'KUMA_TEST_NOTIFICATIONS': '1',
               'KUMA_NOTIFICATIONS_JSON': json.dumps([{'name': 'channel', 'type': 'smtp', 'is_default': True}]),
               'KUMA_MONITORS_JSON': json.dumps([{'name': 'new', 'type': 'push'}, {'name': 'old', 'state': 'absent'}])}
        output = io.StringIO()
        with input_from_env(env), contextlib.redirect_stdout(output):
            reconcile_kuma.main()
        result = json.loads(output.getvalue())
        self.assertEqual([x['action'] for x in result['notifications']], ['created'])
        self.assertEqual([x['action'] for x in result['monitors']], ['created', 'deleted'])
        self.assertEqual(FakeApi.calls, [])

    def test_login_error_is_diagnostic_and_redacted(self):
        env = {'KUMA_URL': 'https://example.com', 'KUMA_USERNAME': 'admin',
               'KUMA_PASSWORD': 'password-secret', 'KUMA_CHECK': '0',
               'KUMA_NOTIFICATIONS_JSON': '[]', 'KUMA_MONITORS_JSON': '[]'}
        output = io.StringIO()
        with input_from_env(env), contextlib.redirect_stdout(output):
            with patch.object(FakeApi, 'login', side_effect=RuntimeError('password-secret rejected')):
                reconcile_kuma.main()
        error = json.loads(output.getvalue())['errors'][0]
        self.assertIn('login', error)
        self.assertIn('RuntimeError', error)
        self.assertIn('[REDACTED]', error)
        self.assertNotIn('password-secret', error)

    def test_notification_tests_continue_and_redact_config(self):
        env = {'KUMA_URL': 'https://example.com', 'KUMA_USERNAME': 'admin',
               'KUMA_PASSWORD': 'password-secret', 'KUMA_CHECK': '0',
               'KUMA_TEST_NOTIFICATIONS': '1',
               'KUMA_NOTIFICATIONS_JSON': json.dumps([
                   {'name': 'bad', 'type': 'smtp', 'config': {'smtpPassword': 'channel-secret'}},
                   {'name': 'good', 'type': 'smtp'}]), 'KUMA_MONITORS_JSON': '[]'}
        def test_channel(self, **kwargs):
            if kwargs['name'] == 'bad':
                raise RuntimeError('channel-secret rejected')
        output = io.StringIO()
        with input_from_env(env), contextlib.redirect_stdout(output):
            with patch.object(FakeApi, 'test_notification', test_channel, create=True):
                reconcile_kuma.main()
        result = json.loads(output.getvalue())
        self.assertEqual([item['test'] for item in result['notifications']], ['failed', 'sent'])
        self.assertIn('bad', result['errors'][0])
        self.assertIn('RuntimeError', result['errors'][0])
        self.assertNotIn('channel-secret', output.getvalue())

    def test_mint_refuses_active_key(self):
        FakeApi.keys = [{'name': 'metrics', 'active': True}]
        env = {'KUMA_URL': 'https://example.com', 'KUMA_USERNAME': 'admin',
               'KUMA_PASSWORD': 'dummy', 'KUMA_API_KEY_NAME': 'metrics', 'KUMA_API_KEY_ACTION': 'mint'}
        with input_from_env(env), contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                api_key.main()
        self.assertEqual(FakeApi.calls, [])

    def test_redacts_only_secret_fields_and_keeps_item_names(self):
        env = {'KUMA_URL': 'https://example.com', 'KUMA_USERNAME': 'admin',
               'KUMA_PASSWORD': 'password-secret', 'KUMA_CHECK': '0',
               'KUMA_TEST_NOTIFICATIONS': '1',
               'KUMA_NOTIFICATIONS_JSON': json.dumps([{
                   'name': 'custom channel', 'type': 'smtp',
                   'config': {'smtpPassword': 'channel-secret', 'mode': 'custom'},
               }]),
               'KUMA_MONITORS_JSON': json.dumps([{
                   'name': 'custom channel-secret', 'type': 'http', 'url': 'https://example.com',
                   'headers': {'Authorization': 'header-secret'},
               }])}

        def test_channel(self, **kwargs):
            raise RuntimeError('custom channel-secret header-secret password-secret')

        output = io.StringIO()
        with input_from_env(env), contextlib.redirect_stdout(output):
            with patch.object(FakeApi, 'test_notification', test_channel, create=True):
                reconcile_kuma.main()
        result = json.loads(output.getvalue())
        self.assertEqual(result['notifications'][0]['name'], 'custom channel')
        self.assertEqual(result['monitors'][0]['name'], 'custom channel-secret')
        self.assertIn('custom', result['errors'][0])
        self.assertNotIn('channel-secret', result['errors'][0])
        self.assertNotIn('header-secret', result['errors'][0])
        self.assertNotIn('password-secret', result['errors'][0])

    def test_missing_required_fields_names_monitor(self):
        env = {'KUMA_URL': 'https://example.com', 'KUMA_USERNAME': 'admin',
               'KUMA_PASSWORD': 'dummy', 'KUMA_NOTIFICATIONS_JSON': '[]',
               'KUMA_MONITORS_JSON': json.dumps([{'name': 'example', 'type': 'http'}])}
        output = io.StringIO()
        with input_from_env(env), contextlib.redirect_stdout(output):
            reconcile_kuma.main()
        self.assertIn("Monitor 'example' is missing required fields: url", output.getvalue())

class Preflight(OfflineCheck):
    def run_reconcile(self, notifications, monitors, check=False):
        data = {'url': 'https://example.com', 'username': 'admin', 'password': 'dummy',
                'notifications': notifications, 'monitors': monitors, 'check': check}
        output = io.StringIO()
        error = io.StringIO()
        with patch('sys.stdin', io.StringIO(json.dumps(data))), contextlib.redirect_stdout(output), contextlib.redirect_stderr(error):
            try:
                reconcile_kuma.main()
            except SystemExit:
                pass
        return output.getvalue() + error.getvalue()

    def test_reserved_channel_config_keys_fail_before_mutation(self):
        for key in ('name', 'type', 'isDefault', 'applyExisting'):
            with self.subTest(key=key):
                result = self.run_reconcile([{'name': 'channel', 'type': 'smtp', 'config': {key: 'x'}}], [])
                self.assertIn('channel', result)
                self.assertIn(key, result)
                self.assertEqual(FakeApi.calls, [])

    def test_duplicates_are_checked_before_mutation(self):
        for kind in ('monitor', 'notification', 'reference'):
            with self.subTest(kind=kind):
                FakeApi.monitors = [{'id': 1, 'name': 'target'}, {'id': 2, 'name': 'target'}] if kind == 'monitor' else []
                FakeApi.notifications = [{'id': 1, 'name': 'target'}, {'id': 2, 'name': 'target'}] if kind != 'monitor' else []
                notifications = [{'name': 'target' if kind == 'notification' else 'new', 'type': 'smtp'}]
                monitors = [{'name': 'target', 'type': 'push'}] if kind == 'monitor' else [
                    {'name': 'new-monitor', 'type': 'push', 'notification_names': ['target'] if kind == 'reference' else []}]
                result = self.run_reconcile(notifications, monitors)
                self.assertIn('duplicate live', result)
                self.assertIn('target', result)
                self.assertEqual(FakeApi.calls, [])

    def test_unmanaged_duplicates_are_ignored(self):
        FakeApi.notifications = [{'id': 1, 'name': 'other'}, {'id': 2, 'name': 'other'}]
        FakeApi.monitors = [{'id': 3, 'name': 'other'}, {'id': 4, 'name': 'other'}]
        result = json.loads(self.run_reconcile([], [], check=True))
        self.assertEqual(result['errors'], [])

    def test_missing_reference_and_invalid_later_monitor_do_not_mutate(self):
        for monitor in ({'name': 'bad', 'type': 'push', 'notification_names': ['missing']},
                        {'name': 'bad', 'type': 'port', 'hostname': 'example.com', 'port': 'invalid'}):
            with self.subTest(monitor=monitor):
                self.run_reconcile([{'name': 'new', 'type': 'smtp'}], [monitor])
                self.assertEqual(FakeApi.calls, [])

    def test_live_notification_type_drift_updates(self):
        FakeApi.notifications = [{'id': 1, 'name': 'channel', 'type': 'webhook', 'isDefault': False}]
        FakeApi.monitors = []
        result = json.loads(self.run_reconcile([{'name': 'channel', 'type': 'smtp'}], []))
        self.assertEqual(result['notifications'][0]['action'], 'updated')
        self.assertEqual(FakeApi.calls, ['edit_notification'])

    def test_stored_key_without_active_key_fails(self):
        for keys in ([], [{'name': 'metrics', 'active': False}]):
            with self.subTest(keys=keys):
                FakeApi.keys = keys
                data = {'url': 'https://example.com', 'username': 'admin', 'password': 'dummy',
                        'name': 'metrics', 'stored': True, 'action': 'status'}
                error = io.StringIO()
                with patch('sys.stdin', io.StringIO(json.dumps(data))), contextlib.redirect_stderr(error):
                    with self.assertRaises(SystemExit):
                        api_key.main()
                self.assertIn('stored key', error.getvalue())
                self.assertIn('no active key', error.getvalue())
                self.assertEqual(FakeApi.calls, [])

    def test_delete_action_uses_minted_id(self):
        data = {'url': 'https://example.com', 'username': 'admin', 'password': 'dummy',
                'name': 'metrics', 'action': 'delete', 'id': 37}
        with patch('sys.stdin', io.StringIO(json.dumps(data))), contextlib.redirect_stdout(io.StringIO()):
            with patch.object(FakeApi, 'delete_api_key', create=True) as delete:
                api_key.main()
        delete.assert_called_once_with(37)

    def test_invalid_minted_key_is_deleted(self):
        data = {'url': 'https://example.com', 'username': 'admin', 'password': 'dummy',
                'name': 'metrics', 'action': 'mint'}
        with patch('sys.stdin', io.StringIO(json.dumps(data))), contextlib.redirect_stderr(io.StringIO()):
            with patch.object(FakeApi, 'add_api_key', return_value={'keyID': 37, 'key': 'invalid'}, create=True):
                with patch.object(FakeApi, 'delete_api_key', create=True) as delete:
                    with self.assertRaises(SystemExit):
                        api_key.main()
        delete.assert_called_once_with(37)
