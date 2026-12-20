"""Access URL file: mode 600, never printed."""

from __future__ import annotations

import os
import stat
from pathlib import Path
from urllib.parse import urlsplit

DEFAULT_REL = Path(".config/deckprism/access_url")
CLAIM_URL = "https://bridge.simplefin.org/simplefin/claim"


class SecretError(RuntimeError):
    pass


def access_url_path(override: str | None = None) -> Path:
    if override:
        return Path(override).expanduser()
    env = os.environ.get("DECKPRISM_ACCESS_URL_FILE", "").strip()
    if env:
        return Path(env).expanduser()
    return Path.home() / DEFAULT_REL


def load_access_url(path: Path | None = None) -> str:
    target = path or access_url_path()
    if not target.is_file():
        raise SecretError(f"Access URL file missing: {target}")
    mode = target.stat().st_mode
    if mode & (stat.S_IRWXG | stat.S_IRWXO):
        raise SecretError(f"Access URL file must be mode 600 or stricter: {target}")
    text = target.read_text(encoding="utf-8").strip()
    if not text:
        raise SecretError("Access URL file is empty")
    _validate_access_url(text)
    return text


def store_access_url(access_url: str, path: Path | None = None) -> Path:
    _validate_access_url(access_url)
    target = path or access_url_path()
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(access_url.strip() + "\n")
    os.chmod(target, 0o600)
    return target


def _validate_access_url(access_url: str) -> None:
    split = urlsplit(access_url.strip())
    if split.scheme not in {"https", "http"}:
        raise SecretError("Access URL must be http(s)")
    if not split.hostname:
        raise SecretError("Access URL host missing")
    if not split.username or not split.password:
        raise SecretError("Access URL must include userinfo")
