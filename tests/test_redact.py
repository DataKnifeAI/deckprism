from deckprism.redact import redact


def test_redact_strips_userinfo_and_password():
    url = "https://abc:super-secret-token@bridge.example/simplefin"
    leaked = f"failed GET {url} password=super-secret-token user=abc"
    out = redact(leaked, url)
    assert "super-secret-token" not in out
    assert "abc:super-secret-token" not in out
    assert url not in out
    assert "***" in out
