import os
import stat

import pytest

from deckprism.secrets import SecretError, load_access_url, stage_access_url, store_access_url

URL = "https://user:pass-token@bridge.example/simplefin"


def test_store_and_load_mode_600(tmp_path):
    path = tmp_path / "access_url"
    store_access_url(URL, path)
    mode = path.stat().st_mode
    assert stat.S_IMODE(mode) == 0o600
    assert load_access_url(path) == URL
    assert path.read_text().strip() == URL


def test_load_refuses_group_readable(tmp_path):
    path = tmp_path / "access_url"
    path.write_text(URL + "\n", encoding="utf-8")
    os.chmod(path, 0o640)
    with pytest.raises(SecretError, match="mode 600"):
        load_access_url(path)


def test_store_rejects_missing_userinfo(tmp_path):
    with pytest.raises(SecretError, match="userinfo"):
        store_access_url("https://bridge.example/simplefin", tmp_path / "access_url")


def test_stage_rewrites_group_readable_to_mode_600(tmp_path):
    src = tmp_path / "secret" / "access-url"
    src.parent.mkdir()
    src.write_text(URL + "\n", encoding="utf-8")
    os.chmod(src, 0o640)
    dest = tmp_path / "runtime" / "access-url"
    out = stage_access_url(src, dest)
    assert out == dest.resolve()
    assert stat.S_IMODE(dest.stat().st_mode) == 0o600
    assert load_access_url(dest) == URL
    with pytest.raises(SecretError, match="mode 600"):
        load_access_url(src)
