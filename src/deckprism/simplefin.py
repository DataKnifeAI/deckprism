"""Read-only SimpleFIN GET /accounts. Access URL never logged."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any
from urllib.parse import urlsplit

import httpx

from deckprism.redact import redact

DEFAULT_TIMEOUT = 30.0


class SimplefinError(RuntimeError):
    pass


def accounts_url(access_url: str) -> str:
    return access_url.rstrip("/") + "/accounts"


def fetch_accounts(
    access_url: str,
    *,
    balances_only: bool = True,
    start: str | int | None = None,
    end: str | int | None = None,
    client: httpx.Client | None = None,
) -> dict[str, Any]:
    split = urlsplit(access_url)
    params: dict[str, str] = {"version": "2"}
    if balances_only:
        params["balances-only"] = "1"
    if start is not None:
        params["start-date"] = str(start)
    if end is not None:
        params["end-date"] = str(end)
    url = accounts_url(access_url)
    own = client is None
    http = client or httpx.Client(timeout=DEFAULT_TIMEOUT)
    try:
        response = http.get(
            url,
            params=params,
            auth=(split.username or "", split.password or ""),
        )
    except httpx.HTTPError as exc:
        raise SimplefinError(redact(str(exc), access_url)) from None
    finally:
        if own:
            http.close()
    if response.status_code == 403:
        raise SimplefinError("SimpleFIN 403 — token revoked; claim a new setup token")
    if response.status_code == 402:
        raise SimplefinError("SimpleFIN 402 — Bridge payment required")
    if response.status_code >= 400:
        raise SimplefinError(f"SimpleFIN HTTP {response.status_code}")
    try:
        payload = response.json()
    except ValueError as exc:
        raise SimplefinError("SimpleFIN response was not JSON") from exc
    if not isinstance(payload, dict):
        raise SimplefinError("SimpleFIN response was not an object")
    return payload


def summarize_accounts(payload: Mapping[str, Any], *, include_balances: bool) -> dict[str, Any]:
    accounts = []
    for item in payload.get("accounts") or []:
        if not isinstance(item, dict):
            continue
        org = item.get("org") if isinstance(item.get("org"), dict) else {}
        row: dict[str, Any] = {
            "id": item.get("id"),
            "name": item.get("name"),
            "institution": org.get("name") or org.get("domain"),
            "currency": item.get("currency"),
        }
        if include_balances:
            row["balance"] = item.get("balance")
            row["available_balance"] = item.get("available-balance")
            row["balance_date"] = item.get("balance-date")
        accounts.append(row)
    return {
        "accounts": accounts,
        "errors": list(payload.get("errors") or []),
        "sferrors": list(payload.get("sferrors") or payload.get("errlist") or []),
    }
