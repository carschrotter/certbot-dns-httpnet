#!/usr/bin/env python3
"""
certbot DNS-01 auth hook for http.net API (via hosting.de compatible zoneUpdate).
https://github.com/carschrotter/certbot-dns-httpnet

Certbot environment variables:
  CERTBOT_DOMAIN     - domain being validated (e.g. bobi.mn-hegenbarth.de)
  CERTBOT_VALIDATION - TXT record value
"""

import json
import os
import sys
import time
import urllib.request
import urllib.error

CONFIG_FILE = os.environ.get("HTTPNET_CONFIG", "/etc/letsencrypt/httpnet.conf")
API_BASE = "https://partner.http.net/api/dns/v1/json"
DNS_PROPAGATION_SLEEP = int(os.environ.get("DNS_PROPAGATION_SLEEP", "60"))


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
        print(f"ERROR: HTTP {e.code} from API: {body}", file=sys.stderr)
        sys.exit(1)


def find_zone(token, domain):
    """Walk up domain hierarchy to find the authoritative zone."""
    parts = domain.lstrip("*.").split(".")
    for i in range(len(parts) - 1):
        candidate = ".".join(parts[i:])
        r = api_call("zoneConfigsFind", {
            "filter": {"field": "zoneName", "value": candidate},
            "limit": 1,
        }, token)
        if r["status"] == "success" and r["response"]["totalEntries"] == 1:
            return r["response"]["data"][0]
    print(f"ERROR: No zone found for domain {domain}", file=sys.stderr)
    sys.exit(1)


def wait_for_zone(token, zone_config_id, timeout=60):
    """Poll until zone is no longer pending."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        r = api_call("zonesFind", {
            "filter": {"field": "zoneConfigId", "value": zone_config_id},
            "limit": 1,
        }, token)
        if r["status"] == "success" and r["response"]["data"]:
            zone_status = r["response"]["data"][0].get("status", "active")
            if zone_status != "pending":
                return
        time.sleep(3)
    print("WARNING: Zone still pending after timeout — proceeding anyway", file=sys.stderr)


def main():
    domain = os.environ.get("CERTBOT_DOMAIN", "")
    validation = os.environ.get("CERTBOT_VALIDATION", "")

    if not domain or not validation:
        print("ERROR: CERTBOT_DOMAIN and CERTBOT_VALIDATION must be set", file=sys.stderr)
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
    print(f"Zone: {zone['name']} (ID: {zone['id']})")
    print(f"Creating TXT record: {txt_name} ...")

    wait_for_zone(token, zone["id"])

    zone_config = {k: zone[k] for k in (
        "id", "name", "type", "dnsServerGroupId",
        "dnsSecMode", "emailAddress", "soaValues", "templateValues"
    )}

    r = api_call("zoneUpdate", {
        "zoneConfig": zone_config,
        "recordsToAdd": [{"name": txt_name, "type": "TXT", "content": txt_content, "ttl": 60}],
        "recordsToDelete": [],
    }, token)

    if r["status"] not in ("success", "pending"):
        print(f"ERROR: zoneUpdate failed: {r['errors']}", file=sys.stderr)
        sys.exit(1)

    print(f"TXT record created (status: {r['status']}), waiting {DNS_PROPAGATION_SLEEP}s for DNS propagation...")
    time.sleep(DNS_PROPAGATION_SLEEP)


if __name__ == "__main__":
    main()
