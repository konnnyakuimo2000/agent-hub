"""Example: an agent that draws its own activity view with a code plugin (docs/plugins.md).

It counts to the number in the request (default 3), one `demo/v1:tick` event per second.
The plugin (plugin.js, plain JavaScript, no build step) draws a box per tick.

    uv run uvicorn --factory examples.plugin_agent.agent:create_app --port 8113

The service serves plugin.js at /agent/v1/ui/plugin.js and names it in the manifest (ui.plugin),
because ui_dir= points at this folder.
"""

from __future__ import annotations

import re
import time
from pathlib import Path

from agenthub_sdk.runs import Cancelled, Done, Run, RunManager
from agenthub_sdk.service import agent_app

MANIFEST = {
    "id": "plugin-demo", "name": "Plugin demo", "version": "1.0.0", "protocol": "1",
    "description": "Counts, and draws the count with its own plugin",
    "levels": [0, 1],
    "extensions": ["demo/v1"],          # its own events are named demo/v1:<type>
    "capabilities": ["cancel"],
    "ui": {"greeting": "How far should I count?", "placeholder": "A number, like 5"},
}


class CountRuns(RunManager):
    def __init__(self, delay: float = 1.0) -> None:
        super().__init__()
        self.delay = delay

    def work(self, run: Run, payload: tuple[str, object]) -> Done | Cancelled:
        m = re.search(r"\d+", run.request)
        n = min(int(m.group()) if m else 3, 20)
        for i in range(1, n + 1):
            if run.cancelled:
                return Cancelled()
            run.emit("status", text=f"Counting: {i} of {n}")
            run.emit("tick", n=i)                       # → demo/v1:tick (the plugin draws it)
            time.sleep(self.delay)
        return Done(f"Counted to {n} [1].")


def create_app(key: str | None = None, delay: float = 1.0):
    return agent_app(MANIFEST, CountRuns(delay), lambda: {"checks": {}}, key=key, ui_dir=Path(__file__).parent)
