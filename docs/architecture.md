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
| Hermes + other local apps | one household Secret | streamable HTTP on loopback, then LAN | per-app bearer from Authentik |
| On nprd next to Bolster | nowhere | do not | — |

v0 is the stdio row. HTTP is not in this tree yet.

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

Access URL lives in a 0600 file. Load refuses a world-readable file. Errors
and tool results go through a redactor. Tests assert the URL never appears
in output.

## Authentik (later)

Issuer, not a cookie wall. One OAuth2/OIDC client per consumer. Scopes
`balances` | `transactions` | `holdings`. Do not Traefik ForwardAuth `/mcp`.
Do not name the app or slug Friday. Mint on a narrow role, not
`authentik Admins`. Do not publish the feed on `*.dataknife.net`.
