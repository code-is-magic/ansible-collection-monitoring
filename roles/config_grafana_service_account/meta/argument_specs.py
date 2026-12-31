# SPDX-License-Identifier: GPL-3.0-or-later
from __future__ import annotations
from ansible_devkit.argspec.models import ArgumentSpec, ArgumentSpecs, OptionSpec

argument_specs = ArgumentSpecs(
    argument_specs={
        "main": ArgumentSpec(
            short_description="Manage and verify a Grafana service account",
            version_added="1.0",
            author="Collection maintainers",
            options={
                "grafana_service_account_api_url": OptionSpec(
                    type="str", required=False, default="http://127.0.0.1:3000", description=["Grafana API base URL."]
                ),
                "grafana_service_account_admin_user": OptionSpec(
                    type="str", required=False, default="admin", description=["Grafana administrator username."]
                ),
                "grafana_service_account_admin_password": OptionSpec(
                    type="str", required=True, description=["Grafana administrator password."], no_log=True
                ),
                "grafana_service_account_name": OptionSpec(
                    type="str", required=False, default="viewer", description=["Service account name."]
                ),
                "grafana_service_account_role": OptionSpec(
                    type="str",
                    required=False,
                    default="Viewer",
                    choices=["Viewer", "Editor", "Admin", "None"],
                    description=["Grafana service account role."],
                ),
                "grafana_service_account_token_name": OptionSpec(
                    type="str", required=False, default="viewer-token", description=["Token name."]
                ),
                "grafana_service_account_secret_title": OptionSpec(
                    type="str",
                    required=False,
                    default="service/grafana/viewer-token",
                    description=["Secret store item title."],
                ),
                "grafana_service_account_secret_purpose": OptionSpec(
                    type="str",
                    required=False,
                    default="Grafana service account token",
                    description=["Purpose saved with a new secret."],
                ),
            },
        ),
    }
)
