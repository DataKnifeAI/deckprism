# Deckprism architecture

**Deckprism** is the household product. SimpleFIN is the aggregator behind
it (`GET /accounts`, one-time claim POST) — not an AI product and has no
official MCP. Do not name the repo or an Authentik app after SimpleFIN.

GitHub / Authentik / MCP: `deckprism`. Gloss: glass in the deck that lights
the hold without opening it.

## Transport

| Consumers | Put the Access URL | Transport | Auth |
|-----------|-------------------|-----------|------|
| One laptop Hermes | 600 file next to that MCP | stdio subprocess | none (filtered env) |
| Hermes + Nojutsu (prd-apps) | Secret `deckprism` keys `access-url`, `mcp-token` | streamable HTTP ClusterIP `deckprism.deckprism.svc` | bearer `DECKPRISM_MCP_TOKEN` (Authentik-minted) |
| On nprd next to Bolster | nowhere | do not | — |
| Public `*.dataknife.net` | nowhere | do not (no HTTPRoute) | — |

v0 stdio still runs on a laptop. HTTP is ClusterIP on **prd-apps** so Nojutsu can call it in-cluster. Bind `0.0.0.0` requires a bearer. `/healthz` is unauthenticated. No claim on the listener.

## Tool allowlist

- `list_accounts`
- `get_balances` (default; `balances-only=1`)
- `get_transactions` (start **and** end; unix or ISO date; max 90 days)
- `healthcheck`

No claim, no categorize-write, no webhook, no sampling. Claim is
`deckprism claim` on a TTY: decode the setup token to a
`https://*.simplefin.org/simplefin/claim/...` URL, POST empty body, store
the Access URL. Never POST the token to a generic claim endpoint.

## Cache and budget

One household Access URL. Extra clients must share this cache; they do not
each hit `/accounts`. Default cap 12 requests/day, hard max 24 (Bridge
budget). Balances TTL 6 hours. Transaction windows reuse a 6h covering
cache (filter locally when the stored `[start, end)` contains the request).
At cap with no usable cache: fail closed. `GET /accounts` always sends
`version=2`. Errors/`sferrors` from the last payload surface on tools and
`healthcheck`.

## Secrets

Access URL lives in a 0600 file. Load refuses group- or world-readable
files. ClusterIP pods copy the kubelet secret (often 0640 under `fsGroup`)
onto `/tmp/deckprism/access-url` with `deckprism stage-secret` in an init
container; the MCP process never loads `/run/secrets` directly. Errors and
tool results go through a redactor. Tests assert the URL never appears in
output.

## Authentik

Issuer, not a cookie wall. Mint a machine token into the `deckprism`
Secret (`mcp-token`). One OAuth2/OIDC client per consumer later. Do not
Traefik ForwardAuth `/mcp`. Do not name the app or slug Friday. Mint on a
narrow role, not `authentik Admins`. Do not publish the feed on
`*.dataknife.net`. Nojutsu talks to `http://deckprism.deckprism.svc.cluster.local/mcp`.
