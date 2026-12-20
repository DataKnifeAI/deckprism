"""Strip Access URL material from strings that leave the process."""

from __future__ import annotations

from urllib.parse import urlsplit


def secrets_from_access_url(access_url: str) -> list[str]:
    parts: list[str] = []
    trimmed = access_url.strip()
    if trimmed:
        parts.append(trimmed)
    split = urlsplit(trimmed)
    if split.password:
        parts.append(split.password)
    if split.username:
        parts.append(split.username)
    if split.username and split.password:
        parts.append(f"{split.username}:{split.password}")
    # Longest first so user:pass is removed before user.
    return sorted(set(parts), key=len, reverse=True)


def redact(text: str, access_url: str | None) -> str:
    if not text or not access_url:
        return text
    out = text
    for secret in secrets_from_access_url(access_url):
        if secret:
            out = out.replace(secret, "***")
    return out
