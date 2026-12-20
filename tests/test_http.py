from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from deckprism.http import BearerGate, bind_requires_token, create_http_app, mcp_tokens


def _tiny(tokens: frozenset[str], require: bool) -> Starlette:
    async def ok(_request):
        return JSONResponse({"ok": True})

    return Starlette(
        routes=[
            Route("/healthz", ok, methods=["GET"]),
            Route("/mcp", ok, methods=["POST"]),
        ],
        middleware=[Middleware(BearerGate, tokens=tokens, require=require)],
    )


def test_loopback_does_not_require_token() -> None:
    assert bind_requires_token("127.0.0.1") is False
    assert bind_requires_token("0.0.0.0") is True


def test_mcp_tokens_split(monkeypatch) -> None:
    monkeypatch.setenv("DECKPRISM_MCP_TOKEN", "alpha, beta")
    assert mcp_tokens() == frozenset({"alpha", "beta"})


def test_loopback_mcp_ok_without_token() -> None:
    client = TestClient(_tiny(frozenset(), require=False))
    response = client.post("/mcp")
    assert response.status_code == 200


def test_cluster_mcp_401_without_token() -> None:
    client = TestClient(_tiny(frozenset(), require=True))
    response = client.post("/mcp")
    assert response.status_code == 401
    assert "unauthorized" in response.text


def test_healthz_skips_bearer() -> None:
    client = TestClient(_tiny(frozenset({"secret"}), require=True))
    response = client.get("/healthz")
    assert response.status_code == 200


def test_wrong_token_401() -> None:
    client = TestClient(_tiny(frozenset({"secret"}), require=True))
    response = client.post("/mcp", headers={"Authorization": "Bearer nope"})
    assert response.status_code == 401


def test_good_token_ok() -> None:
    client = TestClient(_tiny(frozenset({"secret"}), require=True))
    response = client.post("/mcp", headers={"Authorization": "Bearer secret"})
    assert response.status_code == 200


def test_create_http_app_healthz(monkeypatch) -> None:
    monkeypatch.delenv("DECKPRISM_MCP_TOKEN", raising=False)
    app = create_http_app(host="127.0.0.1")
    with TestClient(app) as client:
        response = client.get("/healthz")
        assert response.status_code == 200
        assert response.json()["service"] == "deckprism"


def test_create_http_app_cluster_requires_token(monkeypatch) -> None:
    monkeypatch.delenv("DECKPRISM_MCP_TOKEN", raising=False)
    app = create_http_app(host="0.0.0.0")
    with TestClient(app) as client:
        response = client.post("/mcp")
        assert response.status_code == 401
        health = client.get("/healthz")
        assert health.status_code == 200


def test_cluster_mcp_accepts_service_host(monkeypatch) -> None:
    monkeypatch.setenv("DECKPRISM_MCP_TOKEN", "probe-token")
    app = create_http_app(host="0.0.0.0")
    with TestClient(app, base_url="http://deckprism.deckprism.svc.cluster.local") as client:
        response = client.post(
            "/mcp",
            headers={
                "Authorization": "Bearer probe-token",
                "Accept": "application/json, text/event-stream",
                "Content-Type": "application/json",
            },
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "clientInfo": {"name": "probe", "version": "0"},
                },
            },
        )
        assert response.status_code != 421
        assert response.status_code == 200
