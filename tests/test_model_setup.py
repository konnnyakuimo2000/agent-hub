"""「モデルを設定する」（API キーを貼ってモデルを選ぶだけで使えるようにする。modelgw/keys.py・app.py）。

- 値段と能力: 既知の値（Claude）→ 会社の一覧 → OpenRouter の公開の一覧（鍵なしで読む。会社の鍵は送らない）の順に埋める
- おすすめ: 新しく、値段が分かり、JSON スキーマに沿えるものから、系統の違うものを数個
- 「このモデルを使う」（default: true）: 窓口の既定にし、立ち上げ直しても覚える。鍵を外すと既定も外れる
- 値段が分からないモデルは、利用者が「値段なしで使う」（unpriced）を選んだときだけ足す。無料とは扱わない（unmetered）
提供元と公開の一覧は偽物（httpx.MockTransport）。
"""

from __future__ import annotations

import json

import httpx
import pytest
from fastapi.testclient import TestClient

from agenthub.modelgw.app import create_app
from agenthub.modelgw.keys import PRICE_HINTS, PublicPrices, list_models, recommend

KEYS = {"anthropic": "sk-ant-api03-TESTKEY-anthropic-1234", "openai": "sk-proj-TESTKEY-openai-5678"}
PUBLIC = [
    {"id": "openai/gpt-new", "canonical_slug": "openai/gpt-new-20261201", "created": 300,
     "architecture": {"input_modalities": ["text", "image"]}, "supported_parameters": ["structured_outputs"],
     "pricing": {"prompt": "0.000002", "completion": "0.00001"}, "context_length": 400000},
    {"id": "openai/gpt-new:batch", "created": 300, "pricing": {"prompt": "0.000001", "completion": "0.000005"}},
    {"id": "openai/gpt-new-mini", "created": 290, "architecture": {"input_modalities": ["text"]},
     "supported_parameters": ["response_format"], "pricing": {"prompt": "0.0000002", "completion": "0.0000008"}},
    {"id": "openai/gpt-older", "created": 100, "architecture": {"input_modalities": ["text", "image"]},
     "supported_parameters": ["structured_outputs"], "pricing": {"prompt": "0.000001", "completion": "0.000004"}},
    {"id": "anthropic/claude-new-6.1", "created": 400, "architecture": {"input_modalities": ["text", "image"]},
     "supported_parameters": ["structured_outputs"], "pricing": {"prompt": "0.000003", "completion": "0.000015"}},
]


class Up:
    """会社の一覧と公開の一覧の偽物。公開の一覧に来た見出しを残す（会社の鍵を送っていないか確かめる）。"""

    def __init__(self):
        self.public_headers: list[dict] = []
        self.chats: list[dict] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        url, auth = str(request.url), request.headers.get("authorization", "")
        if url == "https://openrouter.ai/api/v1/models":
            self.public_headers.append(dict(request.headers))
            return httpx.Response(200, json={"data": PUBLIC})
        if url.startswith("https://api.openai.com/v1/models"):
            if auth != f"Bearer {KEYS['openai']}":
                return httpx.Response(401, json={})
            return httpx.Response(200, json={"data": [{"id": "gpt-new"}, {"id": "gpt-new-mini"}, {"id": "gpt-older"},
                                                      {"id": "gpt-mystery"}, {"id": "gpt-new-2026-12-01"}]})
        if url.startswith("https://api.anthropic.com/v1/models"):
            return httpx.Response(200, json={"data": [
                {"id": "claude-sonnet-5-5", "display_name": "Claude Sonnet 5.5", "created_at": "2026-08-01T00:00:00Z"},
                {"id": "claude-new-6-1", "display_name": "Claude New 6.1", "created_at": "2026-12-20T00:00:00Z"}]})
        if url.endswith("/chat/completions"):
            body = json.loads(request.content)
            self.chats.append(body)
            return httpx.Response(200, json={"id": "x", "object": "chat.completion", "created": 0, "model": body["model"],
                                             "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": "ok"}}],
                                             "usage": {"prompt_tokens": 1000, "completion_tokens": 100, "total_tokens": 1100}})
        return httpx.Response(404)


