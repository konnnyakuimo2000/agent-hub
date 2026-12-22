"""Hub（docs/oss_webui_design.md P3）: 画面・記録・モデルの窓口が 1 つのプロセス。モデルがない状態から、
ローカルのサーバー（Ollama の形）を足し、画面から足したエージェントがそのモデルで答える。"""

from __future__ import annotations

import json

import httpx
from fastapi.testclient import TestClient

from examples import echo_agent
from agenthub.hub import create_hub
from tests.helpers import wait_for
from tests.helpers import sse


def ollama(request: httpx.Request) -> httpx.Response:
    """Ollama の OpenAI 互換の入口の代わり。"""
    if request.url.path == "/v1/models":
        return httpx.Response(200, json={"object": "list", "data": [{"id": "llama3.2"}, {"id": "nomic-embed-text"}]})
    sent = json.loads(request.content)
    assert sent["model"] == "llama3.2"
    return httpx.Response(200, headers={"content-type": "text/event-stream"}, content=sse(["Hello", " from llama"]))


def test_hub_starts_empty_then_a_local_model_and_an_agent_are_added_in_the_ui(tmp_path):
    hub = create_hub(tmp_path, api_key="", model_http=httpx.Client(transport=httpx.MockTransport(ollama)))
    c = TestClient(hub)
    assert c.get("/api/agents").json()["agents"] == []
    assert c.get("/v1/models").json()["data"] == []
    assert c.post("/v1/chat/completions", json={"model": "role:chat", "messages": [{"role": "user", "content": "x"}]}).status_code == 503
    assert c.get("/ui/").status_code in (200, 503)                       # 画面（ビルドしていなければ案内）

    found = c.post("/api/models/local/check", json={"url": "http://ollama:11434"}).json()
    assert found["url"] == "http://ollama:11434/v1"
    assert [m["model"] for m in found["models"]] == ["llama3.2"]          # 埋め込みのモデルは外す
    added = c.post("/api/models/local", json={"url": "http://ollama:11434", "models": found["models"]}).json()
    assert added["provider"] == "local" and added["base_url"] == "http://ollama:11434/v1"
    listed = c.get("/api/models").json()
    model = listed["models"][0]
    assert listed["default"] == model["id"] and model["external"] is False and model["price"] == {}

    # 画面からエージェントを足す（名乗りを読んで確かめる）。エージェントは Hub の /v1 を role:chat で呼ぶ
    echo = TestClient(echo_agent.create_app(key="", model_url="http://hub/v1", http=c))
    hub.state.gateway.registry.add("http://echo.local", http=echo)
    agents = c.get("/api/agents").json()["agents"]
    assert [(a["id"], a["removable"]) for a in agents] == [("echo", True)]
    run = c.post("/api/runs", json={"request": "hi", "agent": "echo"}).json()
    assert wait_for(lambda: hub.state.gateway.store.get(run["id"])["status"] == "done", 10)
    assert c.get(f"/api/runs/{run['id']}/result").json()["report"] == "Hello from llama"
    assert (tmp_path / ".secrets" / "agents.json").exists()               # 立ち上げ直しても残る

    assert c.delete("/api/agents/echo").json()["removed"] is True
    assert c.get("/api/agents").json()["agents"] == []
    assert c.delete(f"/api/models/keys/{added['id']}").status_code == 200
    assert c.get("/v1/models").json() == {"object": "list", "default": "", "roles": {}, "data": []}


def test_agents_added_in_the_ui_come_back_after_a_restart(tmp_path):
    hub = create_hub(tmp_path, api_key="")
    echo = TestClient(echo_agent.create_app(key="", model_url=""))
    hub.state.gateway.registry.add("http://echo.local", key="secret", http=echo)
    again = create_hub(tmp_path, api_key="")
    client = again.state.gateway.registry.clients["echo"]
    assert client.entry.url == "http://echo.local" and client.entry.key == "secret" and client.entry.user


