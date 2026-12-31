# SPDX-License-Identifier: GPL-3.0-or-later
"""Inspect and create Kuma metrics API keys."""

from __future__ import annotations
import json
import sys


def fail(msg: str) -> None:
    print(f"api_key.py: {msg}", file=sys.stderr)
    sys.exit(1)


def main() -> None:
    try:
        from uptime_kuma_api import UptimeKumaApi, UptimeKumaException
    except ImportError:
        fail("uptime-kuma-api is not installed in this interpreter")
        return
    data = json.load(sys.stdin)
    url = data["url"]
    name = data["name"]
    action = data.get("action", "status")
    if action not in ("status", "mint", "delete"):
        fail("action must be status, mint or delete")
    api = UptimeKumaApi(url)
    try:
        try:
            api.login(data["username"], data["password"])
        except UptimeKumaException:
            fail("Kuma login failed")
            return
        if action == "delete":
            api.delete_api_key(data["id"])
            print(json.dumps({"deleted": True}))
            return
        matching = [
            {
                "id": k.get("id"),
                "active": bool(k.get("active")),
                "expires": k.get("expires"),
            }
            for k in api.get_api_keys()
            if k.get("name") == name
        ]
        if action == "status":
            if data.get("stored") and not any(k["active"] for k in matching):
                fail("a stored key exists but Kuma has no active key of that name; reconcile or remove the stored key before retrying")
            print(json.dumps({"name": name, "matching": matching}))
            return
        if any(k["active"] for k in matching):
            fail("an active key of this name already exists")
        result = api.add_api_key(name=name, expires=None, active=True)
        key = result.get("key", "")
        if not key.startswith("uk"):
            if result.get("keyID") is not None:
                api.delete_api_key(result["keyID"])
            fail("Kuma did not return a key in the expected uk<n>_ form")
        print(json.dumps({"name": name, "id": result.get("keyID"), "key": key}))
    finally:
        api.disconnect()


if __name__ == "__main__":
    try:
        main()
    except Exception:  # The client may include credentials in exception text.
        fail("unexpected client error")