def gw(tmp_path, up=None):
    up = up or Up()
    app = create_app(specs=[], default="", key="", http_client=httpx.Client(transport=httpx.MockTransport(up)),
                     keys_file=tmp_path / ".secrets" / "keys.json", spend_file=tmp_path / "spend.json", log_dir=tmp_path / "logs")
    return TestClient(app), up


def test_prices_and_capabilities_come_from_the_public_list_without_sending_the_key(tmp_path):
    c, up = gw(tmp_path)
    r = c.post("/v1/keys/check", json={"key": KEYS["openai"]})
    assert r.status_code == 200, r.text
    found = {m["model"]: m for m in r.json()["models"]}
    assert found["gpt-new"]["price"] == {"input_per_mtok": 2.0, "output_per_mtok": 10.0}
    assert found["gpt-new"]["price_source"] == "public"
    assert found["gpt-new"]["capabilities"] == ["json_schema", "vision"] and found["gpt-new"]["context_tokens"] == 400000
    assert found["gpt-new-mini"]["capabilities"] == ["json_schema"]
    assert found["gpt-mystery"]["price"] is None and found["gpt-mystery"]["capabilities"] is None   # どこにもない
    # 公開の一覧には、会社の鍵も何の鍵も送らない
    assert up.public_headers and all("authorization" not in h for h in up.public_headers)
    assert all(KEYS["openai"] not in json.dumps(h) for h in up.public_headers)
    # 公開の一覧は覚えておき、毎回は読まない
    c.post("/v1/keys/check", json={"key": KEYS["openai"]})
    assert len(up.public_headers) == 1


def test_recommended_are_new_priced_json_models_of_different_families(tmp_path):
    c, _ = gw(tmp_path)
    found = {m["model"]: m for m in c.post("/v1/keys/check", json={"key": KEYS["openai"]}).json()["models"]}
    rec = [k for k, m in found.items() if m.get("recommended")]
    # 新しい順に 3 つ（名前の系統がそれぞれ違う）。値段の分からないもの・日付つきの版は入れない
    assert set(rec) == {"gpt-new", "gpt-new-mini", "gpt-older"}
    assert "gpt-mystery" not in rec and "gpt-new-2026-12-01" not in rec


def test_recommend_keeps_one_per_family_and_needs_price_and_json():
    ms = [{"model": "a-pro-2", "price": {"input_per_mtok": 1, "output_per_mtok": 2}, "capabilities": ["json_schema"], "created": 5},
          {"model": "a-pro-1", "price": {"input_per_mtok": 1, "output_per_mtok": 2}, "capabilities": ["json_schema"], "created": 4},
          {"model": "b-fast", "price": None, "capabilities": ["json_schema"], "created": 9},
          {"model": "c-chat", "price": {"input_per_mtok": 1, "output_per_mtok": 2}, "capabilities": [], "created": 9},
          {"model": "d-mini", "price": {"input_per_mtok": 0, "output_per_mtok": 0}, "capabilities": ["json_schema"], "created": 1}]
    recommend(ms)
    assert [m["model"] for m in ms if m.get("recommended")] == ["a-pro-2", "d-mini"]


def test_claude_prices_are_known_and_new_claude_models_are_looked_up(tmp_path):
    assert PRICE_HINTS["claude-sonnet-5-5"]["input_per_mtok"] == 2.0 and PRICE_HINTS["claude-fable-5-2"]["output_per_mtok"] == 40.0
    c, _ = gw(tmp_path)
    found = {m["model"]: m for m in c.post("/v1/keys/check", json={"key": KEYS["anthropic"]}).json()["models"]}
    assert found["claude-sonnet-5-5"]["price_source"] == "known"
    # 表にない新しい Claude（claude-new-6-1）は、公開の一覧の名前（anthropic/claude-new-6.1）で引く
    assert found["claude-new-6-1"]["price"] == {"input_per_mtok": 3.0, "output_per_mtok": 15.0}
    assert found["claude-new-6-1"]["recommended"] is True          # いちばん新しい


