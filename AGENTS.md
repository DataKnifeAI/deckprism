# Agent instructions

Deckprism: glass in the deck that lights the hold without opening it —
household read-only bank window (SimpleFIN) for Hermes and other local apps.

Follow org defaults: https://github.com/DataKnifeAI/.github/blob/main/AGENTS.md
Shared skills: https://github.com/DataKnifeAI/agent-skills

Do not add vendor-only instruction files (`CLAUDE.md`, `.cursorrules`, Copilot
copies, Cursor `.mdc`).

- Access URL is a password. Never commit it, a live `.env`, or logs that print it.
- Do not add pay, transfer, or claim MCP tools on a network listener.
- Claim stays a human CLI on the box that owns the secret.
- Keep the feed off nprd-apps, Bolster, and `*.dataknife.net` (ClusterIP, no HTTPRoute).
- GitLab mirror: `dk-raas/dkai/tools/deckprism`. GitHub owns lint/test/review; GitLab owns Harbor + kubectl on prd-apps.
