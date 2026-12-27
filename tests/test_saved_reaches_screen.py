"""保存を取り直して保存できたことが、開いている画面に届く（再レビュー P2-2）。

調査が終わった（run.end）ときに成果物を取れないと「保存中」のまま残り、見張りが取り直す。前は、そこで配信を
閉じていたので、取り直して保存できた印（run.saved）は開いている画面に届かず、画面は「保存した」を出せなかった。
"""

from __future__ import annotations

import threading
import time

from agenthub.gateway.core import Feed
from agenthub.gateway.registry import AgentError
from agenthub.gateway.core import Gateway
from agenthub.gateway.registry import Registry
from agenthub.gateway.store import RunStore


class Agent:
    id = "research"
    error = ""

    def __init__(self, fail: int):
        self.fail = fail

    def manifest(self):
        return {"name": "調査"}

    def events(self, run, after=0):
        if after < 1:
            yield "message", {"v": 1, "seq": 1, "t": 1.0, "type": "run.start", "data": {"request": "x"}}
        if after < 2:
            yield "message", {"v": 1, "seq": 2, "t": 2.0, "type": "run.end", "data": {"report": "333 m"}}
        yield "end", {}

    def result(self, run):
        if self.fail > 0:
            self.fail -= 1
            raise AgentError(503, "まだ")
        return {"report": "333 m", "artifacts": []}


def gateway(tmp_path, agent):
    gw = Gateway(Registry([]), RunStore(tmp_path))
    gw.registry.clients = {"research": agent}
    return gw


def watch(gw, run_id):
    """画面の購読（/api/runs/{id}/events）と同じく follow を読み、届いた種類を集める。"""
    seen, done = [], threading.Event()

    def read():
        for env in gw.follow(run_id, 0, heartbeat=0.05):
            if env is not None:
                seen.append(env["type"])
        done.set()
    threading.Thread(target=read, daemon=True).start()
    return seen, done


def wait_for(cond, seconds=5.0):
    end = time.time() + seconds
    while not cond() and time.time() < end:
        time.sleep(0.02)
    assert cond()


def test_a_save_that_succeeds_on_retry_reaches_the_open_screen(tmp_path):
    gw = gateway(tmp_path, Agent(fail=1))
    gw.store.create("r1", "research", "1", "a1", "x")
    gw.feeds["r1"] = Feed()
    seen, done = watch(gw, "r1")
    gw._ensure_relay("r1")
    wait_for(lambda: gw.store.get("r1")["status"] == "finishing" and "run.end" in seen)
    time.sleep(0.2)
    assert not done.is_set()                          # 保存できるまで、画面の購読は終わらない
    assert gw.retry_results() == ["r1"]
    wait_for(done.is_set)
    assert seen == ["run.start", "run.end", "run.saved"] and gw.store.get("r1")["status"] == "done"


def test_a_screen_that_connects_after_a_restart_also_gets_run_saved(tmp_path):
    store = RunStore(tmp_path)
    store.create("r1", "research", "1", "a1", "x")
    store.update("r1", status="finishing", events=2)
    store.append("r1", {"v": 1, "seq": 1, "t": 1.0, "type": "run.start", "data": {}, "run_id": "r1"})
    store.append("r1", {"v": 1, "seq": 2, "t": 2.0, "type": "run.end", "data": {"report": "333 m"}, "run_id": "r1"})
    gw = gateway(tmp_path, Agent(fail=10 ** 6))       # 立ち上げ直したときの取り直しも失敗する
    gw.resume_live()
    seen, done = watch(gw, "r1")
    wait_for(lambda: seen == ["run.start", "run.end"])
    time.sleep(0.2)
    assert not done.is_set()
    gw.registry.clients["research"].fail = 0
    assert gw.retry_results() == ["r1"]
    wait_for(done.is_set)
    assert seen == ["run.start", "run.end", "run.saved"]


def test_a_save_that_works_the_first_time_still_closes_the_stream(tmp_path):
    gw = gateway(tmp_path, Agent(fail=0))
    gw.store.create("r1", "research", "1", "a1", "x")
    gw.feeds["r1"] = Feed()
    seen, done = watch(gw, "r1")
    gw._ensure_relay("r1")
    wait_for(done.is_set)
    assert seen == ["run.start", "run.end", "run.saved"] and gw.store.get("r1")["status"] == "done"
