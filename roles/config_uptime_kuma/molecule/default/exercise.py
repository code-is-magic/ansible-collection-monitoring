# SPDX-License-Identifier: GPL-3.0-or-later
"""Run independent playbooks and assert their reports and fake server state."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys

scenario = Path(__file__).resolve().parent
work = Path(sys.argv[1])
work.mkdir(parents=True, exist_ok=True)
state = work / 'state.json'
store = work / 'stored-key'
state.write_text(json.dumps({'next_id': 1, 'notifications': [], 'monitors': []}))
password = 'fixture-password-to-redact'
env = os.environ.copy()
env.update({'KUMA_FAKE_STATE': str(state), 'PYTHONPATH': str(scenario), 'PYTHONDONTWRITEBYTECODE': '1',
            'KUMA_FAKE_STORE': str(store),
            'ANSIBLE_COLLECTIONS_PATH': os.pathsep.join(
                [str(scenario / 'collections'), os.environ.get('ANSIBLE_COLLECTIONS_PATH', '')])})
results = {}


def run(case, check=False, playbook='case.yml'):
    env['KUMA_FAKE_CASE'] = case
    # -vvv: no credential may reach the output however verbose the run is.
    args = ['ansible-playbook', '-vvv', '-i', 'localhost,', '-c', 'local',
            str(scenario / playbook), '-e', f'case={case}']
    if check:
        args.append('--check')
    proc = subprocess.run(args, env=env, capture_output=True, text=True, check=False)
    output = proc.stdout + proc.stderr
    if password in output:
        raise AssertionError('playbook output exposed the fixture password')
    if 'fixture-minted-key' in output:
        raise AssertionError('playbook output exposed the minted key')
    recap = re.findall(r'^localhost\s*:.*$', output, re.MULTILINE)
    if not recap:
        raise AssertionError(f'{case}: missing play recap; exit {proc.returncode}')
    return proc.returncode, output, recap[-1]


def require(condition, message):
    if not condition:
        raise AssertionError(message)


before = state.read_bytes()
rc, out, recap = run('check', check=True)
require(rc == 0, 'check mode failed')
for name in ('channel-good', 'monitor-one', 'monitor-two'):
    require(f'{name}: created' in out, f'check mode did not report {name}: created')
require(state.read_bytes() == before, 'check mode changed state bytes')
results['check'] = recap
rc, out, recap = run('create')
require(rc == 0, 'creation failed')
for name in ('channel-good', 'monitor-one', 'monitor-two'):
    require(f'{name}: created' in out, f'creation did not report {name}')
created = json.loads(state.read_text())
require(len(created['notifications']) == 2 and len(created['monitors']) == 2,
        'creation did not persist all objects')
results['create'] = recap
mail, hook = created['notifications']
require(mail['customSubject'] == 'kept' and 'heartbeatJSON' in mail['customBody'], 'the email message was not applied')
require('"alertname"' in hook['webhookCustomBody'], 'the Alertmanager message was not applied')
require('message' not in mail and 'message' not in hook, 'the role option reached Kuma')
before = state.read_bytes()
rc, out, recap = run('repeat')
require(rc == 0 and re.search(r'changed=0\b', recap), 'repeat was not unchanged')
require(re.search(r'unchanged[^\n]*4', out), 'repeat did not report four unchanged objects')
require(state.read_bytes() == before, 'repeat changed state bytes')
results['repeat'] = recap
live = json.loads(state.read_text())
next(m for m in live['monitors'] if m['name'] == 'monitor-one')['interval'] = 999
state.write_text(json.dumps(live, sort_keys=True))
rc, out, recap = run('drift')
require(rc == 0, 'drift run failed')
require('monitor-one: updated' in out and 'monitor-two: deleted' in out,
        'drift actions were not reported')
live = json.loads(state.read_text())
require(len(live['monitors']) == 1 and live['monitors'][0]['name'] == 'monitor-one'
        and live['monitors'][0]['interval'] == 60, 'drift was not repaired')
results['drift'] = recap
before = state.read_bytes()
rc, out, recap = run('message')
require(rc != 0 and 'must be email, apprise or alertmanager' in out and state.read_bytes() == before,
        'an unknown message was accepted')
results['message'] = recap
for case in ('header', 'header-null'):
    rc, out, recap = run(case)
    require(rc != 0 and 'no request header is empty' in out and state.read_bytes() == before, 'an empty header was accepted')
    results[case] = recap
rc, out, recap = run('login')
require(rc != 0 and 'login' in out and 'login rejected' in out and '[REDACTED]' in out,
        'login failure did not report a redacted reason')
require(state.read_bytes() == before, 'failed login changed state')
results['login'] = recap
rc, out, recap = run('channels')
require(rc != 0 and 'channel-bad: failed' in out and 'channel-good: sent' in out
        and "test notification 'channel-bad'" in out and 'delivery rejected' in out,
        'channel failure did not report both test results and the failing channel')
results['channels'] = recap


def live_keys():
    return json.loads(state.read_text()).get('api_keys', [])


before = state.read_bytes()
rc, out, recap = run('key-check', check=True, playbook='key_case.yml')
require(rc == 0 and 'would be created' in out, 'check mode did not report the key')
require(state.read_bytes() == before and not store.exists(), 'check mode minted or stored a key')
results['key-check'] = recap
rc, out, recap = run('key-store-fails', playbook='key_case.yml')
require(rc != 0 and 'the newly minted key was deleted' in out, 'a failed store was not reported')
require(json.loads(state.read_text())['next_id'] > json.loads(before)['next_id'], 'the failing case never minted a key')
require(live_keys() == [] and not store.exists(), 'a failed store left a key behind')
results['key-store-fails'] = recap
store.write_text('')
rc, out, recap = run('key-store-empty', playbook='key_case.yml')
require(rc != 0 and 'the newly minted key was deleted' in out, 'an empty existing item was not noticed')
require(live_keys() == [] and store.read_text() == '', 'an empty existing item left a key behind')
results['key-store-empty'] = recap
store.unlink()
rc, out, recap = run('key-read-fails', playbook='key_case.yml')
require(rc != 0 and 'so it was kept' in out, 'an unconfirmed key was not reported')
require(len(live_keys()) == 1 and store.read_text() == f"uk{live_keys()[0]['id']}_fixture-minted-key",
        'a stored key was deleted because it could not be read back')
results['key-read-fails'] = recap
before = state.read_bytes()
rc, out, recap = run('key-after-read-fails', playbook='key_case.yml')
require(rc == 0 and state.read_bytes() == before, 'the next run did not accept the stored key')
results['key-after-read-fails'] = recap
store.unlink()
live = json.loads(state.read_text())
live['api_keys'] = []
state.write_text(json.dumps(live, sort_keys=True))
rc, out, recap = run('key-create', playbook='key_case.yml')
require(rc == 0 and len(live_keys()) == 1, 'the key was not minted after an earlier failure')
require(store.read_text() == f"uk{live_keys()[0]['id']}_fixture-minted-key", 'the stored key is not the live key')
results['key-create'] = recap
before = state.read_bytes()
rc, out, recap = run('key-repeat', playbook='key_case.yml')
require(rc == 0 and re.search(r'changed=0\b', recap) and state.read_bytes() == before, 'repeat changed the key')
results['key-repeat'] = recap
live = json.loads(state.read_text())
live['api_keys'] = []
state.write_text(json.dumps(live, sort_keys=True))
rc, out, recap = run('key-lost', playbook='key_case.yml')
require(rc != 0 and 'a stored key exists but Kuma has no active key' in out, 'a dead stored key was accepted')
require(live_keys() == [], 'a dead stored key was silently replaced')
results['key-lost'] = recap
store.unlink()
(work / 'results.json').write_text(json.dumps(results, indent=2))
