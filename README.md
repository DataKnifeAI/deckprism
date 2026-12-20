# Deckprism

**Deckprism** — glass in the deck that lights the hold without opening it.
Household read-only bank window (SimpleFIN) for Hermes and other local apps.

Sister household surface to [Nojutsu](https://github.com/DataKnifeAI/nojutsu)
(people-first) and [DockFire](https://github.com/DataKnifeAI/dockfire)
(ops-first). Deckprism is the bank window: one Access URL, a shared cache,
and read tools. Goals and budgets stay in the apps.

This is not a dashboard, not a Bolster peel, and not `simplefin-mcp`.

## Status

v0 is **stdio MCP** on the machine that holds the secret. When Nojutsu
needs the feed, **streamable HTTP** runs as a ClusterIP on prd-apps
(`http://deckprism.deckprism.svc.cluster.local/mcp`) with a bearer. The
feed stays off `*.dataknife.net` (no HTTPRoute) and off nprd-apps.

GitHub: <https://github.com/DataKnifeAI/deckprism>
GitLab mirror: <https://gitlab.com/dk-raas/dkai/tools/deckprism>

## Tools

| Tool | Job |
|------|-----|
| `list_accounts` | ids, names, institutions |
| `get_balances` | default path; `balances-only=1` on the wire |
| `get_transactions` | start **and** end (unix or `YYYY-MM-DD`); max 90 days; 6h covering cache |
| `healthcheck` | cache age, remaining daily budget, last SimpleFIN errors, credential file |

No claim, pay, transfer, categorize-write, webhook, or sampling.

## Claim (human CLI)

The Access URL is a password. Claim from a terminal on this box:

```bash
pip install -e .
# Setup token from SimpleFIN Bridge → Apps → create (base64 claim URL), stdin only:
deckprism claim
# Already have an Access URL:
deckprism claim --access-url-stdin
```

Writes `~/.config/deckprism/access_url` mode 600 (or
`$DECKPRISM_ACCESS_URL_FILE`). Never pass the URL as a flag, in
`config.yaml`, or in chat. Revoke on the Bridge when done.

## Hermes (stdio)

```yaml
mcp_servers:
  deckprism:
    command: "deckprism"
    args: ["serve"]
    sampling:
      enabled: false
```

Point the session at a **local** model if tool results must stay on-box.
Restart Hermes to discover `mcp_deckprism_*`.

## Cluster (Nojutsu)

ClusterIP only. After Harbor publish:

```bash
# once per cluster: copy the Harbor pull secret
kubectl -n nojutsu get secret harbor-registry-secret -o yaml \
  | sed 's/namespace: nojutsu/namespace: deckprism/' \
  | kubectl apply -f -

# Access URL file (mode 600) and a bearer file named mcp-token. Never commit.
kubectl -n deckprism create secret generic deckprism \
  --from-file=access-url \
  --from-file=mcp-token
```

Nojutsu calls `http://deckprism.deckprism.svc.cluster.local/mcp` with
`Authorization: Bearer`. `deckprism serve --http` never exposes claim.

## Related

| Project | Role |
|---------|------|
| [nojutsu](https://github.com/DataKnifeAI/nojutsu) | Household home center |
| [dockfire](https://github.com/DataKnifeAI/dockfire) | Homelab services and health |

## License

Apache-2.0 — see [LICENSE](LICENSE).
