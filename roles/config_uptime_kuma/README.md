# config_uptime_kuma

Reconcile one Uptime Kuma instance per invocation. Install `uptime-kuma-api` in the target Python,
or set `config_uptime_kuma_manage_venv: true` to install it in a dedicated virtual environment.
The interpreter, the instance and any network access are on the target of the role. A check-mode
run logs in and compares live state without sending tests or changing Kuma. It needs an already
working interpreter and client, including the virtual environment if selected.

Supply `config_uptime_kuma_url`, `config_uptime_kuma_username`, and
`config_uptime_kuma_password` (no defaults). Use an encrypted secret source for the password.
`config_uptime_kuma_notifications` and `config_uptime_kuma_monitors` default to `[]`.
`config_uptime_kuma_monitor_defaults` defaults to `{}` and is merged under each monitor's fields;
for example `interval: 60`, `max_retries: 3`, and `accepted_statuscodes: ["200-299"]`.
`config_uptime_kuma_python` defaults to `python3`, `config_uptime_kuma_manage_venv` to `false`,
`config_uptime_kuma_venv` to `/opt/kuma-reconcile-venv`, and
`config_uptime_kuma_test_notifications` to `false`.

Notifications have `name`, `type` (`apprise`, `webhook`, or `smtp`), optional `is_default`, and
`config` containing Kuma API fields; `name`, `type`, `isDefault`, and `applyExisting` are reserved and rejected in `config`. Monitors have `name`, `type` (`http`, `keyword`, `ping`,
`dns`, `port`, or `push`), type-specific fields, and optional `notification_names`. An absent
monitor has `state: absent`. Names match existing objects exactly; other objects are untouched. Duplicate live names used by this run are rejected before changes, as are invalid definitions and missing notification references.
Notification secrets cannot be compared reliably on read-back and are not rotated automatically.
DNS monitors require `dns_resolve_server` on each monitor or in `config_uptime_kuma_monitor_defaults` (there is no implicit resolver). Push monitor tokens are retained on updates. The bundled `files/push_token.py` reads a push token;
it reads one JSON document from stdin with `url`, `username`, `password`, and `name`. Its output is sensitive and any calling Ansible task must use `no_log: true`.

A notification's optional `message` puts one of the role's Liquid messages in its `config`. A field that
`config` already sets wins.

- `email`: `customSubject` and `customBody`, for `smtp`.
- `apprise`: `webhookCustomBody`, for a `webhook` to Apprise.
- `alertmanager`: `webhookCustomBody`, for a `webhook` to Alertmanager's `/api/v2/alerts`.

A `webhook` also needs `webhookContentType: custom` in its `config` for that. Do not name the
`config_uptime_kuma_*_template` options inside `config`: they do not exist yet when Ansible checks the
role's options. `config_uptime_kuma_source` defaults to `Uptime Kuma`;
`config_uptime_kuma_investigate` defaults to an empty string and, when set, adds an instruction.
The templates themselves are options too and can be replaced. Alertmanager customization options are:

- `config_uptime_kuma_extra_labels` (default `{}`): additional static label names and values.
- `config_uptime_kuma_alert_origin` (default `""`): origin text; empty uses `Uptime Kuma, `
  followed by `config_uptime_kuma_source`.
- `config_uptime_kuma_alert_summary` (default is the existing Liquid summary expression) and
  `config_uptime_kuma_alert_description` (default is the Liquid expression `{{ msg | json }}`):
  complete Liquid expressions producing JSON values. Wrap Liquid in Jinja `{% raw %}` and
  `{% endraw %}` tags when supplying these values in Ansible.

The Alertmanager body uses its v2 alerts format and gives firing
alerts a seven-day expiry, test alerts two minutes, and resolves other states immediately.

```yaml
- name: Reconcile a Kuma instance
  ansible.builtin.include_role:
    name: richard_lynch.monitoring.config_uptime_kuma
  vars:
    config_uptime_kuma_url: https://kuma.example.com
    config_uptime_kuma_username: admin
    config_uptime_kuma_password: "{{ vault_kuma_password }}"
    config_uptime_kuma_monitor_defaults:
      interval: 60
      max_retries: 3
      accepted_statuscodes: ["200-299"]
    config_uptime_kuma_notifications:
      - name: alerts
        type: webhook
        is_default: true
        message: apprise
        config:
          webhookURL: https://apprise.example.com/notify/alerts
          webhookContentType: custom
          webhookAdditionalHeaders: '{"Content-Type": "application/json"}'
    config_uptime_kuma_monitors:
      - name: homepage
        type: http
        url: https://example.com/
```

For `tasks_from: metrics_key`, provide the same connection settings plus
`config_uptime_kuma_metrics_key_title` and `config_uptime_kuma_metrics_key_vault` (no defaults).
`config_uptime_kuma_metrics_key_name` defaults to `prometheus-scrape`. The common collection's
`onepassword_cached` lookup reads the key; `richard_lynch.common.secrets_manager` stores a new
one in the selected vault. Configure that role's `secrets_manager_allowed_vaults` separately.
The entrypoint refuses to mint when an active key exists but its stored copy is missing. Kuma
shows the new key once: the role reads the stored copy back. It deletes the newly minted key if the store is known not to hold it (storing failed, or the item already existed with another value), and keeps it if the store cannot be read. If deletion fails, inspect Kuma and remove the orphan before retrying. A stored key without a matching active Kuma key fails in normal and check mode; reconcile or remove the stored key before retrying.
Check mode reports a missing key without minting. With `config_uptime_kuma_manage_venv: true`, this entrypoint also prepares the client environment; check mode requires it to exist already.

The offline Molecule scenario uses a file-backed fake client. It verifies check mode,
creation, idempotence, updates, deletion, redacted login errors and notification tests.
It does not verify compatibility with a live Kuma server or delivery of notifications.

With argument validation enabled on ansible-core 2.22, Ansible redacts names inside the
notification and monitor reports because the definition lists are marked sensitive. The
offline scenario currently fails its name-reporting assertion on that version.
