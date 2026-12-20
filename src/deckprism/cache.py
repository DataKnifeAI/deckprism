"""Disk cache plus a hard daily SimpleFIN request cap."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

DEFAULT_TTL_SECONDS = 6 * 60 * 60
DEFAULT_DAILY_CAP = 12
HARD_MAX_CAP = 24


class BudgetError(RuntimeError):
    pass


def daily_cap() -> int:
    raw = os.environ.get("DECKPRISM_DAILY_CAP", "").strip()
    if not raw:
        return DEFAULT_DAILY_CAP
    try:
        value = int(raw)
    except ValueError as exc:
        raise BudgetError("DECKPRISM_DAILY_CAP must be an integer") from exc
    if value < 1:
        raise BudgetError("DECKPRISM_DAILY_CAP must be >= 1")
    return min(value, HARD_MAX_CAP)


def cache_path(override: str | None = None) -> Path:
    if override:
        return Path(override).expanduser()
    env = os.environ.get("DECKPRISM_CACHE_FILE", "").strip()
    if env:
        return Path(env).expanduser()
    return Path.home() / ".cache" / "deckprism" / "accounts.json"


@dataclass
class CacheState:
    fetched_at: datetime | None
    payload: dict[str, Any] | None
    day: str
    requests: int
    txn_fetched_at: datetime | None = None
    txn_payload: dict[str, Any] | None = None
    txn_start: int | None = None
    txn_end: int | None = None

    @property
    def age_seconds(self) -> int | None:
        if self.fetched_at is None:
            return None
        return int((datetime.now(UTC) - self.fetched_at).total_seconds())

    @property
    def txn_age_seconds(self) -> int | None:
        if self.txn_fetched_at is None:
            return None
        return int((datetime.now(UTC) - self.txn_fetched_at).total_seconds())


def load_state(path: Path) -> CacheState:
    if not path.is_file():
        return CacheState(fetched_at=None, payload=None, day=_today(), requests=0)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return CacheState(fetched_at=None, payload=None, day=_today(), requests=0)
    if not isinstance(raw, dict):
        return CacheState(fetched_at=None, payload=None, day=_today(), requests=0)
    fetched = raw.get("fetched_at")
    fetched_at = None
    if fetched:
        try:
            fetched_at = datetime.fromisoformat(fetched)
        except (TypeError, ValueError):
            fetched_at = None
    day = raw.get("day") or _today()
    try:
        requests = int(raw.get("requests") or 0)
    except (TypeError, ValueError):
        requests = 0
    if day != _today():
        day = _today()
        requests = 0
    payload = raw.get("payload")
    if payload is not None and not isinstance(payload, dict):
        payload = None
    txn_payload = raw.get("txn_payload")
    if txn_payload is not None and not isinstance(txn_payload, dict):
        txn_payload = None
    txn_fetched = raw.get("txn_fetched_at")
    txn_fetched_at = None
    if txn_fetched:
        try:
            txn_fetched_at = datetime.fromisoformat(txn_fetched)
        except (TypeError, ValueError):
            txn_fetched_at = None
    try:
        txn_start_raw = raw.get("txn_start")
        txn_end_raw = raw.get("txn_end")
        txn_start = int(txn_start_raw) if txn_start_raw is not None else None
        txn_end = int(txn_end_raw) if txn_end_raw is not None else None
    except (TypeError, ValueError):
        txn_start = None
        txn_end = None
        txn_payload = None
    return CacheState(
        fetched_at=fetched_at,
        payload=payload,
        day=day,
        requests=requests,
        txn_fetched_at=txn_fetched_at,
        txn_payload=txn_payload,
        txn_start=txn_start,
        txn_end=txn_end,
    )


def save_state(path: Path, state: CacheState) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    body = {
        "fetched_at": state.fetched_at.isoformat() if state.fetched_at else None,
        "payload": state.payload,
        "day": state.day,
        "requests": state.requests,
        "txn_fetched_at": state.txn_fetched_at.isoformat() if state.txn_fetched_at else None,
        "txn_payload": state.txn_payload,
        "txn_start": state.txn_start,
        "txn_end": state.txn_end,
    }
    path.write_text(json.dumps(body), encoding="utf-8")
    os.chmod(path, 0o600)


def _today() -> str:
    return date.today().isoformat()
