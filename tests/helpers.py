"""テストで共通に使う小さな道具。"""

from __future__ import annotations

import json
import time


def wait_for(cond, timeout=5):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.02)
    return False


def sse(parts):
    """OpenAI 互換の流れる返事（parts を 1 つずつ送る）。"""
    chunks = [{"id": "x", "object": "chat.completion.chunk", "created": 0, "model": "qwen",
               "choices": [{"index": 0, "delta": {"content": p}, "finish_reason": None}]} for p in parts]
    return "".join(f"data: {json.dumps(c, ensure_ascii=False)}\n\n" for c in chunks) + "data: [DONE]\n\n"
