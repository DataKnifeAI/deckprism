from datetime import UTC, datetime

import pytest

from deckprism.cache import CacheState, save_state
from deckprism.secrets import store_access_url
from deckprism.server import registered_tool_names
from deckprism.tools import TOOL_NAMES, ToolError, get_transactions, healthcheck, list_accounts

URL = "https://user:pass-token@bridge.example/simplefin"


def test_allowlist_has_no_claim():
    assert "claim" not in " ".join(TOOL_NAMES)
    assert "claim_access_url" not in TOOL_NAMES
    assert registered_tool_names() == TOOL_NAMES
    assert set(TOOL_NAMES) == {
        "list_accounts",
        "get_balances",
        "get_transactions",
        "healthcheck",
    }


def test_transactions_require_window():
    with pytest.raises(ToolError, match="start and end"):
        get_transactions("", "")


def test_transactions_reject_window_over_90_days():
    with pytest.raises(ToolError, match="90 days"):
        get_transactions("2026-01-01", "2026-04-02")


def test_transactions_use_covering_cache_without_http(tmp_path, monkeypatch):
    cred = tmp_path / "access_url"
    cache = tmp_path / "accounts.json"
    store_access_url(URL, cred)
    save_state(
        cache,
        CacheState(
            fetched_at=datetime.now(UTC),
            payload={"accounts": [], "errors": []},
            day=datetime.now(UTC).date().isoformat(),
            requests=1,
            txn_fetched_at=datetime.now(UTC),
            txn_start=1_700_000_000,
            txn_end=1_700_864_000,
            txn_payload={
                "accounts": [
                    {
                        "id": "a1",
                        "name": "Checking",
                        "transactions": [
                            {"id": "in", "posted": 1_700_100_000, "amount": "1.00"},
                            {"id": "out", "posted": 1_700_900_000, "amount": "2.00"},
                        ],
                    }
                ],
                "errors": [],
            },
        ),
    )
    monkeypatch.setenv("DECKPRISM_ACCESS_URL_FILE", str(cred))
    monkeypatch.setenv("DECKPRISM_CACHE_FILE", str(cache))

    def boom(*_args, **_kwargs):
        raise AssertionError("must not hit SimpleFIN when txn cache covers the window")

    monkeypatch.setattr("deckprism.tools.fetch_accounts", boom)
    listed = get_transactions("1700100000", "1700200000")
    ids = [t["id"] for t in listed["accounts"][0]["transactions"]]
    assert ids == ["in"]
    assert listed["errors"] == []
    assert listed["undated"] == []


def test_undated_transactions_are_kept(tmp_path, monkeypatch):
    cred = tmp_path / "access_url"
    cache = tmp_path / "accounts.json"
    store_access_url(URL, cred)
    save_state(
        cache,
        CacheState(
            fetched_at=datetime.now(UTC),
            payload={"accounts": [], "errors": []},
            day=datetime.now(UTC).date().isoformat(),
            requests=1,
            txn_fetched_at=datetime.now(UTC),
            txn_start=1_700_000_000,
            txn_end=1_700_864_000,
            txn_payload={
                "accounts": [
                    {
                        "id": "a1",
                        "name": "Checking",
                        "transactions": [
                            {"id": "in", "posted": 1_700_100_000, "amount": "1.00"},
                            {"id": "pending", "posted": None, "amount": "3.00"},
                            {"id": "bad", "posted": "soon", "amount": "4.00"},
                        ],
                    }
                ],
                "errors": [],
            },
        ),
    )
    monkeypatch.setenv("DECKPRISM_ACCESS_URL_FILE", str(cred))
    monkeypatch.setenv("DECKPRISM_CACHE_FILE", str(cache))
    monkeypatch.setattr(
        "deckprism.tools.fetch_accounts",
        lambda *_a, **_k: (_ for _ in ()).throw(AssertionError("no http")),
    )
    listed = get_transactions("1700100000", "1700200000")
    assert [t["id"] for t in listed["accounts"][0]["transactions"]] == ["in"]
    assert [t["id"] for t in listed["undated"]] == ["pending", "bad"]


def test_list_accounts_uses_cache_without_http(tmp_path, monkeypatch):
    cred = tmp_path / "access_url"
    cache = tmp_path / "accounts.json"
    store_access_url(URL, cred)
    save_state(
        cache,
        CacheState(
            fetched_at=datetime.now(UTC),
            payload={
                "accounts": [
                    {
                        "id": "a1",
                        "name": "Checking",
                        "org": {"name": "Example"},
                        "balance": "1.00",
                    }
                ],
                "errors": [],
            },
            day=datetime.now(UTC).date().isoformat(),
            requests=1,
        ),
    )
    monkeypatch.setenv("DECKPRISM_ACCESS_URL_FILE", str(cred))
    monkeypatch.setenv("DECKPRISM_CACHE_FILE", str(cache))

    def boom(*_args, **_kwargs):
        raise AssertionError("must not hit SimpleFIN when cache is fresh")

    monkeypatch.setattr("deckprism.tools.fetch_accounts", boom)
    listed = list_accounts()
    assert listed["accounts"][0]["name"] == "Checking"
    assert "balance" not in listed["accounts"][0]
    blob = str(listed)
    assert "pass-token" not in blob
    assert URL not in blob


def test_healthcheck_paths_not_secret(tmp_path, monkeypatch):
    cred = tmp_path / "access_url"
    cache = tmp_path / "accounts.json"
    store_access_url(URL, cred)
    monkeypatch.setenv("DECKPRISM_ACCESS_URL_FILE", str(cred))
    monkeypatch.setenv("DECKPRISM_CACHE_FILE", str(cache))
    status = healthcheck()
    assert status["credential_present"] is True
    assert status["daily_cap"] == 12
    assert "pass-token" not in str(status)
    assert "claim" not in status["tools"]