def test_use_this_model_makes_it_the_default_and_it_survives_a_restart(tmp_path):
    c, _ = gw(tmp_path)
    priced = {"input_per_mtok": 2, "output_per_mtok": 10}
    a = c.post("/v1/keys", json={"key": KEYS["openai"], "models": [{"model": "gpt-older", "capabilities": ["json_schema"], "price": priced}]})
    assert a.status_code == 200 and a.json()["default"] == "openai-gpt-older"        # 最初の 1 つは既定になる
    b = c.post("/v1/keys", json={"key": KEYS["openai"], "default": True,
                                 "models": [{"model": "gpt-new", "capabilities": ["json_schema"], "price": priced}]})
    assert b.status_code == 200, b.text
    assert b.json()["added"] == ["openai-gpt-new"] and b.json()["default"] == "openai-gpt-new"
    assert b.json()["id"] == a.json()["id"]                         # 同じ鍵なら 1 つの項目にまとめる
    assert [m["id"] for m in b.json()["models"]] == ["openai-gpt-older", "openai-gpt-new"]
    assert c.get("/v1/models").json()["default"] == "openai-gpt-new"
    # 同じモデルをもう一度選んでも足し直さない（同じ id を既定にする）
    again = c.post("/v1/keys", json={"key": KEYS["openai"], "default": True,
                                     "models": [{"model": "gpt-older", "capabilities": ["json_schema"], "price": priced}]})
    assert again.json()["added"] == ["openai-gpt-older"] and len(again.json()["models"]) == 2
    assert c.get("/v1/models").json()["default"] == "openai-gpt-older"
    # 立ち上げ直しても、選んだモデルが既定
    c2, _ = gw(tmp_path)
    assert c2.get("/v1/models").json()["default"] == "openai-gpt-older"
    # 鍵を外すと、既定も外れる（使えるモデルがなければ空）
    c2.delete(f"/v1/keys/{a.json()['id']}")
    assert c2.get("/v1/models").json()["default"] == ""
    c3, _ = gw(tmp_path)
    assert c3.get("/v1/models").json()["default"] == ""


def test_a_model_without_a_price_is_added_only_when_the_user_accepts_it(tmp_path):
    c, up = gw(tmp_path)
    r = c.post("/v1/keys", json={"key": KEYS["openai"], "models": [{"model": "gpt-mystery", "capabilities": ["json_schema"]}]})
    assert r.status_code == 400 and "値段なしで使う" in r.json()["detail"]
    r = c.post("/v1/keys", json={"key": KEYS["openai"], "default": True,
                                 "models": [{"model": "gpt-mystery", "capabilities": ["json_schema"], "unpriced": True}]})
    assert r.status_code == 200, r.text
    m = {x["id"]: x for x in c.get("/v1/models").json()["data"]}["openai-gpt-mystery"]
    assert m["available"] is True and m["external"] is True and m["unmetered"] is True and m["price"] == {}
    r = c.post("/v1/chat/completions", json={"model": "default", "messages": [{"role": "user", "content": "hi"}]},
               headers={"X-Model-Budget": "run-1"})
    assert r.status_code == 200 and up.chats
    usage = c.get("/v1/usage").json()
    # 費用は 0 ドルとは数えず、「費用を測れない呼び出し」に数える
    assert usage["models"]["openai-gpt-mystery"]["unmeasured"] == 1


def test_the_lookup_can_be_turned_off(monkeypatch):
    monkeypatch.setenv("MODEL_PRICE_LOOKUP", "off")
    up = Up()
    http = httpx.Client(transport=httpx.MockTransport(up))
    _, found = list_models(KEYS["openai"], http, PublicPrices())
    assert not up.public_headers and all(m["price"] is None for m in found)
