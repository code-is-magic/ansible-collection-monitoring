# SPDX-License-Identifier: GPL-3.0-or-later
from ansible_devkit.argspec.models import ArgumentSpec, ArgumentSpecs, OptionSpec

argument_specs = ArgumentSpecs(argument_specs={
    "main": ArgumentSpec(
        short_description='Reconcile one Uptime Kuma instance',
        description=['Reconcile monitors, notification channels and metrics API keys.'],
        version_added='1.0',
        author='Collection maintainers',
        options={
            'config_uptime_kuma_url': OptionSpec(
                description=['Kuma base URL.'],
                type='str',
                required=False,
            ),
            'config_uptime_kuma_username': OptionSpec(
                description=['Kuma administrator username.'],
                type='str',
                required=False,
            ),
            'config_uptime_kuma_password': OptionSpec(
                description=['Kuma administrator password.'],
                type='str',
                required=False,
                no_log=True,
            ),
            'config_uptime_kuma_notifications': OptionSpec(
                description=[
                    'Notification definitions.',
                    'The optional key message (email, apprise or alertmanager) puts that message in the config.',
                    'May hold credentials, but is not no_log: Ansible would then censor every item name in the report.',
                    'Every task that handles it hides its own output.',
                ],
                type='list',
                required=False,
                default=[],
                elements='dict',
            ),
            'config_uptime_kuma_monitors': OptionSpec(
                description=[
                    'Monitor definitions.',
                    'May hold credentials, but is not no_log: Ansible would then censor every item name in the report.',
                    'Every task that handles it hides its own output.',
                ],
                type='list',
                required=False,
                default=[],
                elements='dict',
            ),
            'config_uptime_kuma_monitor_defaults': OptionSpec(
                description=[
                    'Defaults merged into each monitor.',
                    'May hold credentials, but is not no_log: Ansible would then censor every item name in the report.',
                    'Every task that handles it hides its own output.',
                ],
                type='dict',
                required=False,
                default={},
            ),
            'config_uptime_kuma_python': OptionSpec(
                description=['Python interpreter on the target.'],
                type='str',
                required=False,
                default='python3',
            ),
            'config_uptime_kuma_manage_venv': OptionSpec(
                description=['Install the API client in a target virtual environment.'],
                type='bool',
                required=False,
                default=False,
            ),
            'config_uptime_kuma_venv': OptionSpec(
                description=['Target virtual environment path.'],
                type='str',
                required=False,
                default='/opt/kuma-reconcile-venv',
            ),
            'config_uptime_kuma_test_notifications': OptionSpec(
                description=['Send a test through each notification.'],
                type='bool',
                required=False,
                default=False,
            ),
            'config_uptime_kuma_metrics_key_name': OptionSpec(
                description=['Kuma API key name.'],
                type='str',
                required=False,
                default='prometheus-scrape',
            ),
            'config_uptime_kuma_metrics_key_title': OptionSpec(
                description=['Secret manager item title.'],
                type='str',
                required=False,
            ),
            'config_uptime_kuma_metrics_key_vault': OptionSpec(
                description=['Secret manager vault.'],
                type='str',
                required=False,
            ),
            'config_uptime_kuma_source': OptionSpec(
                description=['Source label in message templates.'],
                type='str',
                required=False,
                default='Uptime Kuma',
            ),
            'config_uptime_kuma_investigate': OptionSpec(
                description=['Optional investigation instruction.'],
                type='str',
                required=False,
                default='',
            ),
            'config_uptime_kuma_extra_labels': OptionSpec(
                description=['Static labels added to Alertmanager alerts.'],
                type='dict',
                required=False,
                default={},
            ),
            'config_uptime_kuma_alert_origin': OptionSpec(
                description=['Alertmanager alert origin; empty uses the source label.'],
                type='str',
                required=False,
                default='',
            ),
            'config_uptime_kuma_alert_summary': OptionSpec(
                description=['Liquid expression for the Alertmanager summary.'],
                type='str',
                required=False,
                default=(
                    '{% raw %}{% capture sm %}{% if heartbeatJSON == nil %}Test notification — the '
                    'channel works.{% elsif heartbeatJSON.status == 0 %}{{ name }} is DOWN - Uptime '
                    "Kuma's {{ monitorJSON.type }} check is failing{% else %}{{ name }} is back UP{% "
                    'endif %}{% endcapture %}{{ sm | json }}{% endraw %}'
                ),
            ),
            'config_uptime_kuma_alert_description': OptionSpec(
                description=['Liquid expression for the Alertmanager description.'],
                type='str',
                required=False,
                default='{% raw %}{{ msg | json }}{% endraw %}',
            ),
            'config_uptime_kuma_title_template': OptionSpec(
                description=['Liquid title template.'],
                type='str',
                required=False,
                default=(
                    '{% raw %}{% if heartbeatJSON == nil %}🧪 TEST{% elsif heartbeatJSON.status == 0 %}🔴 '
                    'FIRING{% else %}✅ RESOLVED{% endif %} · CRITICAL · UptimeKumaMonitorDown — {{ name '
                    "}}{% endraw %} [{{ config_uptime_kuma_source | default('Uptime Kuma') }}]"
                ),
            ),
            'config_uptime_kuma_body_template': OptionSpec(
                description=['Liquid body template.'],
                type='str',
                required=False,
                default=(
                    '{% raw %}{% if heartbeatJSON == nil %}TEST{% elsif heartbeatJSON.status == 0 '
                    '%}FIRING{% else %}RESOLVED{% endif %} — UptimeKumaMonitorDown\nSeverity: CRITICAL\n'
                    'Affected: {{ name }} ({{ hostnameOrURL }})\nSummary:  {% if heartbeatJSON == nil '
                    '%}Test notification — the channel works.{% elsif heartbeatJSON.status == 0 %}{{ name'
                    ' }} is DOWN{% else %}{{ name }} is back UP{% endif %}{% if msg != "" %}: {{ msg }}{%'
                    ' endif %}\nAt:       {% if heartbeatJSON %}{{ heartbeatJSON.time }} UTC{% else '
                    '%}now{% endif %}\nSource:   {% endraw %}Uptime Kuma, {{ config_uptime_kuma_source | '
                    "default('Uptime Kuma') }}{% raw %}\nLabels:   monitor={{ name }}  monitor_type={{ "
                    "monitorJSON.type }}  monitor_id={{ monitorJSON.id }}\n\nWhat it means:\nUptime Kuma's "
                    '{{ monitorJSON.type }} check of {{ hostnameOrURL }} {% if heartbeatJSON == nil %}was'
                    ' not run (test){% elsif heartbeatJSON.status == 0 %}is failing{% else %}has '
                    "recovered{% endif %}.{% endraw %}{% if config_uptime_kuma_investigate | default('') "
                    "%}\n\n\n────────────\nTo investigate: {{ config_uptime_kuma_investigate | default('') "
                    '}}{% endif %}'
                ),
            ),
            'config_uptime_kuma_apprise_template': OptionSpec(
                description=['Liquid Apprise webhook body.'],
                type='str',
                required=False,
                default=(
                    '{% raw %}{% capture t %}{% endraw %}{{ config_uptime_kuma_title_template | '
                    'default(config_uptime_kuma_title_template__default) }}{% raw %}{% endcapture %}{% '
                    'capture b %}{% endraw %}{{ config_uptime_kuma_body_template | '
                    'default(config_uptime_kuma_body_template__default) }}{% raw %}{% endcapture '
                    '%}{"title": {{ t | json }}, "body": {{ b | json }}, "type": "{% if heartbeatJSON == '
                    'nil %}info{% elsif heartbeatJSON.status == 0 %}failure{% else %}success{% endif %}",'
                    ' "format": "text"}{% endraw %}'
                ),
            ),
            'config_uptime_kuma_alertmanager_template': OptionSpec(
                description=['Liquid Alertmanager v2 webhook body.'],
                type='str',
                required=False,
                default=(
                    '{% raw %}[{"labels": {"alertname": "{% if heartbeatJSON == nil %}UptimeKumaTest{% '
                    'else %}UptimeKumaMonitorDown{% endif %}", "severity": "{% if heartbeatJSON == nil '
                    '%}info{% elsif monitorJSON.type == "push" %}warning{% else %}critical{% endif %}", '
                    '"service_name": {{ name | json }}, "instance": {{ hostnameOrURL | json }}, {% endraw'
                    ' %}{% for key, value in (config_uptime_kuma_extra_labels | default({})).items() %}{{'
                    ' key | to_json }}: {{ value | to_json }}, {% endfor %}{% raw %}"alert_origin": {% '
                    'endraw %}{{ (config_uptime_kuma_alert_origin if config_uptime_kuma_alert_origin | '
                    "default('') else 'Uptime Kuma, ' ~ (config_uptime_kuma_source | default('Uptime "
                    'Kuma\'))) | to_json }}{% raw %}}, "annotations": {"summary": {% endraw %}{{ '
                    'config_uptime_kuma_alert_summary | '
                    'default(config_uptime_kuma_alert_summary__default) }}{% raw %}, "description": {% '
                    'endraw %}{{ config_uptime_kuma_alert_description | '
                    'default(config_uptime_kuma_alert_description__default) }}{% raw %}}, {% if '
                    'heartbeatJSON == nil or heartbeatJSON.status == 0 %}"startsAt": "{{ "now" | date: '
                    '"%Y-%m-%dT%H:%M:%SZ" }}", {% endif %}"endsAt": "{% if heartbeatJSON == nil %}{{ '
                    '"now" | date: "%s" | plus: 120 | date: "%Y-%m-%dT%H:%M:%SZ" }}{% elsif '
                    'heartbeatJSON.status == 0 %}{{ "now" | date: "%s" | plus: 604800 | date: '
                    '"%Y-%m-%dT%H:%M:%SZ" }}{% else %}{{ "now" | date: "%Y-%m-%dT%H:%M:%SZ" }}{% endif '
                    '%}"}]{% endraw %}'
                ),
            ),
        },
    ),
})
