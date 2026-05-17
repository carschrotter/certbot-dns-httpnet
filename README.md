# certbot-dns-httpnet

Certbot DNS-01 hook scripts for [http.net](https://www.http.net/) DNS API.  
Enables automatic wildcard certificate issuance and renewal via Let's Encrypt.

## How it works

DNS-01 validation works by placing a temporary TXT record at  
`_acme-challenge.<your-domain>`. These hooks call the http.net DNS API to  
create that record before validation and delete it afterwards.

```
certbot → auth-hook.sh  → http.net API: create _acme-challenge TXT record
        ← Let's Encrypt validates DNS
        → cleanup-hook.sh → http.net API: delete TXT record
```

## Prerequisites

- `certbot` installed
- `curl` installed
- An http.net account with API access and a domain managed in http.net DNS

## Installation

```bash
git clone https://github.com/carschrotter/certbot-dns-httpnet.git
cd certbot-dns-httpnet
chmod +x hooks/auth-hook.sh hooks/cleanup-hook.sh
```

## Configuration

### 1. Find your Zone ID

Log in to the [http.net partner portal](https://partner.http.net) and navigate  
to **DNS → Zones**. Click on your zone — the numeric ID is shown in the URL or  
zone details (e.g. `15010100000010`).

Alternatively, use the API directly:

```bash
curl -s -X POST \
  -H "Content-Type: application/json" \
  -d '{"authToken": "YOUR_TOKEN", "filter": {"name": "mn-hegenbarth.de"}}' \
  https://partner.http.net/api/dns/v1/jsonxml/zoneConfigsFind
```

### 2. Create config file

```bash
cp config.example /etc/letsencrypt/httpnet.conf
chmod 600 /etc/letsencrypt/httpnet.conf
```

Edit `/etc/letsencrypt/httpnet.conf`:

```bash
HTTPNET_API_TOKEN="your-api-token-here"
HTTPNET_ZONE_ID="15010100000010"
```

### 3. Install hooks

```bash
cp hooks/auth-hook.sh   /etc/letsencrypt/hooks/auth-hook.sh
cp hooks/cleanup-hook.sh /etc/letsencrypt/hooks/cleanup-hook.sh
```

## Usage

### Issue a wildcard certificate

```bash
certbot certonly \
  --manual \
  --manual-auth-hook /etc/letsencrypt/hooks/auth-hook.sh \
  --manual-cleanup-hook /etc/letsencrypt/hooks/cleanup-hook.sh \
  --preferred-challenges dns \
  -d "*.bobi.mn-hegenbarth.de" \
  -d "bobi.mn-hegenbarth.de"
```

> **Note:** Wildcard certs (`*.example.com`) do **not** cover the bare domain  
> (`example.com`). Include both `-d` flags if you need both.

### Automatic renewal

Certbot's built-in renewal (`certbot renew`) automatically re-runs the hooks  
stored in the certificate's renewal configuration. No additional setup needed.

To verify renewal works:

```bash
certbot renew --dry-run --cert-name "bobi.mn-hegenbarth.de"
```

### Use a different config file location

```bash
HTTPNET_CONFIG=/path/to/my.conf certbot certonly ...
```

## Configuration reference

| Variable | Required | Default | Description |
|---|---|---|---|
| `HTTPNET_API_TOKEN` | yes | — | http.net API key |
| `HTTPNET_ZONE_ID` | yes | — | Numeric DNS zone ID |
| `DNS_PROPAGATION_SLEEP` | no | `60` | Seconds to wait after creating TXT record |

## Troubleshooting

**Validation fails with "DNS problem: NXDOMAIN"**  
Increase `DNS_PROPAGATION_SLEEP` to 120 or more. http.net's API is asynchronous  
and propagation can take longer depending on zone TTL.

**"ERROR: Could not extract record ID"**  
Check that your `HTTPNET_API_TOKEN` is correct. Run the auth hook manually  
with `bash -x hooks/auth-hook.sh` and inspect the raw API response.

**Cleanup fails but certificate was issued**  
Manually delete the `_acme-challenge` TXT record in the http.net portal.  
Leftover TXT records don't affect the certificate but are untidy.

## License

MIT
