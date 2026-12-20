from datetime import UTC, datetime, timedelta

from deckprism.cache import CacheState, load_state, save_state


def test_load_missing_is_empty(tmp_path):
    state = load_state(tmp_path / "missing.json")
    assert state.payload is None
    assert state.requests == 0


def test_save_roundtrip(tmp_path):
    path = tmp_path / "accounts.json"
    fetched = datetime.now(UTC)
    save_state(
        path,
        CacheState(fetched_at=fetched, payload={"accounts": []}, day="2099-01-01", requests=3),
    )
    loaded = load_state(path)
    # Stale day resets the counter.
    assert loaded.requests == 0
    assert loaded.payload == {"accounts": []}


def test_age_seconds(tmp_path):
    path = tmp_path / "accounts.json"
    fetched = datetime.now(UTC) - timedelta(hours=1)
    save_state(
        path,
        CacheState(
            fetched_at=fetched,
            payload={"ok": True},
            day=datetime.now(UTC).date().isoformat(),
            requests=1,
        ),
    )
    loaded = load_state(path)
    assert loaded.age_seconds is not None
    assert loaded.age_seconds >= 3600
