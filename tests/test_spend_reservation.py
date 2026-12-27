"""全体レビュー P2-2: 費用の上限を、送る前の見込みの予約で守る。

前は「使用済みが上限以上か」だけを見ていたので、別々の調査が同時に送ると、また最後の 1 回が大きいと、上限を超えた。
使用量が返らない呼び出しの分も上限に入っていなかった。上流は偽物（tests/test_review_cost.py の Upstream）。
"""

from __future__ import annotations

import threading

import httpx

from agenthub.modelgw.registry import ModelSpec
from agenthub.modelgw.spend import Spend, estimate_usd
from tests.test_review_cost import COST, Upstream, gateway, paid

LONG = "あ" * 1000                     # 偽の上流は入力 1000 トークンと答えるので、見込みも 1000 トークン以上になる長さ


def ask(c, budget="r1", stream=False, max_tokens=500, content=LONG):
    body = {"model": "paid", "messages": [{"role": "user", "content": content}], "stream": stream}
    if max_tokens:
        body["max_tokens"] = max_tokens
    return c.post("/v1/chat/completions", headers={"X-Model-Budget": budget}, json=body)


def test_the_estimate_counts_characters_images_and_the_output_cap():
    spec = paid()
    msgs = [{"role": "user", "content": [{"type": "text", "text": "abc"}, {"type": "image_url", "image_url": {"url": "data:"}}]}]
    assert estimate_usd(spec, {"max_tokens": 100}, msgs) == spec.cost({"prompt_tokens": 3 + 8 + 2000, "completion_tokens": 100})
    assert estimate_usd(spec, {}, msgs) == spec.cost({"prompt_tokens": 2011, "completion_tokens": spec.max_tokens})
    free = ModelSpec("lab", "LAB", "openai", "http://lab.test/v1", "k", "qwen", ["json_schema"], 4)
    assert estimate_usd(free, {}, msgs) == 0


