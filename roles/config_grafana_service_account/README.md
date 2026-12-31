# config_grafana_service_account

Creates a Grafana service account if missing, checks its configured role and enabled state, and keeps a working token in `richard_lynch.common.secrets_manager`. For a missing or invalid token, the role mints a replacement, stores it, reads it back and authenticates it before revoking the account's other tokens. The role reads the secret back, checks authentication and dashboard visibility, and, for `Viewer`, checks that a dashboard write is refused. A replaced stored value must be rejected. The account must have at least one visible dashboard. Existing accounts with a different role or disabled state fail instead of being changed.

The secret manager requires its own vault and allow-list variables and access on the controller; see its documentation. Its list and get actions distinguish a missing item from a failed lookup. The role does not expose the token as an output. In check mode it reads account and secret state and reports proposed changes; the write-refusal and replacement checks require a real run.

## Inputs

| Option | Default | Meaning |
| --- | --- | --- |
| `grafana_service_account_api_url` | `http://127.0.0.1:3000` | Grafana API base URL. |
| `grafana_service_account_admin_user` | `admin` | Administrator username. |
| `grafana_service_account_admin_password` | required | Administrator password, supplied by the caller. |
| `grafana_service_account_name` | `viewer` | Service account name. |
| `grafana_service_account_role` | `Viewer` | Expected Grafana role. |
| `grafana_service_account_token_name` | `viewer-token` | Name prefix for a newly minted token; a UTC timestamp with microseconds is appended. |
| `grafana_service_account_secret_title` | `service/grafana/viewer-token` | Secret item title. |
| `grafana_service_account_secret_purpose` | `Grafana service account token` | Purpose attached to a new item. |

```yaml
- hosts: monitoring
  roles:
    - role: richard_lynch.monitoring.config_grafana_service_account
      vars:
        grafana_service_account_admin_password: "{{ grafana_password }}"
```

If storing the replacement fails, the role revokes the new token. If the store holds the new token, or cannot be read, but a later check fails, the role keeps it, because consumers may already use it. Old tokens stay valid in both cases: run the role again and, once the stored token works, revoke the older ones in Grafana. If cleanup cannot be confirmed, inspect Grafana for the new token. Configure the secret manager and protect its backup location before running. Requires `richard_lynch.common` 1.2.0 or newer (below 2.0.0).
