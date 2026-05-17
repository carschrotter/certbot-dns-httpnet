#!/usr/bin/env python3
"""
certbot DNS-01 cleanup hook for http.net API.
https://github.com/carschrotter/certbot-dns-httpnet

Certbot environment variables:
  CERTBOT_DOMAIN     - domain that was validated
  CERTBOT_VALIDATION - TXT record value that was set
"""

import json
import os
import sys
import time
import urllib.request
import urllib.error

CONFIG_FILE = os.environ.get("HTTPNET_CONFIG", "/etc/letsencrypt/httpnet.conf")
API_BASE = "https://partner.http.net/api/dns/v1/json"


def load_config(path):
    cfg = {}
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            cfg[k.strip()] = v.strip().strip("'\"")
    return cfg


def api_call(method, payload, token):
    payload["authToken"] = token
    data = json.dumps(payload).encode()
    req = urllib.request.Request(
        f"{API_BASE}/{method}",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        resp = urllib.request.urlopen(req, timeout=30)
        return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        print(f"WARNING: HTTP {e.code} from API: {body}", file=sys.stderr)
        return {"status": "error", "errors": []}


def find_zone(token, domain):
    parts = domain.lstrip("*.").split(".")
    for i in range(len(parts) - 1):
        candidate = ".".join(parts[i:])
        r = api_call("zoneConfigsFind", {
            "filter": {"field": "zoneName", "value": candidate},
            "limit": 1,
        }, token)
        if r["status"] == "success" and r["response"]["totalEntries"] == 1:
            return r["response"]["data"][0]
    return None


def wait_for_zone(token, zone_config_id, timeout=60):
    deadline = time.time() + timeout
    while time.time() < deadline:
        r = api_call("zonesFind", {
            "filter": {"field": "zoneConfigId", "value": zone_config_id},
            "limit": 1,
        }, token)
        if r["status"] == "success" and r["response"]["data"]:
            if r["response"]["data"][0].get("status", "active") != "pending":
                return
        time.sleep(3)


def main():
    domain = os.environ.get("CERTBOT_DOMAIN", "")
    validation = os.environ.get("CERTBOT_VALIDATION", "")

    if not domain:
        print("ERROR: CERTBOT_DOMAIN must be set", file=sys.stderr)
        sys.exit(1)

    if not os.path.exists(CONFIG_FILE):
        print(f"ERROR: Config file not found: {CONFIG_FILE}", file=sys.stderr)
        sys.exit(1)

    cfg = load_config(CONFIG_FILE)
    token = cfg.get("HTTPNET_API_TOKEN")
    if not token:
        print(f"ERROR: HTTPNET_API_TOKEN not set in {CONFIG_FILE}", file=sys.stderr)
        sys.exit(1)

    txt_name = f"_acme-challenge.{domain.lstrip('*.')}"
    txt_content = f'"{validation}"'

    zone = find_zone(token, domain)
    if not zone:
        print(f"WARNING: Zone not found for {domain} — skipping cleanup", file=sys.stderr)
        return

    print(f"Deleting TXT record: {txt_name} ...")
    wait_for_zone(token, zone["id"])

    zone_config = {k: zone[k] for k in (
        "id", "name", "type", "dnsServerGroupId",
        "dnsSecMode", "emailAddress", "soaValues", "templateValues"
    )}

    r = api_call("zoneUpdate", {
        "zoneConfig": zone_config,
        "recordsToAdd": [],
        "recordsToDelete": [{"name": txt_name, "type": "TXT", "content": txt_content}],
    }, token)

    if r["status"] in ("success", "pending"):
        print(f"TXT record deleted (status: {r['status']})")
    else:
        print(f"WARNING: Deletion returned: {r.get('errors', r['status'])}", file=sys.stderr)


if __name__ == "__main__":
    main()