def test_the_daily_limit_holds_when_different_runs_send_at_once():
    up = Upstream(delay=0.3)
    c = gateway(up, [paid(concurrency=4)], limits={"daily_usd": 0.03})
    codes = []
    threads = [threading.Thread(target=lambda i=i: codes.append(ask(c, budget=f"r{i}").status_code)) for i in range(3)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(30)
    assert sorted(codes) == [200, 200, 402]                            # 前は 3 件とも通って 0.042 ドルになった
    spend = c.get("/v1/usage").json()["spend"]
    assert spend["today_usd"] == round(2 * COST, 6) <= 0.03 and spend["reserved_usd"] == 0


def test_the_last_call_is_refused_if_it_could_cross_the_limit():
    c = gateway(Upstream(), [paid()], limits={"run_usd": 0.02})
    assert ask(c).status_code == 200                                    # 使用済み 0.014
    r = ask(c)                                                          # 見込み 0.014 を足すと 0.028 > 0.02
    assert r.status_code == 402 and "超えるおそれ" in r.json()["error"]["message"]
    assert c.get("/v1/usage/runs/r1").json()["usd"] == round(COST, 6)


def test_near_the_limit_the_output_cap_shrinks_to_what_is_left():
    up = Upstream()
    c = gateway(up, [paid()], limits={"run_usd": 0.1})
    assert ask(c, max_tokens=None, content="hi").status_code == 200     # 16000 トークン（0.32 ドル）は入らないので縮める
    left = 0.1 - (2 + 8) * 4.0 / 1e6
    assert up.requests[-1]["max_tokens"] == int(left / (20.0 / 1e6))    # 残りに収まる出力（約 5000 トークン）
    assert ask(c, max_tokens=500, content="hi").status_code == 200      # 収まる依頼はそのまま
    assert up.requests[-1]["max_tokens"] == 500


def test_openai_gets_max_completion_tokens_and_too_little_room_is_refused():
    up = Upstream()
    spec = paid()
    spec.base_url = "https://api.openai.com/v1"
    c = gateway(up, [spec], limits={"run_usd": 0.1})
    assert ask(c, max_tokens=None, content="hi").status_code == 200
    assert "max_tokens" not in up.requests[-1] and up.requests[-1]["max_completion_tokens"] > 1024
    c = gateway(Upstream(), [paid()], limits={"run_usd": 0.02})          # 残り 0.02 ドル = 1000 トークンに足りない
    assert ask(c, max_tokens=None, content="hi").status_code == 402


def test_a_model_that_takes_no_output_cap_is_refused_instead_of_shrunk():
    spec = paid()
    spec.drop_params = ["max_tokens"]
    c = gateway(Upstream(), [spec], limits={"run_usd": 0.1})
    assert ask(c, max_tokens=None, content="hi").status_code == 402


def test_unmeasured_calls_count_their_estimate_toward_the_limit():
    c = gateway(Upstream(usage=False), [paid()], limits={"run_usd": 0.02})
    assert ask(c, stream=True).status_code == 200                       # 使用量が返らない（見込み 0.014 を数える）
    r = ask(c, stream=True)
    assert r.status_code == 402
    spend = c.get("/v1/usage").json()["spend"]
    assert spend["today_usd"] == 0 and spend["estimated_today_usd"] > 0.014 and spend["reserved_usd"] == 0
    assert c.get("/v1/usage/runs/r1").json()["estimated_usd"] > 0.014


def test_a_failed_call_gives_its_reservation_back():
    fail = lambda request: httpx.Response(400, json={"error": {"message": "bad"}})   # noqa: E731（やり直さない失敗）
    c = gateway(fail, [paid()], limits={"daily_usd": 0.02})
    assert ask(c).status_code >= 400
    assert c.get("/v1/usage").json()["spend"]["reserved_usd"] == 0
    assert ask(c).status_code != 402                                    # 予約が残っていれば、ここで断られる


def test_reservations_are_counted_until_released():
    s = Spend({"daily_usd": 1.0})
    reason, a = s.reserve("r1", 0.6)
    assert not reason
    reason, b = s.reserve("r2", 0.6)
    assert "超えるおそれ" in reason and b is None
    s.release(a)
    s.release(a)                                                        # 二度外しても大丈夫
    assert s.reserve("r2", 0.6)[1] is not None


# ---- 再レビュー P1-2: 予約に使った出力の上限を、上流に送る依頼にも書く ----

import pytest  # noqa: E402


@pytest.mark.parametrize("stream", [False, True])
@pytest.mark.parametrize(("asked", "limit", "sent"), [
    (None, None, 100),     # 上限を書かない依頼: モデルの設定（100）を書き足す。前は何も書かずに送り、予約より多く出せた
    (60, None, 60),        # 依頼の上限はそのまま
    (None, 0.03, 100),     # 予算に余裕がある: 設定の上限のまま
])
def test_the_output_cap_used_for_the_reservation_is_sent_upstream(stream, asked, limit, sent):
    up = Upstream()
    spec = paid()
    spec.max_tokens = 100
    c = gateway(up, [spec], limits={"run_usd": limit} if limit else {})
    r = ask(c, stream=stream, max_tokens=asked, content="hi")
    assert r.status_code == 200
    assert up.requests[-1]["max_tokens"] == sent and "max_completion_tokens" not in up.requests[-1]


@pytest.mark.parametrize("stream", [False, True])
def test_a_shrunk_cap_is_what_is_sent_with_or_without_a_stream(stream):
    up = Upstream()
    c = gateway(up, [paid()], limits={"run_usd": 0.1})                 # 設定の 16000 トークンは入らない
    assert ask(c, stream=stream, max_tokens=None, content="hi").status_code == 200
    left = 0.1 - (2 + 8) * 4.0 / 1e6
    assert up.requests[-1]["max_tokens"] == int(left / (20.0 / 1e6))


def test_openai_gets_the_default_cap_as_max_completion_tokens():
    up = Upstream()
    spec = paid()
    spec.base_url, spec.max_tokens = "https://api.openai.com/v1", 100
    c = gateway(up, [spec])
    assert ask(c, max_tokens=None, content="hi").status_code == 200
    assert up.requests[-1]["max_completion_tokens"] == 100 and "max_tokens" not in up.requests[-1]


def test_a_free_model_is_sent_as_asked():
    from tests.test_review_cost import lab
    up = Upstream()
    c = gateway(up, [lab()])
    body = {"model": "lab", "messages": [{"role": "user", "content": "hi"}]}
    assert c.post("/v1/chat/completions", json=body).status_code == 200
    assert "max_tokens" not in up.requests[-1] and "max_completion_tokens" not in up.requests[-1]
