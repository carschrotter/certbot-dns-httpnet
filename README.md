# certbot-dns-httpnet

Certbot DNS-01 hook scripts for [http.net](https://www.http.net/) DNS API.  
Enables automatic wildcard certificate issuance and renewal via Let's Encrypt.

## How it works

DNS-01 validation works by placing a temporary TXT record at  
`_acme-challenge.<your-domain>`. These hooks call the http.net `zoneUpdate` API  
to create that record before validation and delete it afterwards.

```
certbot → auth-hook.py  → http.net API: zoneUpdate (recordsToAdd)
        ← Let's Encrypt validates DNS
        → cleanup-hook.py → http.net API: zoneUpdate (recordsToDelete)
```

> **Note:** http.net uses the same API as hosting.de. The hooks are compatible  
> with any hosting.de-based provider by changing `API_BASE` in the scripts.

## Prerequisites

- `certbot` installed
- Python 3 installed (standard on modern Linux)
- An http.net account with API access and DNS managed by http.net
- API key with **DNS-Service → Zonen: Anzeigen + Bearbeiten** rights

## Installation

```bash
git clone https://github.com/carschrotter/certbot-dns-httpnet.git
cd certbot-dns-httpnet
chmod +x hooks/auth-hook.py hooks/cleanup-hook.py
```

## Configuration

### 1. Get your API key

Log in to [partner.http.net](https://partner.http.net) and navigate to  
**Account → API keys**. Create a new key and enable exactly these permissions:

| Category | Permission | Required |
|---|---|---|
| DNS-Service → Zonen | Anzeigen | ✓ |
| DNS-Service → Zonen | Bearbeiten | ✓ |

All other permissions can remain disabled. The key needs read access to look up  
the zone ID and write access to add/remove the TXT validation record.

> **Security:** Restrict the key to DNS permissions only — it does not need  
> access to domains, contracts, or account settings.

### 2. Create config file

```bash
cp config.example /etc/letsencrypt/httpnet.conf
chmod 600 /etc/letsencrypt/httpnet.conf
```

Edit `/etc/letsencrypt/httpnet.conf`:

```bash
HTTPNET_API_TOKEN='your-api-token-here'
```

> **Important:** Wrap the token in single quotes — it likely contains special  
> characters (`$`, `&`, `(`, `)` etc.) that would break bash parsing.

### 3. Install hooks

```bash
cp hooks/auth-hook.py   /etc/letsencrypt/hooks/auth-hook.py
cp hooks/cleanup-hook.py /etc/letsencrypt/hooks/cleanup-hook.py
```

## Usage

### Issue a wildcard certificate

```bash
certbot certonly \
  --manual \
  --manual-auth-hook /etc/letsencrypt/hooks/auth-hook.py \
  --manual-cleanup-hook /etc/letsencrypt/hooks/cleanup-hook.py \
  --preferred-challenges dns \
  -d "*.example.org" \
  -d "example.org"
```

> **Note:** Wildcard certs (`*.example.com`) do **not** cover the bare domain  
> (`example.com`). Include both `-d` flags if you need both.

### Automatic renewal

Certbot's built-in renewal (`certbot renew`) automatically re-runs the hooks  
stored in the certificate's renewal configuration. No additional setup needed.

To verify:

```bash
certbot renew --dry-run --cert-name "example.org"
```

## Configuration reference

| Variable | Required | Default | Description |
|---|---|---|---|
| `HTTPNET_API_TOKEN` | yes | — | http.net API key (wrap in single quotes) |
| `DNS_PROPAGATION_SLEEP` | no | `60` | Seconds to wait after creating TXT record |

## Troubleshooting

**Validation fails with "DNS problem: NXDOMAIN"**  
Increase `DNS_PROPAGATION_SLEEP` to 120 or more. http.net's API is asynchronous  
and propagation can take longer depending on your DNS TTL.

**"Zone not found for domain"**  
The domain must be managed in http.net DNS. Check the zone list with  
the API or in the http.net portal.

**Zone blocked error during cleanup**  
The zone was still in `pending` state. The script waits up to 60 seconds  
automatically. If it still fails, run the cleanup hook again manually.

## Acknowledgements

- **[acme.sh dns_hostingde](https://github.com/acmesh-official/acme.sh/blob/master/dnsapi/dns_hostingde.sh)**  
  The reference that revealed the correct `zoneUpdate` API pattern — http.net runs  
  the same backend as hosting.de, and studying this plugin unlocked the working approach.

- **[Claude](https://claude.ai) (Anthropic)**  
  AI pair programmer that helped design, debug, and iterate on the hook scripts.

- **[Ollama](https://ollama.com)**  
  Local AI model runner used during development for offline assistance and code review.

## License

MIT
