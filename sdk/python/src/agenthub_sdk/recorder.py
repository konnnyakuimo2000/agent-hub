"""Event records for a run: each event gets a sequence number and a time (seconds since the run started),
and is appended to a jsonl file. The service streams them from here."""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path


class Recorder:
    """受け取ったイベントに通し番号と時刻（調査の開始からの秒数）を付け、jsonl に書く。

    画面に流す側（サーバー）は events を読む。新しいイベントは condition で知らせる。
    """

    def __init__(self, run_id: str, path: Path | None = None) -> None:
        self.run_id = run_id
        self.path = path
        self.events: list[dict] = []
        self.started = time.time()
        self.condition = threading.Condition()
        self.finished = False
        if path:
            path.parent.mkdir(parents=True, exist_ok=True)

    def add(self, event: dict) -> dict:
        with self.condition:
            wall = event.pop("wall", time.time())
            e = {"seq": len(self.events) + 1, "t": round(wall - self.started, 2), **event}
            self.events.append(e)
            if self.path:
                with open(self.path, "a", encoding="utf-8") as f:
                    f.write(json.dumps(e, ensure_ascii=False, default=str) + "\n")
            self.condition.notify_all()
            return e

    def finish(self) -> None:
        with self.condition:
            self.finished = True
            self.condition.notify_all()

    def wait_after(self, seq: int, timeout: float) -> list[dict]:
        """seq より後のイベント。なければ timeout 秒まで待つ。"""
        with self.condition:
            if len(self.events) <= seq and not self.finished:
                self.condition.wait(timeout)
            return self.events[seq:]
