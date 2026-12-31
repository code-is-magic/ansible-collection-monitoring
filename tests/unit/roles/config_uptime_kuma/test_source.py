# SPDX-License-Identifier: GPL-3.0-or-later
from __future__ import annotations
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[4] / 'roles/config_uptime_kuma/files'))
from push_token import select_push_monitor
from reconcile_kuma import build_monitor_kwargs, monitor_matches_live
KEYWORD = {'name': 'example-keyword', 'type': 'keyword',
           'url': 'https://example.com/api/v1/push/config', 'keyword': '"apns_enabled":true',
           'accepted_statuscodes': ['200-299'], 'interval': 300, 'max_retries': 3}


def kwargs(spec: dict) -> dict:
    return build_monitor_kwargs(spec, lambda t: t, [1])


def live_from(kw: dict) -> dict:
    return dict(kw)


class Keyword(unittest.TestCase):

    def test_a_keyword_monitor_carries_the_http_fields_and_the_keyword(self):
        kw = kwargs(KEYWORD)
        self.assertEqual(kw['type'], 'keyword')
        self.assertEqual(kw['url'], KEYWORD['url'])
        self.assertEqual(kw['accepted_statuscodes'], ['200-299'])
        self.assertEqual(kw['keyword'], '"apns_enabled":true')
        self.assertIs(kw['invertKeyword'], False)

    def test_a_converged_keyword_monitor_is_unchanged(self):
        kw = kwargs(KEYWORD)
        self.assertTrue(monitor_matches_live(KEYWORD, kw, live_from(kw)))

    def test_a_drifted_keyword_url_or_inversion_is_an_update(self):
        kw = kwargs(KEYWORD)
        for field, value in (('keyword', '"apns_enabled":false'), ('invertKeyword', True), ('url', 'https://example.com/elsewhere/'), ('maxredirects', 0)):
            with self.subTest(field=field):
                self.assertFalse(monitor_matches_live(KEYWORD, kw, live_from(kw) | {field: value}))

    def test_an_http_monitor_carries_no_keyword(self):
        spec = {k: v for k, v in KEYWORD.items() if k != 'keyword'} | {'type': 'http'}
        kw = kwargs(spec)
        self.assertNotIn('keyword', kw)
        self.assertTrue(monitor_matches_live(spec, kw, live_from(kw)))


PUSH = {'name': 'example-push', 'type': 'push', 'interval': 129600, 'retry_interval': 3600, 'max_retries': 0}


class Push(unittest.TestCase):

    def test_a_push_monitor_carries_its_window_and_no_token_or_target(self):
        kw = kwargs(PUSH)
        self.assertEqual(kw['type'], 'push')
        self.assertEqual(kw['interval'], 129600)
        self.assertEqual(kw['maxretries'], 0)
        for absent in ('pushToken', 'url', 'hostname', 'keyword'):
            self.assertNotIn(absent, kw)

    def test_a_converged_push_monitor_is_unchanged_whatever_its_token(self):
        kw = kwargs(PUSH)
        live = live_from(kw) | {'pushToken': 'live-token-never-compared'}
        self.assertTrue(monitor_matches_live(PUSH, kw, live))

    def test_near_miss_a_drifted_window_or_a_same_named_http_check_is_an_update(self):
        kw = kwargs(PUSH)
        for field, value in (('interval', 86400), ('maxretries', 1), ('type', 'http')):
            with self.subTest(field=field):
                self.assertFalse(monitor_matches_live(PUSH, kw, live_from(kw) | {field: value}))


class PushToken(unittest.TestCase):

    def test_the_push_monitor_yields_its_token(self):
        got = select_push_monitor([{'name': 'x', 'type': 'http'},
                                   {'name': 'example-push', 'type': 'push', 'id': 7,
                                    'interval': 129600, 'pushToken': 'abc'}], 'example-push')
        self.assertEqual((got['status'], got['id'], got['token']), ('ok', 7, 'abc'))

    def test_near_miss_absent_wrong_type_or_empty_token_yields_no_token(self):
        cases = (([], 'absent'),
                 ([{'name': 'example-push', 'type': 'http', 'pushToken': 'abc'}], 'not-push'),
                 ([{'name': 'example-push', 'type': 'push', 'pushToken': None}], 'no-token'),
                 ([{'name': 'example-push-old', 'type': 'push', 'pushToken': 'abc'}], 'absent'))
        for monitors, status in cases:
            with self.subTest(status=status):
                got = select_push_monitor(monitors, 'example-push')
                self.assertEqual(got['status'], status)
                self.assertIsNone(got['token'])


if __name__ == '__main__':
    unittest.main()
