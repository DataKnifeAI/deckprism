import base64

import pytest

from deckprism.secrets import SecretError, claim_url_from_setup_token


def test_decodes_https_simplefin_claim_url():
    url = "https://beta-bridge.simplefin.org/simplefin/claim/DEMO-TEST"
    token = base64.b64encode(url.encode()).decode()
    assert claim_url_from_setup_token(token) == url


def test_rejects_non_simplefin_host():
    token = base64.b64encode(b"https://evil.example/simplefin/claim/x").decode()
    with pytest.raises(SecretError, match="SimpleFIN"):
        claim_url_from_setup_token(token)


def test_rejects_non_base64():
    with pytest.raises(SecretError, match="claim URL"):
        claim_url_from_setup_token("not-a-token!!!")


def test_rejects_non_https():
    token = base64.b64encode(b"http://bridge.simplefin.org/simplefin/claim/x").decode()
    with pytest.raises(SecretError, match="https"):
        claim_url_from_setup_token(token)
