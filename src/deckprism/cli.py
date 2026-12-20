"""Claim from a TTY; serve stdio MCP. Access URL is never a flag."""

from __future__ import annotations

import argparse
import getpass
import sys
from pathlib import Path

import httpx

from deckprism.secrets import (
    SecretError,
    access_url_path,
    claim_url_from_setup_token,
    store_access_url,
)
from deckprism.tools import ToolError, healthcheck


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="deckprism",
        description="Household read-only bank window (SimpleFIN) as stdio MCP.",
    )
    sub = parser.add_subparsers(dest="cmd")

    serve = sub.add_parser("serve", help="stdio MCP (default)")
    serve.set_defaults(cmd="serve")

    claim = sub.add_parser("claim", help="write Access URL from stdin (TTY)")
    claim.add_argument(
        "--access-url-stdin",
        action="store_true",
        help="stdin is an already-claimed Access URL, not a setup token",
    )
    claim.add_argument("--file", help="override Access URL path")

    health = sub.add_parser("health", help="print cache/budget status")
    health.set_defaults(cmd="health")

    args = parser.parse_args(argv)
    cmd = args.cmd or "serve"
    if cmd == "serve":
        from deckprism.server import run

        run()
        return 0
    if cmd == "health":
        try:
            status = healthcheck()
        except ToolError as exc:
            print(exc, file=sys.stderr)
            return 1
        for key, value in status.items():
            print(f"{key}: {value}")
        return 0
    if cmd == "claim":
        return _claim(access_url_stdin=args.access_url_stdin, file=args.file)
    parser.print_help()
    return 2


def _claim(*, access_url_stdin: bool, file: str | None) -> int:
    if sys.stdin.isatty():
        prompt = "Access URL (hidden): " if access_url_stdin else "Setup token (hidden): "
        raw = getpass.getpass(prompt)
    else:
        raw = sys.stdin.read()
    token = raw.strip()
    if not token:
        print("empty input", file=sys.stderr)
        return 2
    path = Path(file).expanduser() if file else access_url_path()
    try:
        if access_url_stdin:
            access_url = token
        else:
            access_url = _post_claim(token)
        store_access_url(access_url, path)
    except (SecretError, httpx.HTTPError, ValueError) as exc:
        print(type(exc).__name__, file=sys.stderr)
        return 1
    print(f"wrote {path} mode 600")
    return 0


def _post_claim(setup_token: str) -> str:
    claim_url = claim_url_from_setup_token(setup_token)
    response = httpx.post(
        claim_url,
        content=b"",
        headers={"Content-Length": "0"},
        timeout=30.0,
    )
    if response.status_code >= 400:
        raise ValueError(f"claim HTTP {response.status_code}")
    return response.text.strip()


if __name__ == "__main__":
    raise SystemExit(main())
