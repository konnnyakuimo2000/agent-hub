"""SDK の RunManager: 立ち上げ直したとき、一時停止・再開の最後の操作どおりに戻す（再レビュー P2-1）。

区切り（save_progress）は作業の切れ目でしか残らない。一時停止中に区切りを残した後で再開し、次の区切りの前に
立ち上げ直すと、前は一時停止のまま戻っていた（逆に、区切りの後で一時停止したら動いたまま戻っていた）。
"""

from __future__ import annotations

import threading
import time

import pytest

from agenthub_sdk.runs import Done, RunManager


class Steps(RunManager):
    """区切りを 1 つ残してから、release まで待つエージェント。"""

    def __init__(self, waiting_dir, release: threading.Event) -> None:
        super().__init__(waiting_dir)
        self.release, self.resumed_as = release, []

    def work(self, run, payload):
        if payload[0] == "resume":
            self.resumed_as.append(run.status)
            self.release.wait(10)                  # テストが戻った状態を確かめるまで待つ
            run.checkpoint()                       # 一時停止で戻ったなら、再開まで待つ
            return Done({"report": "ok"})
        self.save_progress(run)
        self.release.wait(10)
        return Done({"report": "ok"})


def wait_for(cond, seconds=10.0):
    end = time.time() + seconds
    while not cond() and time.time() < end:
        time.sleep(0.02)
    assert cond()


def restarted(tmp_path, run_id):
    again = Steps(tmp_path, threading.Event())
    assert again.restore_waiting() == [run_id]
    return again, again.runs[run_id], again.release


@pytest.mark.parametrize("ops, expected", [
    ([], "running"),
    (["pause"], "paused"),                     # 区切りの後で一時停止した
    (["pause", "resume"], "running"),          # 一時停止して再開した
    (["pause", "resume", "pause"], "paused"),
])
def test_a_restart_restores_the_last_pause_or_resume(tmp_path, ops, expected):
    release = threading.Event()
    first = Steps(tmp_path, release)
    run = first.start({"text": "x"})
    wait_for(lambda: (tmp_path / f"{run.id}.waiting.pkl").exists())
    for op in ops:
        getattr(first, op)(run.id)
    again, back, go = restarted(tmp_path, run.id)             # 次の区切りの前に立ち上げ直した
    try:
        assert back.status == expected
        assert back.gate.is_set() == (expected == "running")
        wait_for(lambda: again.resumed_as == [expected])
        go.set()
        if expected == "paused":
            again.resume(run.id)
        wait_for(lambda: back.status == "done")
    finally:
        release.set()
        go.set()


def test_a_run_paused_when_its_progress_was_saved_and_then_resumed_comes_back_running(tmp_path):
    release = threading.Event()
    first = Steps(tmp_path, release)
    run = first.start({"text": "x"})
    wait_for(lambda: (tmp_path / f"{run.id}.waiting.pkl").exists())
    first.pause(run.id)
    first.save_progress(run)                                   # 一時停止中に区切りを残した（status = paused）
    first.resume(run.id)
    again, back, go = restarted(tmp_path, run.id)
    try:
        assert back.status == "running" and back.gate.is_set()
        go.set()
        wait_for(lambda: back.status == "done")
    finally:
        release.set()
        go.set()
