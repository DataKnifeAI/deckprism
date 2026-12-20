"""Access URL file: mode 600, never printed."""

from __future__ import annotations

import base64
import binascii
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


def stage_access_url(src: Path | str, dest: Path | str) -> Path:
    """Copy a kubelet secret file onto dest at mode 600. Load stays strict."""
    source = Path(src).expanduser()
    target = Path(dest).expanduser()
    if not source.is_file():
        raise SecretError(f"Access URL file missing: {source}")
    text = source.read_text(encoding="utf-8").strip()
    return store_access_url(text, target)


def store_access_url(access_url: str, path: Path | None = None) -> Path:
    _validate_access_url(access_url)
    target = path or access_url_path()
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(access_url.strip() + "\n")
    os.chmod(target, 0o600)
    return target


def claim_url_from_setup_token(token: str) -> str:
    text = token.strip()
    if not text:
        raise SecretError("setup token is empty")
    try:
        padded = text + ("=" * ((4 - len(text) % 4) % 4))
        raw = base64.b64decode(padded, validate=True).decode("utf-8").strip()
    except (ValueError, UnicodeDecodeError, binascii.Error) as exc:
        raise SecretError("setup token is not a SimpleFIN claim URL") from exc
    split = urlsplit(raw)
    host = (split.hostname or "").lower()
    if split.scheme != "https":
        raise SecretError("claim URL must be https")
    if not host.endswith(".simplefin.org") and host != "simplefin.org":
        raise SecretError("claim host is not SimpleFIN")
    if "/simplefin/claim" not in split.path:
        raise SecretError("setup token is not a SimpleFIN claim URL")
    return raw


def _validate_access_url(access_url: str) -> None:
    split = urlsplit(access_url.strip())
    if split.scheme not in {"https", "http"}:
        raise SecretError("Access URL must be http(s)")
    if not split.hostname:
        raise SecretError("Access URL host missing")
    if not split.username or not split.password:
        raise SecretError("Access URL must include userinfo")
