"""MCP tool handlers. No claim tool."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from deckprism.cache import (
    BudgetError,
    CacheState,
    cache_path,
    daily_cap,
    load_state,
    save_state,
)
from deckprism.redact import redact
from deckprism.secrets import SecretError, access_url_path, load_access_url
from deckprism.simplefin import SimplefinError, fetch_accounts, summarize_accounts

TOOL_NAMES = (
    "list_accounts",
    "get_balances",
    "get_transactions",
    "healthcheck",
)

TTL_SECONDS = 6 * 60 * 60


class ToolError(RuntimeError):
    pass


def _safe_error(exc: BaseException, access_url: str | None) -> str:
    return redact(str(exc), access_url)


def _snapshot(
    *,
    balances_only: bool,
    start: str | None = None,
    end: str | None = None,
    force: bool = False,
) -> tuple[dict[str, Any], CacheState, str]:
    path = cache_path()
    state = load_state(path)
    try:
        access_url = load_access_url()
    except SecretError as exc:
        raise ToolError(str(exc)) from exc

    fresh = (
        not force
        and balances_only
        and start is None
        and end is None
        and state.payload is not None
        and state.age_seconds is not None
        and state.age_seconds < TTL_SECONDS
    )
    if fresh:
        return state.payload, state, access_url

    cap = daily_cap()
    if state.requests >= cap:
        if state.payload is not None and balances_only and start is None:
            return state.payload, state, access_url
        raise ToolError(f"Daily SimpleFIN budget exhausted ({cap}/{cap})")

    try:
        payload = fetch_accounts(
            access_url,
            balances_only=balances_only,
            start=start,
            end=end,
        )
    except (SimplefinError, BudgetError) as exc:
        raise ToolError(_safe_error(exc, access_url)) from None

    if balances_only and start is None and end is None:
        state.payload = payload
        state.fetched_at = datetime.now(UTC)
    state.requests += 1
    save_state(path, state)
    return payload, state, access_url


def list_accounts() -> dict[str, Any]:
    payload, _, access_url = _snapshot(balances_only=True)
    return redact_payload(summarize_accounts(payload, include_balances=False), access_url)


def get_balances() -> dict[str, Any]:
    payload, _, _ = _snapshot(balances_only=True)
    return summarize_accounts(payload, include_balances=True)


def get_transactions(start: str, end: str) -> dict[str, Any]:
    if not start or not end:
        raise ToolError("get_transactions requires start and end (unix seconds or ISO date)")
    payload, _, access_url = _snapshot(balances_only=False, start=start, end=end)
    accounts = []
    for item in payload.get("accounts") or []:
        if not isinstance(item, dict):
            continue
        txns = item.get("transactions") or []
        accounts.append(
            {
                "id": item.get("id"),
                "name": item.get("name"),
                "transactions": txns,
            }
        )
    return redact_payload({"accounts": accounts}, access_url)


def healthcheck() -> dict[str, Any]:
    path = cache_path()
    state = load_state(path)
    cred_path = access_url_path()
    present = cred_path.is_file()
    cap = daily_cap()
    remaining = max(cap - state.requests, 0)
    return {
        "credential_file": str(cred_path),
        "credential_present": present,
        "cache_age_seconds": state.age_seconds,
        "requests_today": state.requests,
        "daily_cap": cap,
        "remaining": remaining,
        "tools": list(TOOL_NAMES),
    }


def redact_payload(payload: dict[str, Any], access_url: str) -> dict[str, Any]:
    # JSON round-trip through redact on string values only happens in tests;
    # keep a shallow walk so nested strings cannot leak userinfo.
    out: dict[str, Any] = {}
    for key, value in payload.items():
        if isinstance(value, str):
            out[key] = redact(value, access_url)
        elif isinstance(value, dict):
            out[key] = redact_payload(value, access_url)
        elif isinstance(value, list):
            out[key] = [
                redact_payload(v, access_url)
                if isinstance(v, dict)
                else redact(v, access_url)
                if isinstance(v, str)
                else v
                for v in value
            ]
        else:
            out[key] = value
    return out
