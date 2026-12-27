"""HUB_TRUST_PROXY_LOGIN: an entrance that already makes people log in (a private Codespaces port) needs no key."""
from fastapi.testclient import TestClient

from agenthub.gateway import app as app_mod

PROXIED = {"X-Forwarded-For": "10.0.0.5"}


def make(tmp_path, key=""):
    return TestClient(app_mod.create_app(runs_dir=tmp_path, resume=False, catalog=False, api_key=key))


def test_a_proxy_without_login_still_needs_the_key(tmp_path, monkeypatch):
    monkeypatch.delenv("HUB_TRUST_PROXY_LOGIN", raising=False)
    assert make(tmp_path).get("/api/runs", headers=PROXIED).status_code == 403
    monkeypatch.setenv("HUB_TRUST_PROXY_LOGIN", "0")
    assert make(tmp_path).get("/api/runs", headers=PROXIED).status_code == 403


def test_a_proxy_with_login_lets_the_browser_in_without_a_key(tmp_path, monkeypatch):
    monkeypatch.setenv("HUB_TRUST_PROXY_LOGIN", "1")
    c = make(tmp_path)
    assert c.get("/api/runs", headers=PROXIED).status_code == 200
    assert c.get("/api/agents", headers=PROXIED).status_code == 200


def test_a_key_that_is_set_is_still_checked(tmp_path, monkeypatch):
    """The setting only drops the "a key is required" rule; a key the owner chose (a Codespaces Secret) still counts."""
    monkeypatch.setenv("HUB_TRUST_PROXY_LOGIN", "1")
    c = make(tmp_path, key="k")
    assert c.get("/api/runs", headers=PROXIED).status_code == 401
    assert c.get("/api/runs", headers={**PROXIED, "Authorization": "Bearer k"}).status_code == 200
