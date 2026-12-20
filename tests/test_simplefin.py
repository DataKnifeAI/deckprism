import pytest

from deckprism.simplefin import SimplefinError, fetch_accounts, summarize_accounts

URL = "https://user:pass-token@bridge.example/simplefin"


class FakeResponse:
    def __init__(self, status_code, payload=None, text=""):
        self.status_code = status_code
        self._payload = payload
        self.text = text

    def json(self):
        if self._payload is None:
            raise ValueError("not json")
        return self._payload


class FakeClient:
    def __init__(self, response, captured):
        self._response = response
        self.captured = captured

    def get(self, url, params=None, auth=None):
        self.captured["url"] = url
        self.captured["params"] = params
        self.captured["auth"] = auth
        return self._response

    def close(self):
        pass


def test_fetch_balances_only_and_auth():
    captured = {}
    client = FakeClient(
        FakeResponse(200, {"accounts": [], "errors": []}),
        captured,
    )
    payload = fetch_accounts(URL, balances_only=True, client=client)
    assert payload["accounts"] == []
    assert captured["params"]["balances-only"] == "1"
    assert captured["params"]["version"] == "2"
    assert captured["auth"] == ("user", "pass-token")
    assert captured["url"].endswith("/accounts")


def test_zero_start_and_end_are_sent():
    captured = {}
    client = FakeClient(FakeResponse(200, {"accounts": [], "errors": []}), captured)
    fetch_accounts(URL, balances_only=False, start=0, end=0, client=client)
    assert captured["params"]["start-date"] == "0"
    assert captured["params"]["end-date"] == "0"


def test_403_does_not_include_url():
    client = FakeClient(FakeResponse(403), {})
    with pytest.raises(SimplefinError, match="403") as exc:
        fetch_accounts(URL, client=client)
    assert "pass-token" not in str(exc.value)
    assert URL not in str(exc.value)


def test_summarize_strips_balances_when_asked():
    payload = {
        "accounts": [
            {
                "id": "1",
                "name": "Checking",
                "org": {"name": "Example Bank"},
                "currency": "USD",
                "balance": "12.00",
            }
        ],
        "errors": ["quota warning"],
        "sferrors": [{"code": "quota", "description": "slow down"}],
    }
    listed = summarize_accounts(payload, include_balances=False)
    assert "balance" not in listed["accounts"][0]
    assert listed["accounts"][0]["institution"] == "Example Bank"
    assert listed["errors"] == ["quota warning"]
    assert listed["sferrors"][0]["code"] == "quota"
    bal = summarize_accounts(payload, include_balances=True)
    assert bal["accounts"][0]["balance"] == "12.00"
