"""ある環境にしかないモデル（requires_env）と、モデルが 1 つもないときの窓口（modelgw/registry.py・app.py）。

前は、設定ファイルのモデルの接続先（環境変数）が空だと窓口が起動しなかった。研究室の LLM しか書いていない設定を
外部の API だけの環境（Codespaces など）で使うには、ダミーの URL を入れるしかなかった。
- requires_env が空のモデルは一覧に入れない（読まない・送らない・接続も確かめない）
- モデルが 1 つもなくても窓口は起動し、頼まれたら足し方を知らせて 503 で断る
- 使えないモデル（鍵がない・値段がない外部のモデル）を既定にしない。既定が使えないとき、黙って別のモデルに回さない
"""

from __future__ import annotations

import json

import httpx
import pytest
from fastapi.testclient import TestClient

from agenthub.modelgw.app import create_app
from agenthub.modelgw.registry import ConfigError, load, load_catalog

LAB_ONLY = '''default = "lab"
[roles]
decide = "lab"
report = "lab"
[[models]]
id = "lab"
requires_env = ["LAB_URL"]
base_url_env = "LAB_URL"
model = "qwen"
'''


def write(tmp_path, text):
    p = tmp_path / "models.toml"
    p.write_text(text, encoding="utf-8")
    return p


def test_a_model_whose_env_is_empty_is_left_out(tmp_path, monkeypatch):
    monkeypatch.delenv("LAB_URL", raising=False)
    cat = load_catalog(write(tmp_path, LAB_ONLY))
    assert cat.specs == [] and cat.default == "" and cat.roles == {}     # ダミーの URL は要らない
    monkeypatch.setenv("LAB_URL", "http://lab/v1")
    cat = load_catalog(write(tmp_path, LAB_ONLY))
    assert [s.id for s in cat.specs] == ["lab"] and cat.default == "lab" and cat.roles["decide"] == "lab"


def test_typos_are_still_errors(tmp_path, monkeypatch):
    monkeypatch.delenv("LAB_URL", raising=False)
    with pytest.raises(ConfigError):
        load_catalog(write(tmp_path, LAB_ONLY.replace('report = "lab"', 'report = "nope"')))
    with pytest.raises(ConfigError):
        load(write(tmp_path, LAB_ONLY.replace('default = "lab"', 'default = "nope"')))
    # requires_env のないモデルは、今までどおり接続先がなければ誤り
    with pytest.raises(ConfigError):
        load(write(tmp_path, LAB_ONLY.replace('requires_env = ["LAB_URL"]\n', "")))


def test_an_external_model_without_price_is_not_free(tmp_path, monkeypatch):
    monkeypatch.setenv("PAID_KEY", "k")
    specs, default = load(write(tmp_path, '''default = "paid"
[[models]]
id = "paid"
base_url = "https://api.example/v1"
api_key_env = "PAID_KEY"
model = "m"
external = true
[[models]]
id = "local"
base_url = "http://localhost:1/v1"
model = "l"
'''))
    paid = next(s for s in specs if s.id == "paid")
    assert "price" in paid.unavailable                     # 値段が分からない外部のモデルは使えない
    assert default == "local"                              # 使えないモデルを既定にしない


def test_the_gateway_starts_with_no_model_and_explains(tmp_path, monkeypatch):
    monkeypatch.delenv("LAB_URL", raising=False)
    sent = []
    http = httpx.Client(transport=httpx.MockTransport(lambda r: sent.append(str(r.url)) or httpx.Response(500)))
    app = create_app(models_path=write(tmp_path, LAB_ONLY), http_client=http, keys_file=tmp_path / "keys.json",
                     spend_file=tmp_path / "spend.json", log_dir=tmp_path / "logs", key="")
    c = TestClient(app)
    listed = c.get("/v1/models").json()
    assert listed["data"] == [] and listed["default"] == ""
    for model in ("", "default", "role:decide", "role:report"):
        r = c.post("/v1/chat/completions", json={"model": model, "messages": [{"role": "user", "content": "hi"}]})
        assert r.status_code == 503 and "設定 › モデル" in r.json()["detail"]
    assert c.get("/health").json() == {"ok": True, "default": "", "models": {}}
    assert sent == []                                      # 研究室の LLM にも、ほかのどこにも送っていない


def test_the_first_usable_key_model_becomes_the_default_after_a_restart(tmp_path, monkeypatch):
    monkeypatch.delenv("LAB_URL", raising=False)
    keys = tmp_path / "keys.json"
    keys.write_text(json.dumps({"keys": [{"id": "local-1", "provider": "local", "key": "", "base_url": "http://ollama:11434/v1",
                                          "models": [{"id": "local-llama", "title": "llama", "model": "llama", "capabilities": ["json_schema"]}]}]}),
                    encoding="utf-8")
    calls = []

    def upstream(r: httpx.Request) -> httpx.Response:
        calls.append(str(r.url))
        return httpx.Response(200, json={"id": "x", "object": "chat.completion", "created": 0, "model": "llama",
                                         "choices": [{"index": 0, "message": {"role": "assistant", "content": "ok"}, "finish_reason": "stop"}]})
    app = create_app(models_path=write(tmp_path, LAB_ONLY), http_client=httpx.Client(transport=httpx.MockTransport(upstream)),
                     keys_file=keys, spend_file=tmp_path / "spend.json", log_dir=tmp_path / "logs", key="")
    c = TestClient(app)
    assert c.get("/v1/models").json()["default"] == "local-llama"      # 前は既定が空のままで、頼むと 500 だった
    r = c.post("/v1/chat/completions", json={"model": "role:decide", "messages": [{"role": "user", "content": "hi"}]})
    assert r.status_code == 200 and calls == ["http://ollama:11434/v1/chat/completions"]
