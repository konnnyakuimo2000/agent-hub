# Agent Hub

Give your agent a browser UI. Send progress, tables and files over HTTP and SSE, then inspect the run in Agent Hub.
Try the bundled Panels demo or connect your own agent.

![The Panels demo: the report on the left, the Sources table drawn from run.panel(...) events, and one source opened](docs/media/panels-demo-sources.png)

▶ [25-second video (MP4, 0.7 MB)](https://github.com/konnnyakuimo2000/agent-hub/releases/download/v0.1.0-beta.1/agent-hub-demo.mp4): the Panels demo on a real hub, from the request to the plan, the pipeline, a source, the topic tree and the CSV output. No API key needed.

*The Panels demo from `uv run agent-hub --examples`. It needs no model or API key: everything on the right comes from
`run.panel(...)` and `run.artifact(...)` calls in [examples/panels_agent.py](examples/panels_agent.py).*

Agent Hub is a small, self-hosted web UI for **your own agents** running on **your own models**.

- Plug in any agent that speaks a small HTTP + SSE contract ([docs/protocol.md](docs/protocol.md)). Write it in any language,
  or use the Python SDK.
- Show what the agent is doing without writing UI code: it sends `panel` events (tables, lists, trees, graphs,
  metrics, progress, images, markdown) and the UI draws them.
- If you need a view of your own, ship a plugin: one script that runs in a sandboxed iframe ([docs/plugins.md](docs/plugins.md)).
- Models are either a **local OpenAI-compatible server** (Ollama, LM Studio, llama.cpp, vLLM) or a **commercial API key**
  (OpenAI, Anthropic, Google Gemini). Only the hub holds keys. Agents call the hub's `/v1` endpoint with `model="role:<role>"`.
- The UI comes in English and Japanese.

```
 Browser (UI)
   │  /api/*  (REST + SSE)
 ┌─┴─────────────────────────────┐
 │ Hub (one process)              │
 │  · agents and run records      │
 │  · model gateway /v1           │   OpenAI-compatible
 └─┬──────────────────────┬──────┘
   │ Agent Protocol v1     │ local server / OpenAI / Anthropic / Gemini
 your agents             models
   └── call the hub's /v1 for models (they never hold API keys)
```

## Quick start

Requirements: Python 3.12+ and [uv](https://docs.astral.sh/uv/), Node.js 20.19+ or 22.12+ (only to build the UI; CI uses 22).

```sh
git clone https://github.com/konnnyakuimo2000/agent-hub.git
cd agent-hub
uv sync --all-packages
(cd ui && npm ci && npm run build)          # builds the UI into hub/src/agenthub/ui_dist/
uv run agent-hub --examples                 # http://localhost:8100/ui/  (Ctrl+C stops it)
```

Or with Docker:

```sh
docker build -t agent-hub .
docker run -p 127.0.0.1:8100:8100 -v agent-hub-data:/data agent-hub   # only this PC can open it
```

The hub has no key by default, so keep it on `127.0.0.1`. Before opening the port to other machines, set
`AGENT_API_KEY` (see [Configuration](#configuration)).

**No API key needed to look around**: pick **Panels demo** in the menu above the chat and send any request. It pretends to
research and fills the activity pane (plan, pipeline, sources table, topic tree, numbers, a CSV output). **Echo** needs a
model: add one in Settings first.

Then, in the browser:

1. **Set up a model** (shown above the chat while there is none, and in Settings › Models): paste an API key and press
   **Use this model** on one of the suggested models. A local server (for example `http://localhost:11434/v1` for Ollama)
   is added in Settings › Models.
2. **Settings › Agent › Add**: enter the URL of an agent (with `--examples`, three example agents are already there).
3. Type a request.

## Write an agent

The smallest agent, with the Python SDK ([examples/echo_agent.py](examples/echo_agent.py)):

```python
from agenthub_sdk.runs import Done, Run, RunManager
from agenthub_sdk.service import agent_app

MANIFEST = {"id": "hello", "name": "Hello", "version": "1.0.0", "protocol": "1",
            "levels": [0], "extensions": [], "capabilities": []}

class HelloRuns(RunManager):
    def work(self, run: Run, payload):
        run.emit("status", text="Thinking…")
        return Done(f"You said: {run.request}")

def create_app():
    return agent_app(MANIFEST, HelloRuns(), lambda: {"checks": {}})
```

```sh
uv run uvicorn --factory my_agent:create_app --port 8120
```

Add `http://localhost:8120` in **Settings › Agent › Add**.

To show more than the report, emit steps and panels ([examples/panels_agent.py](examples/panels_agent.py)):

```python
run.emit("step.start", node="search")
run.panel("sources", "table", op="upsert", key="url", title="Sources",
          columns=[{"id": "title", "title": "Title"}, {"id": "url", "title": "URL", "format": "link"}],
          rows=[{"url": "https://example.org", "title": "Example", "status": "done"}])
run.emit("step.end", node="search", seconds=1.2)
```

To call a model, point any OpenAI client at the hub and ask for a role you named in the manifest's `model_roles`:

```python
from openai import OpenAI
llm = OpenAI(base_url="http://localhost:8100/v1", api_key=os.getenv("MODEL_KEY", "none"))
llm.chat.completions.create(model="role:chat", messages=[{"role": "user", "content": "Hi"}])
```

The user picks which model plays each role in the UI.

For a view of your own (drawn by your code in a sandboxed iframe), see [examples/plugin_agent](examples/plugin_agent) and
[docs/plugins.md](docs/plugins.md). Agents in other languages implement the HTTP + SSE contract in
[docs/protocol.md](docs/protocol.md); the JSON Schemas are in [protocol/](protocol/).

## See it in use

[Research-Agent](https://github.com/konnnyakuimo2000/Research-Agent) is a research agent built on Agent Hub: it searches the
web and your files, and writes a report whose citation numbers open the page and passage behind each claim. It ships its
own plugin for the research flow and runs with Docker or in GitHub Codespaces.

## Repository layout

| Path | What |
|---|---|
| `hub/` | The hub (Python, FastAPI): gateway (`/api`, `/ui`), model gateway (`/v1`), run records |
| `ui/` | The web UI (Svelte + TypeScript). The hub serves the build at `/ui` |
| `sdk/python/` | `agenthub_sdk`: the contract API server, runs, events, panels, received files |
| `plugin-api/` | TypeScript types of the plugin messages |
| `protocol/` | JSON Schemas: manifest, event envelope, panel event |
| `examples/` | `echo_agent` (level 0), `panels_agent` (steps and panels), `plugin_agent` (its own view) |
| `docs/` | [Protocol](docs/protocol.md), [plugins](docs/plugins.md) |

## Configuration

Everything can be done in the UI. For deployments, these files and variables are read when present:

| Setting | Meaning |
|---|---|
| `--data` / `HUB_DATA` | Where runs, model keys and spend are kept (default `./hub-data`) |
| `--agents` / `AGENTS_CONFIG` | `agents.toml`: agents to register at start |
| `--models` / `MODELS_CONFIG` | `models.toml`: models and roles to register at start |
| `HUB_TITLE` | The name shown at the top left and in the browser tab (default `Agent Hub`) |
| `HUB_LOGO` | An SVG file for the mark at the top left and the tab icon (default: the Agent Hub mark). Lines and shapes take the text colour; give dots `class="dot"` to fill them. Scripts, links and external references are removed |
| `HUB_ICONS` | A folder with `icon-192.png`, `icon-512.png` and `apple-touch-icon.png`: the icons of the installed app (default: the Agent Hub icons). `HUB_TITLE` also names the installed app |
| `AGENT_API_KEY` | Require this key for the UI and `/api` (recommended when the hub is reachable from other machines) |
| `MODEL_GATEWAY_KEY` | Key agents must send to `/v1` (defaults to `AGENT_API_KEY`) |
| `HUB_TRUST_PROXY_LOGIN` | `1` when the proxy in front already makes people log in (a **private** GitHub Codespaces port): requests through it need no `AGENT_API_KEY`. Never set it behind a proxy anyone can reach (Caddy, a public port) |

In `models.toml`, a model with `requires_env = ["SOME_URL"]` is left out (not loaded, never called, not checked) when any
of those variables is empty, so one file can describe a server that only exists in some environments. Roles that pointed
to it fall back to the default model. With no model at all the hub still starts; requests then get a 503 that says how
to add one. A model that is unavailable (no key, or an external model with no `price`) never becomes the default, and
the hub never switches to another model on its own.

When an API key is checked, prices and capabilities come from a built-in table (Claude), the provider's own list, or
OpenRouter's public model list (`https://openrouter.ai/api/v1/models`, read without any key; cached for 6 hours). Set
`MODEL_PRICE_LOOKUP=off` to skip that request. A model whose price is found nowhere can be added only when the user
enters a price or ticks "use it without a price"; such a model is shown as "price unknown", its calls are counted as
unmeasured, and the spending limit cannot stop it. **Use this model** makes the model the hub's default (kept in the
keys file across restarts) and this browser's choice for every role.

Spending limits (`[limits]` `daily_usd`, `run_usd`): before each priced call the hub reserves its largest likely cost,
from the input length (characters as tokens, 2,000 tokens per image) and the output cap. The output cap is the request's
`max_tokens` / `max_completion_tokens`, else the model's `max_tokens`, and the hub sends that cap upstream. Near the limit
it lowers the cap to what is left (never below 1,024 tokens; otherwise the call is refused). The estimate can still be
exceeded when a provider counts more input tokens than characters, or when the model takes no output cap (`drop_params`
lists it), so keep some margin.

With `AGENT_API_KEY` set, the browser UI sends the key only in the `Authorization` header. `POST /api/session` sets an
HttpOnly, SameSite=Strict cookie derived from the key; it lets `GET` requests (the event stream, images, files) through
without the key in the URL, and nothing else. `?key=` in a URL is still accepted (the desktop app and plugins use it),
is removed from the address bar after the UI reads it, and is masked in the access log.

## Development

```sh
uv run python -m pytest -q          # hub and SDK
cd ui
npx vitest run                      # UI unit tests
npx svelte-check --threshold error
npx playwright test                 # UI end-to-end tests (mocked API)
```

## Security, privacy and contributing

[SECURITY.md](SECURITY.md) · [PRIVACY.md](PRIVACY.md) · [CONTRIBUTING.md](CONTRIBUTING.md) · [CHANGELOG.md](CHANGELOG.md)

## License

[Apache License 2.0](LICENSE)
