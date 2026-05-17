#!/bin/bash
# certbot DNS-01 cleanup hook for http.net API
# https://github.com/carschrotter/certbot-dns-httpnet
#
# Environment variables provided by certbot:
#   CERTBOT_DOMAIN  - domain that was validated

set -euo pipefail

CONFIG_FILE="${HTTPNET_CONFIG:-/etc/letsencrypt/httpnet.conf}"

if [[ ! -f "$CONFIG_FILE" ]]; then
    echo "ERROR: Config file not found: $CONFIG_FILE" >&2
    exit 1
fi

# shellcheck source=/dev/null
source "$CONFIG_FILE"

: "${HTTPNET_API_TOKEN:?ERROR: HTTPNET_API_TOKEN not set in $CONFIG_FILE}"

API_BASE="https://partner.http.net/api/dns/v1/jsonxml"
RECORD_ID_FILE="/tmp/certbot-httpnet-${CERTBOT_DOMAIN//\*/_}.id"

if [[ ! -f "$RECORD_ID_FILE" ]]; then
    echo "WARNING: Record ID file not found: $RECORD_ID_FILE — skipping cleanup" >&2
    exit 0
fi

RECORD_ID=$(cat "$RECORD_ID_FILE")
echo "Deleting TXT record (ID: ${RECORD_ID})..."

RESPONSE=$(curl -sf -X POST \
    -H "Content-Type: application/json" \
    -d "{
        \"authToken\": \"${HTTPNET_API_TOKEN}\",
        \"id\": \"${RECORD_ID}\"
    }" \
    "${API_BASE}/recordDelete")

STATUS=$(echo "$RESPONSE" | grep -o '"status":"[^"]*"' | cut -d'"' -f4)
if [[ "$STATUS" != "success" && "$STATUS" != "pending" ]]; then
    echo "WARNING: Deletion returned status '${STATUS}'" >&2
    echo "Response: $RESPONSE" >&2
    # Don't exit 1 — certbot treats cleanup errors as warnings
fi

rm -f "$RECORD_ID_FILE"
echo "Cleanup done."
