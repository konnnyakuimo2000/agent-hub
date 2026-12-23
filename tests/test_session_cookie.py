"""ブラウザの画面は、鍵を URL に載せない（gateway/app.py の POST /api/session と cookie）。

前は EventSource・画像・ファイルの GET に ?key=<AGENT_API_KEY> を付けていた。URL はアクセスの記録・履歴・
プロキシの記録に残る。今は鍵（Authorization）を確かめて、鍵から作った印を HttpOnly・SameSite=Strict の cookie に置き、
GET はその cookie で通す。調査を始める・消すなど GET でない依頼は、cookie だけでは通さない。
"""

from __future__ import annotations

import logging

from fastapi.testclient import TestClient

from agenthub.gateway.app import HideKeyInUrls, SESSION_COOKIE, create_app
from agenthub.gateway.registry import Registry


def app(tmp_path, key="secret"):
    return TestClient(create_app(registry=Registry([]), runs_dir=tmp_path, api_key=key, resume=False, catalog=False))


def test_the_session_cookie_lets_gets_through_but_not_writes(tmp_path):
    c = app(tmp_path)
    assert c.get("/api/runs").status_code == 401
    assert c.post("/api/session").status_code == 401                    # 鍵がなければ cookie は置かない
    r = c.post("/api/session", headers={"Authorization": "Bearer secret"})
    assert r.status_code == 200 and r.json() == {"ok": True, "cookie": True}
    cookie = r.headers["set-cookie"]
    assert "httponly" in cookie.lower() and "samesite=strict" in cookie.lower() and "secret" not in cookie
    assert c.get("/api/runs").status_code == 200                        # GET は cookie で通る（URL に鍵がない）
    assert c.post("/api/runs", json={"request": "x"}).status_code == 401  # 書き込みは cookie だけでは通さない
    c.cookies.clear()
    c.cookies.set(SESSION_COOKIE, "forged")
    assert c.get("/api/runs").status_code == 401


def test_the_cookie_is_secure_behind_an_https_proxy(tmp_path):
    c = app(tmp_path)
    r = c.post("/api/session", headers={"Authorization": "Bearer secret", "X-Forwarded-Proto": "https"})
    assert "secure" in r.headers["set-cookie"].lower()


def test_without_a_key_nothing_is_set(tmp_path):
    r = app(tmp_path, key="").post("/api/session")
    assert r.json() == {"ok": True, "cookie": False} and "set-cookie" not in r.headers


def test_keys_in_urls_are_hidden_in_the_access_log():
    rec = logging.LogRecord("uvicorn.access", logging.INFO, "", 0, '%s - "%s %s HTTP/%s" %d', 
                            ("1.2.3.4:5", "GET", "/api/runs/r1/events?after=3&key=topsecret", "1.1", 200), None)
    HideKeyInUrls().filter(rec)
    assert "topsecret" not in rec.getMessage() and "key=***" in rec.getMessage() and "after=3" in rec.getMessage()
