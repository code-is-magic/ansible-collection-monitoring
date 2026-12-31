# SPDX-License-Identifier: GPL-3.0-or-later
"""File-backed subset of the Kuma client, without network access."""
import json
import os
import sys
from pathlib import Path


class UptimeKumaException(Exception):
    pass


class MonitorType(str):
    pass


class NotificationType(str):
    SMTP = 'smtp'


class UptimeKumaApi:
    def __init__(self, url):
        self.path = Path(os.environ['KUMA_FAKE_STATE'])
        self.state = json.loads(self.path.read_text())

    def _save(self):
        self.path.write_text(json.dumps(self.state, sort_keys=True))

    def _build_monitor_data(self, **kwargs):
        return kwargs

    def login(self, username, password):
        if any(password in item for item in sys.argv) or any(password in value for value in os.environ.values()):
            raise RuntimeError('fixture password was exposed in argv or environment')
        if os.environ.get('KUMA_FAKE_CASE') == 'login':
            raise RuntimeError(f'login rejected: {password}')

    def disconnect(self):
        pass

    def get_notifications(self):
        return self.state['notifications']

    def get_monitors(self):
        return self.state['monitors']

    def add_notification(self, **kwargs):
        entry = {'id': self.state['next_id'], **kwargs}
        self.state['next_id'] += 1
        self.state['notifications'].append(entry)
        self._save()
        return {'id': entry['id']}

    def edit_notification(self, ident, **kwargs):
        next(n for n in self.state['notifications'] if n['id'] == ident).update(kwargs)
        self._save()

    def test_notification(self, **kwargs):
        if kwargs['name'] == 'channel-bad':
            raise RuntimeError('delivery rejected')

    def add_monitor(self, **kwargs):
        entry = {'id': self.state['next_id'], **kwargs}
        self.state['next_id'] += 1
        self.state['monitors'].append(entry)
        self._save()
        return {'monitorID': entry['id']}

    def edit_monitor(self, ident, **kwargs):
        next(m for m in self.state['monitors'] if m['id'] == ident).update(kwargs)
        self._save()

    def delete_monitor(self, ident):
        self.state['monitors'] = [m for m in self.state['monitors'] if m['id'] != ident]
        self._save()

    def get_api_keys(self):
        return self.state.setdefault('api_keys', [])

    def add_api_key(self, name, expires, active):
        ident = self.state['next_id']
        self.state['next_id'] += 1
        self.state.setdefault('api_keys', []).append({'id': ident, 'name': name, 'expires': expires, 'active': active})
        self._save()
        return {'keyID': ident, 'key': f'uk{ident}_fixture-minted-key'}

    def delete_api_key(self, ident):
        self.state['api_keys'] = [k for k in self.state['api_keys'] if k['id'] != ident]
        self._save()
