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
from deckprism.window import MAX_RANGE_SECONDS, WindowError, unix_window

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


def _load() -> tuple[CacheState, str]:
    try:
        access_url = load_access_url()
    except SecretError as exc:
        raise ToolError(str(exc)) from exc
    return load_state(cache_path()), access_url


def _budget_or_stale(state: CacheState, *, can_stale: bool) -> None:
    cap = daily_cap()
    if state.requests < cap:
        return
    if can_stale:
        return
    raise ToolError(f"Daily SimpleFIN budget exhausted ({cap}/{cap})")


def _fetch(access_url: str, state: CacheState, **kwargs: Any) -> dict[str, Any]:
    cap = daily_cap()
    if state.requests >= cap:
        raise ToolError(f"Daily SimpleFIN budget exhausted ({cap}/{cap})")
    try:
        payload = fetch_accounts(access_url, **kwargs)
    except (SimplefinError, BudgetError) as exc:
        raise ToolError(_safe_error(exc, access_url)) from None
    state.requests += 1
    save_state(cache_path(), state)
    return payload


def _snapshot() -> tuple[dict[str, Any], CacheState, str]:
    state, access_url = _load()
    fresh = (
        state.payload is not None
        and state.age_seconds is not None
        and state.age_seconds < TTL_SECONDS
    )
    if fresh:
        return state.payload, state, access_url

    if state.requests >= daily_cap() and state.payload is not None:
        return state.payload, state, access_url

    payload = _fetch(access_url, state, balances_only=True)
    state.payload = payload
    state.fetched_at = datetime.now(UTC)
    save_state(cache_path(), state)
    return payload, state, access_url


def _txn_covers(state: CacheState, start: int, end: int) -> bool:
    if state.txn_payload is None or state.txn_start is None or state.txn_end is None:
        return False
    if state.txn_age_seconds is None or state.txn_age_seconds >= TTL_SECONDS:
        if state.requests < daily_cap():
            return False
    return state.txn_start <= start and end <= state.txn_end


def _filter_txns(payload: dict[str, Any], start: int, end: int) -> dict[str, Any]:
    accounts = []
    undated: list[dict[str, Any]] = []
    for item in payload.get("accounts") or []:
        if not isinstance(item, dict):
            continue
        kept = []
        for txn in item.get("transactions") or []:
            if not isinstance(txn, dict):
                continue
            posted_raw = txn.get("posted")
            if posted_raw is None or posted_raw == "":
                undated.append(txn)
                continue
            try:
                posted = int(posted_raw)
            except (TypeError, ValueError):
                undated.append(txn)
                continue
            if start <= posted < end:
                kept.append(txn)
        accounts.append(
            {
                "id": item.get("id"),
                "name": item.get("name"),
                "transactions": kept,
            }
        )
    return {
        "accounts": accounts,
        "undated": undated,
        "errors": list(payload.get("errors") or []),
        "sferrors": list(payload.get("sferrors") or payload.get("errlist") or []),
    }


def list_accounts() -> dict[str, Any]:
    payload, _, access_url = _snapshot()
    return redact_payload(summarize_accounts(payload, include_balances=False), access_url)


def get_balances() -> dict[str, Any]:
    payload, _, access_url = _snapshot()
    return redact_payload(summarize_accounts(payload, include_balances=True), access_url)


def get_transactions(start: str, end: str) -> dict[str, Any]:
    if not start or not end:
        raise ToolError("get_transactions requires start and end (unix seconds or ISO date)")
    try:
        start_ts, end_ts = unix_window(start, end)
    except WindowError as exc:
        raise ToolError(str(exc)) from exc

    state, access_url = _load()
    stale_cover = (
        _txn_covers(state, start_ts, end_ts)
        and state.txn_age_seconds is not None
        and state.txn_age_seconds >= TTL_SECONDS
        and state.requests >= daily_cap()
    )
    if _txn_covers(state, start_ts, end_ts) and (
        state.txn_age_seconds is not None and state.txn_age_seconds < TTL_SECONDS
    ):
        assert state.txn_payload is not None
        return redact_payload(_filter_txns(state.txn_payload, start_ts, end_ts), access_url)
    if stale_cover:
        assert state.txn_payload is not None
        body = _filter_txns(state.txn_payload, start_ts, end_ts)
        body["stale"] = True
        return redact_payload(body, access_url)

    _budget_or_stale(state, can_stale=False)
    fetch_start, fetch_end = start_ts, end_ts
    if state.txn_start is not None and state.txn_end is not None:
        union_s = min(state.txn_start, start_ts)
        union_e = max(state.txn_end, end_ts)
        if union_e - union_s <= MAX_RANGE_SECONDS:
            fetch_start, fetch_end = union_s, union_e
    payload = _fetch(
        access_url,
        state,
        balances_only=False,
        start=fetch_start,
        end=fetch_end,
    )
    state.txn_payload = payload
    state.txn_fetched_at = datetime.now(UTC)
    state.txn_start = fetch_start
    state.txn_end = fetch_end
    save_state(cache_path(), state)
    return redact_payload(_filter_txns(payload, start_ts, end_ts), access_url)


def healthcheck() -> dict[str, Any]:
    path = cache_path()
    state = load_state(path)
    cred_path = access_url_path()
    present = cred_path.is_file()
    cap = daily_cap()
    remaining = max(cap - state.requests, 0)
    errors: list[Any] = []
    for blob in (state.payload, state.txn_payload):
        if not blob:
            continue
        errors.extend(blob.get("errors") or [])
        errors.extend(blob.get("sferrors") or blob.get("errlist") or [])
    if present:
        try:
            access_url = load_access_url(cred_path)
            errors = redact_payload({"last_errors": errors}, access_url)["last_errors"]
        except SecretError:
            pass
    return {
        "credential_file": str(cred_path),
        "credential_present": present,
        "cache_age_seconds": state.age_seconds,
        "txn_cache_age_seconds": state.txn_age_seconds,
        "requests_today": state.requests,
        "daily_cap": cap,
        "remaining": remaining,
        "last_errors": errors,
        "tools": list(TOOL_NAMES),
    }


def redact_payload(payload: dict[str, Any], access_url: str) -> dict[str, Any]:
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