def test_adding_an_agent_checks_its_manifest(tmp_path):
    hub = create_hub(tmp_path, api_key="")
    c = TestClient(hub)
    assert c.post("/api/agents", json={"url": "ftp://x"}).status_code == 400
    r = c.post("/api/agents", json={"url": "http://127.0.0.1:1"})
    assert r.status_code == 502 and "Cannot reach" in r.json()["detail"]


def test_the_hub_names_itself_with_hub_title(tmp_path, monkeypatch):
    from agenthub.gateway import app as app_mod
    from agenthub.gateway.registry import Registry

    c = TestClient(app_mod.create_app(Registry([]), runs_dir=tmp_path, api_key="", resume=False, catalog=False))
    assert c.get("/api/agents").json()["title"] == "Agent Hub"
    monkeypatch.setattr(app_mod, "TITLE", "Research-Agent")
    assert c.get("/api/agents").json()["title"] == "Research-Agent"


def test_the_hub_serves_its_logo_from_hub_logo(tmp_path, monkeypatch):
    from agenthub.gateway import app as app_mod
    from agenthub.gateway.registry import Registry

    c = TestClient(app_mod.create_app(Registry([]), runs_dir=tmp_path / "runs", api_key="secret", resume=False, catalog=False))
    auth = {"Authorization": "Bearer secret"}
    assert c.get("/api/agents", headers=auth).json()["logo"] == ""
    assert c.get("/brand/logo.svg").status_code == 404
    svg = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><circle r="5"/></svg>'
    (tmp_path / "logo.svg").write_bytes(svg)
    monkeypatch.setenv("HUB_LOGO", str(tmp_path / "logo.svg"))
    assert c.get("/api/agents", headers=auth).json()["logo"] == "/brand/logo.svg"
    r = c.get("/brand/logo.svg")                                 # img とアイコンで読むので鍵は要らない
    assert r.status_code == 200 and r.content == svg and r.headers["content-type"].startswith("image/svg+xml")
    assert "script-src" not in r.headers["content-security-policy"] and "default-src 'none'" in r.headers["content-security-policy"]
    (tmp_path / "logo.png").write_bytes(b"x")
    monkeypatch.setenv("HUB_LOGO", str(tmp_path / "logo.png"))   # SVG だけ
    assert c.get("/brand/logo.svg").status_code == 404


def test_the_app_icons_and_name_follow_hub_icons_and_hub_title(tmp_path, monkeypatch):
    from agenthub.gateway import app as app_mod
    from agenthub.gateway.registry import Registry

    ui = tmp_path / "ui"
    (ui / "icons").mkdir(parents=True)
    (ui / "index.html").write_text("<html></html>", encoding="utf-8")
    (ui / "manifest.webmanifest").write_text('{"name": "Agent Hub", "short_name": "Agent Hub", "icons": []}', encoding="utf-8")
    (ui / "icons" / "icon-192.png").write_bytes(b"built")
    monkeypatch.setattr(app_mod, "UI_DIR", ui)
    c = TestClient(app_mod.create_app(Registry([]), runs_dir=tmp_path / "runs", api_key="", resume=False, catalog=False))
    assert c.get("/ui/manifest.webmanifest").json()["name"] == "Agent Hub"
    assert c.get("/ui/icons/icon-192.png").content == b"built"

    mine = tmp_path / "my-icons"
    mine.mkdir()
    (mine / "icon-192.png").write_bytes(b"mine")
    (mine / "secret.png").write_bytes(b"no")
    monkeypatch.setenv("HUB_ICONS", str(mine))
    monkeypatch.setenv("HUB_TITLE", "Research-Agent")
    monkeypatch.setattr(app_mod, "TITLE", "Research-Agent")
    r = c.get("/ui/icons/icon-192.png")
    assert r.content == b"mine" and r.headers["content-type"] == "image/png"
    assert c.get("/ui/icons/secret.png").status_code == 404          # 置き場のほかのファイルは配らない
    assert c.get("/ui/icons/index.html").status_code == 404                # PNG と SVG だけ
    m = c.get("/ui/manifest.webmanifest")
    assert m.json()["name"] == m.json()["short_name"] == "Research-Agent"
    assert m.headers["content-type"].startswith("application/manifest+json")
