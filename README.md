<!--
Copyright: (c) 2026, Richard Lynch
SPDX-License-Identifier: GPL-3.0-or-later
-->

# richard_lynch.monitoring

Observability roles: Prometheus, Alertmanager, Loki, Grafana, Alloy, node_exporter, Uptime Kuma, Apprise and a Homepage dashboard as Docker Compose services; plus the cross-cutting roles that give any host or service its metrics, logs, alert rules, log alert rules, textfile exporters and notification targets.

## Modules

| Module | Description |
| ------ | ----------- |
| `alertmanager_silence` | One Alertmanager silence as desired state (identity = comment + matchers; honest `changed`, `--check`, `--diff`) |
| `alertmanager_silence_info` | List Alertmanager silences, normalized, filtered by state and comment |

Both take `richard_lynch.common`'s connection options (`url`, optional `token`, `validate_certs`,
`ca_path`, `timeout`); the resource model is `docs/resources/alertmanager_silence.md`.

## Roles

| Role | Description |
| ---- | ----------- |
| `apprise_notify_config` | Configure an Apprise config-id with HA / email / Slack targets |
| `config_alerts` | Install one owner's Prometheus alert rules into the shared rules directory |
| `config_grafana_service_account` | Keep a Grafana service account and its token in the secret store, replacing a token before revoking it |
| `config_log_alerts` | Install one owner's Loki LogQL alert rules into the ruler's tenant directory |
| `config_log_backfill` | Backfill historical log files into Loki at their original timestamps |
| `config_logs` | Register one owner's custom log sources as an Alloy drop-in config file |
| `config_metrics` | Register one owner's Prometheus scrape targets via file-based service discovery |
| `config_uptime_kuma` | Reconcile Uptime Kuma monitors and notification channels, and mint its metrics key |
| `service_alert_manager` | Deploy Prometheus Alertmanager routing to Apprise, with an external heartbeat |
| `service_alloy` | Installs Grafana Alloy |
| `service_apprise` | Deploy the Apprise notification API, optionally behind Traefik |
| `service_grafana` | Deploy Grafana (Postgres backend, provisioned datasources) on a shared net |
| `service_homepage` | Deploy gethomepage/homepage as a validated links-and-widgets dashboard |
| `service_loki` | Deploys Loki (tsdb, retention-compacted) on the shared monitoring network |
| `service_node_exporter` | Install Prometheus node_exporter as a Docker Compose service or as a pinned release binary under systemd, optionally with the textfile collector; binary mode confirms the exporter serves metrics. |
| `service_prometheus` | Deploys Prometheus (retention-capped) on the shared monitoring network |
| `service_uptime_kuma` | Deploy Uptime Kuma, loopback-bound by default (dead-man heartbeat receiver) |
| `textfile_exporters` | Prometheus textfile exporters: GPU, Docker, WAN IP, WireGuard, HA recorder |

## Install

Use ansible-core 2.19 or newer. In the estate, select the approved OpenArtifact
Galaxy v3 group as the only server. Use read-only access and keep credentials
out of the project. Run this command once the release is available there.

```sh
ansible-galaxy collection install richard_lynch.monitoring:1.6.3
```

To pin the collection in `requirements.yml`, use

```yaml
collections:
  - name: richard_lynch.monitoring
    version: "1.6.3"
```

To use public Ansible Galaxy instead, choose it explicitly as the only server.
Check that the version and all dependencies are available before running the
same command. Publication to Galaxy can lag behind an internal release.
Stop on a checksum mismatch.

### Recover from GitHub Releases

From the GitHub release tagged `v1.6.3`, download `richard_lynch-monitoring-1.6.3.tar.gz`
and `SHA256SUMS` into an empty directory. Use the collection asset, never a source
archive. Compare the SHA-256 with your independently reviewed release pin.
The checksum file alone only checks the download.

For a complete offline install, put these dependency archives in the same directory.
Obtain the original packages from a trusted snapshot and verify every digest against
`ansible/collections.lock.json` from the reviewed release commit. The lock records
the versions used for testing. Other versions allowed by `galaxy.yml` may also work.
With an empty collection path, run

```sh
sha256sum --check --strict SHA256SUMS &&
ansible-galaxy collection install --offline -p ./collections \
  ./richard_lynch-monitoring-1.6.3.tar.gz \
  ./community-docker-5.0.3.tar.gz \
  ./community-general-13.5.2.tar.gz \
  ./community-library_inventory_filtering_v1-1.1.5.tar.gz \
  ./richard_lynch-common-1.2.0.tar.gz &&
ansible-galaxy collection list -p ./collections
```

Check every installed name and version before using `./collections`.

## Development

```sh
make check                          # every check CI runs, in the devcontainer
make ansible-sanity ansible-test    # ansible-test on its own
make ansible-build                  # the tarball a release publishes: tracked files only, into ansible/dist
```

CI, the disclosure gate and releases are the Ansible stack of
[template-core](https://github.com/Richard-Lynch/template-core)
([docs/template/ansible.md](docs/template/ansible.md)). A release is a merged pull
request that bumps `version` in `galaxy.yml` and adds the matching
`CHANGELOG.md` section.

On a trusted checkout, `make check` uses OpenArtifact by default. The host
verifies original dependency archives against `ansible/collections.lock.json`
before the devcontainer installs them offline. Set `OPENARTIFACT_READ_VAULT` and
`OPENARTIFACT_READ_ITEM` to the approved 1Password vault and item title. Never supply registry credentials to a pull request.
A separate workflow on the default branch refreshes verified archives after
each push to that branch, monthly and on request. Same-repository pull requests
use the artifact matching the exact lock and recheck every archive offline.
If you change a pinned version, ask a maintainer to refresh the artifact for
that pull request with `make ansible-refresh PR=<number>` and rerun the check.

To recover from a registry outage, put only the dependency archives listed
above in `logs/registry-github/` and run `ANSIBLE_LOCK_SOURCE=github make check`.
This verifies local files and makes no GitHub download. To verify the same
locked versions and digests from public Galaxy instead, run `ANSIBLE_LOCK_SOURCE=galaxy make check`.
Neither path is selected automatically. Return to the default with `make check`
after unsetting `ANSIBLE_LOCK_SOURCE`.

## Licence

GPL-3.0-or-later. See [LICENSE](LICENSE).
