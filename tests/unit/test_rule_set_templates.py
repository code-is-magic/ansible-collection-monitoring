# SPDX-License-Identifier: GPL-3.0-or-later
"""Render neutral fixtures without contacting a monitoring service."""
import json
from pathlib import Path

import jinja2
import yaml

ROOT = Path(__file__).resolve().parents[2]


def test_rule_sets_match_fixture():
    expected = json.loads((ROOT / "tests/fixtures/alert_rule_sets/expected.json").read_text())
    actual = {}
    for template in sorted(ROOT.glob("roles/config*_alerts/rule_sets/*.yml.j2")):
        name = template.name.removesuffix(".yml.j2")
        defaults = yaml.safe_load(template.with_name(name + ".defaults.yml").read_text())
        if name == "alertmanager-delivery":
            defaults["instance"] = "example.com"
        environment = jinja2.Environment(undefined=jinja2.StrictUndefined)
        environment.filters["to_json"] = json.dumps
        text = environment.from_string(template.read_text()).render(rule_options=defaults)
        actual[name] = yaml.safe_load(text)
    assert actual == expected
    assert sum(len(group["rules"]) for group in actual.values()) == 17


def test_selected_parameters_and_go_templates_survive():
    directory = ROOT / "roles/config_alerts/rule_sets"
    defaults = yaml.safe_load((directory / "uptime-kuma.defaults.yml").read_text())
    defaults.update(group_name="example-group", uptime_job="example-job")
    environment = jinja2.Environment(undefined=jinja2.StrictUndefined)
    environment.filters["to_json"] = json.dumps
    rendered = environment.from_string((directory / "uptime-kuma.yml.j2").read_text()).render(
        rule_options=defaults
    )
    group = yaml.safe_load(rendered)
    assert group["name"] == "example-group"
    assert group["rules"][0]["expr"] == 'monitor_status{job="example-job"} == 0'
    assert group["rules"][0]["labels"]["service_name"] == "{{ $labels.monitor_name }}"


def test_hint_is_added_only_to_its_unprefixed_alert():
    directory = ROOT / "roles/config_log_alerts/rule_sets"
    defaults = yaml.safe_load((directory / "log-pipeline.defaults.yml").read_text())
    defaults.update(alert_name_prefix="Example", hints={"ContainerLogsStopped": "Check the collector."})
    environment = jinja2.Environment(undefined=jinja2.StrictUndefined)
    environment.filters["to_json"] = json.dumps
    group = yaml.safe_load(
        environment.from_string((directory / "log-pipeline.yml.j2").read_text()).render(rule_options=defaults)
    )
    assert group["rules"][0]["alert"] == "ExampleContainerLogsStopped"
    assert group["rules"][0]["annotations"]["description"].endswith(" Check the collector.")
    assert all("Check the collector." not in rule["annotations"]["description"] for rule in group["rules"][1:])
