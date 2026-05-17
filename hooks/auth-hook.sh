#!/bin/bash
# certbot DNS-01 auth hook for http.net API
# https://github.com/carschrotter/certbot-dns-httpnet
#
# Environment variables provided by certbot:
#   CERTBOT_DOMAIN      - domain being validated (e.g. bobi.mn-hegenbarth.de)
#   CERTBOT_VALIDATION  - TXT record value

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONFIG_FILE="${HTTPNET_CONFIG:-/etc/letsencrypt/httpnet.conf}"

if [[ ! -f "$CONFIG_FILE" ]]; then
    echo "ERROR: Config file not found: $CONFIG_FILE" >&2
    echo "       Copy config.example to $CONFIG_FILE and fill in your credentials." >&2
    exit 1
fi

# shellcheck source=/dev/null
source "$CONFIG_FILE"

: "${HTTPNET_API_TOKEN:?ERROR: HTTPNET_API_TOKEN not set in $CONFIG_FILE}"
: "${HTTPNET_ZONE_ID:?ERROR: HTTPNET_ZONE_ID not set in $CONFIG_FILE}"

DNS_PROPAGATION_SLEEP="${DNS_PROPAGATION_SLEEP:-60}"
API_BASE="https://partner.http.net/api/dns/v1/jsonxml"
TXT_NAME="_acme-challenge.${CERTBOT_DOMAIN}"
# Store record ID per domain so parallel renewals don't conflict
RECORD_ID_FILE="/tmp/certbot-httpnet-${CERTBOT_DOMAIN//\*/_}.id"

echo "Creating TXT record: ${TXT_NAME} ..."

RESPONSE=$(curl -sf -X POST \
    -H "Content-Type: application/json" \
    -d "{
        \"authToken\": \"${HTTPNET_API_TOKEN}\",
        \"record\": {
            \"zoneId\": \"${HTTPNET_ZONE_ID}\",
            \"name\": \"${TXT_NAME}\",
            \"type\": \"TXT\",
            \"content\": \"${CERTBOT_VALIDATION}\",
            \"ttl\": 60
        }
    }" \
    "${API_BASE}/recordCreate")

STATUS=$(echo "$RESPONSE" | grep -o '"status":"[^"]*"' | cut -d'"' -f4)
if [[ "$STATUS" != "success" && "$STATUS" != "pending" ]]; then
    echo "ERROR: API returned status '${STATUS}'" >&2
    echo "Response: $RESPONSE" >&2
    exit 1
fi

RECORD_ID=$(echo "$RESPONSE" | grep -o '"id":"[^"]*"' | head -1 | cut -d'"' -f4)
if [[ -z "$RECORD_ID" ]]; then
    echo "ERROR: Could not extract record ID from response" >&2
    echo "Response: $RESPONSE" >&2
    exit 1
fi

echo "$RECORD_ID" > "$RECORD_ID_FILE"
echo "TXT record created (ID: ${RECORD_ID}), waiting ${DNS_PROPAGATION_SLEEP}s for DNS propagation..."
sleep "$DNS_PROPAGATION_SLEEP"
