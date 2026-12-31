# SPDX-License-Identifier: GPL-3.0-or-later
"""Read an existing Kuma push token without changing the monitor."""

from __future__ import annotations
import json
import sys


def fail(msg: str) -> None:
    print(f"push_token.py: {msg}", file=sys.stderr)
    sys.exit(1)


def select_push_monitor(monitors: list[dict], name: str) -> dict:
    matches = [m for m in monitors if m.get("name") == name]
    if not matches:
        return {
            "name": name,
            "status": "absent",
            "id": None,
            "interval": None,
            "token": None,
        }
    mon = matches[0]
    base = {"name": name, "id": mon.get("id"), "interval": mon.get("interval")}
    mtype = getattr(mon.get("type"), "value", mon.get("type"))
    if mtype != "push":
        return base | {"status": "not-push", "token": None}
    token = mon.get("pushToken") or ""
    if not token:
        return base | {"status": "no-token", "token": None}
    return base | {"status": "ok", "token": token}


def main() -> None:
    try:
        from uptime_kuma_api import UptimeKumaApi, UptimeKumaException
    except ImportError:
        fail("uptime-kuma-api is not installed in this interpreter. Run: make install")
        return
    data = json.load(sys.stdin)
    api = UptimeKumaApi(data["url"])
    try:
        api.login(data["username"], data["password"])
        result = select_push_monitor(api.get_monitors(), data["name"])
        print(json.dumps(result))
    except UptimeKumaException:
        fail("Kuma API call failed")
    finally:
        api.disconnect()


if __name__ == "__main__":
    try:
        main()
    except Exception:  # The client may include credentials in exception text.
        fail("unexpected client error")
