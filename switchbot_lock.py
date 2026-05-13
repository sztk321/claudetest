#!/usr/bin/env python3
"""SwitchBot lock CLI - unlock/lock a SwitchBot lock via the v1.1 API."""

import argparse
import hashlib
import hmac
import json
import sys
import time
import uuid
from base64 import b64encode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

API_BASE = "https://api.switch-bot.com/v1.1"


def _make_headers(token: str, secret: str) -> dict:
    nonce = str(uuid.uuid4())
    t = str(int(round(time.time() * 1000)))
    string_to_sign = f"{token}{t}{nonce}"
    sign = b64encode(
        hmac.new(secret.encode(), string_to_sign.encode(), hashlib.sha256).digest()
    ).decode()
    return {
        "Authorization": token,
        "Content-Type": "application/json",
        "sign": sign,
        "nonce": nonce,
        "t": t,
    }


def _request(method: str, path: str, token: str, secret: str, body: dict | None = None):
    url = f"{API_BASE}{path}"
    data = json.dumps(body).encode() if body else None
    req = Request(url, data=data, headers=_make_headers(token, secret), method=method)
    try:
        with urlopen(req, timeout=10) as resp:
            return json.loads(resp.read())
    except HTTPError as e:
        error_body = e.read().decode()
        print(f"HTTP {e.code}: {error_body}", file=sys.stderr)
        sys.exit(1)
    except URLError as e:
        print(f"Network error: {e.reason}", file=sys.stderr)
        sys.exit(1)


def list_devices(token: str, secret: str):
    result = _request("GET", "/devices", token, secret)
    devices = result.get("body", {}).get("deviceList", [])
    locks = [d for d in devices if "lock" in d.get("deviceType", "").lower()]
    if not locks:
        print("No lock devices found.")
        return
    for d in locks:
        print(f"  {d['deviceId']}  {d['deviceName']}  ({d['deviceType']})")


def control_lock(token: str, secret: str, device_id: str, command: str):
    body = {"command": command, "parameter": "default", "commandType": "command"}
    result = _request("POST", f"/devices/{device_id}/commands", token, secret, body)
    status = result.get("statusCode")
    message = result.get("message", "")
    if status == 100:
        print(f"Success: {command} sent to {device_id}")
    else:
        print(f"Failed (status={status}): {message}", file=sys.stderr)
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(
        description="Control a SwitchBot lock via the v1.1 API."
    )
    parser.add_argument("--token", required=True, help="SwitchBot API token")
    parser.add_argument("--secret", required=True, help="SwitchBot API secret")

    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list", help="List lock devices")

    unlock_p = sub.add_parser("unlock", help="Unlock a lock")
    unlock_p.add_argument("device_id", help="Device ID")

    lock_p = sub.add_parser("lock", help="Lock a lock")
    lock_p.add_argument("device_id", help="Device ID")

    args = parser.parse_args()

    if args.cmd == "list":
        list_devices(args.token, args.secret)
    elif args.cmd == "unlock":
        control_lock(args.token, args.secret, args.device_id, "unlock")
    elif args.cmd == "lock":
        control_lock(args.token, args.secret, args.device_id, "lock")


if __name__ == "__main__":
    main()
