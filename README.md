# Agent Hub

[Quick start](#quick-start) · [Write an agent](#write-an-agent) · [HTTP + SSE protocol](docs/protocol.md) · [Configuration](#configuration)

**Give your agent a self-hosted web interface.** Stream progress, display sources in a table and let users inspect files as the agent works. Send events with the Python SDK or implement the HTTP and Server-Sent Events (SSE) protocol in any language.

<a href="https://github.com/konnnyakuimo2000/agent-hub/releases/download/v0.1.0-beta.1/agent-hub-demo.mp4">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="docs/media/panels-demo-sources.png">
    <img src="docs/media/agent-hub-demo.webp" alt="The Panels demo streams a plan and pipeline, opens a source and previews the CSV output. Click to download the MP4.">
  </picture>
</a>

[Download the demo (MP4, 25 seconds, 0.7 MB)](https://github.com/konnnyakuimo2000/agent-hub/releases/download/v0.1.0-beta.1/agent-hub-demo.mp4) · The [Panels demo](examples/panels_agent.py) simulates research using sample data. **No model or API key required.**

## Quick start

Clone the repository, then choose Docker or a local Python environment.

```sh
git clone https://github.com/konnnyakuimo2000/agent-hub.git
cd agent-hub
```

### Docker

```sh
docker build -t agent-hub .
docker run --rm -p 127.0.0.1:8100:8100 -v agent-hub-data:/data agent-hub
```

The named volume keeps your settings and runs after you stop the container.

### Python and Node.js

Use Python 3.12+ and [uv](https://docs.astral.sh/uv/) for the hub. To build the UI, use a current patch release of Node.js 22 or 24.

```sh
uv sync --all-packages
npm --prefix ui ci
npm --prefix ui run build
uv run agent-hub --examples
```

### Try the demo

1. Open [Agent Hub](http://localhost:8100/ui/) and select **Panels demo** above the chat.
2. Send `Compare green tea and black tea`. Watch **Plan** and **Pipeline** update as the agent sends events.
3. Open a row in **Sources**, explore **Topics**, then select the CSV in **Outputs**.

Both setups start the example agents. Press **Ctrl+C** in the terminal to stop the hub. The default setup has no sign-in. Keep it on `127.0.0.1` and review [access settings](#configuration) before making it reachable from another machine.

### Connect a model

The bundled **Echo** agent uses a model. Add one in **Settings → Models**, then select **Echo** above the chat.

- **Hosted provider** — Select **Set up a model**, paste your API key and choose **Use this model**.
- **Local server** — Add an OpenAI-compatible endpoint such as Ollama, LM Studio, llama.cpp or vLLM. For Ollama on the same machine, use `http://localhost:11434/v1` with the Python setup or `http://host.docker.internal:11434/v1` from Docker Desktop if the server accepts connections from the container.

## Write an agent

With the Python setup running, save this as `my_agent.py` in the repository root. This agent echoes the request and displays a table without calling a model.

```python
from agenthub_sdk.runs import Done, Run, RunManager
from agenthub_sdk.service import agent_app

MANIFEST = {
    "id": "hello", "name": "Hello", "version": "1.0.0", "protocol": "1",
    "levels": [0, 1], "extensions": [], "capabilities": [],
}


class HelloRuns(RunManager):
    def work(self, run: Run, payload):
        run.emit("step.start", node="count")
        run.panel(
            "summary", "table", title="Request summary",
            columns=[{"id": "characters", "title": "Characters"}],
            rows=[{"characters": len(run.request)}],
        )
        run.emit("step.end", node="count")
        return Done(f"You said: {run.request}")


def create_app():
    return agent_app(MANIFEST, HelloRuns(), lambda: {"checks": {}})
```

Start the agent in a second terminal from the same directory.

```sh
uv run uvicorn --factory my_agent:create_app --port 8120
```

In **Settings → Agent → Add an agent**, enter `http://127.0.0.1:8120` and click **Check and add**. Select **Hello** and send `Hello world`. The report echoes your request and the **Request summary** table shows 11 characters.

### Add panels, models or custom views

- [Panels demo](examples/panels_agent.py) uses `run.panel(...)` for lists, tables, graphs and progress. Use `run.artifact(...)` to attach a downloadable file.
- [Echo](examples/echo_agent.py) declares a `chat` role in `model_roles`. The user chooses a model for that role in the UI. The agent calls the hub’s OpenAI-compatible `/v1` endpoint with `model="role:chat"` and the hub holds the provider key.
- [Plugin demo](examples/plugin_agent) shows how to draw your own view in a sandboxed iframe. See the [plugin guide](docs/plugins.md).
- For other languages, use the [HTTP + SSE protocol](docs/protocol.md) and [JSON schemas](protocol/).

<details>
<summary>Call the hub with the OpenAI Python client</summary>

Once you have assigned a model to the `chat` role, run this in the Python environment. If your hub requires authentication, set `MODEL_KEY` in the client environment to the hub’s gateway key.

```python
import os

from openai import OpenAI

client = OpenAI(
    base_url="http://127.0.0.1:8100/v1",
    api_key=os.getenv("MODEL_KEY") or "none",
)
response = client.chat.completions.create(
    model="role:chat",
    messages=[{"role": "user", "content": "Hi"}],
)
print(response.choices[0].message.content)
```

</details>

## See it in use

[Research-Agent](https://github.com/konnnyakuimo2000/Research-Agent) searches the web and uploaded files. Its plugin lets you trace a citation from a comparison table to the source passage. Try it in GitHub Codespaces or run it locally with Docker.

## How it works

The browser UI supports English and Japanese. The hub serves the UI, stores run history and routes model calls.

```text
Browser  ── REST + SSE ──►  Agent Hub  ── Agent Protocol v1 ──►  Your agent
                             │    ▲                                │
                             │    └──────── /v1 (model role) ──────┘
                             ▼
                      Local or hosted model
```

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

Add agents and models from the UI or load them from configuration files. Use environment variables to set access controls and branding.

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

### Models and pricing

- The hub can start without a model. **Panels demo** still works. Calls to the model gateway return HTTP 503 until you configure a model.
- In `models.toml`, set `requires_env = ["SOME_URL"]` to skip a model when a required variable is empty. Roles pointing to a skipped model use the default. **Use this model** saves the hub default across restarts and selects it for every role in the current browser.
- When checking an API key, the hub looks up prices and capabilities in its built-in Claude table, the provider's catalog or [OpenRouter's public catalog](https://openrouter.ai/api/v1/models). The public lookup sends no key and is cached for six hours. Set `MODEL_PRICE_LOOKUP=off` to skip it.
- If a price is missing, enter it manually or explicitly allow unpriced calls. **Spending limits cannot stop unpriced calls.** The hub marks these calls as unmeasured.
- Spending limits (`[limits]` `daily_usd`, `run_usd`): before each priced call the hub reserves its largest likely cost, from the input length (characters as tokens, 2,000 tokens per image) and the output cap. The output cap is the request's `max_tokens` / `max_completion_tokens`, else the model's `max_tokens`, and the hub sends that cap upstream. Near the limit it lowers the cap to what is left (never below 1,024 tokens; otherwise the call is refused).
  The estimate can still be exceeded when a provider counts more input tokens than characters, or when the model takes no output cap (`drop_params` lists it), so keep some margin.

### Access

Keep the default local binding for personal use. Before exposing the hub to other machines, set `AGENT_API_KEY` and use HTTPS. See [SECURITY.md](SECURITY.md).

The browser sends the key in the `Authorization` header. `POST /api/session` sets an HttpOnly, SameSite=Strict cookie for GET requests such as event streams, images and files. The UI still accepts `?key=` for compatibility, removes it from the address bar and masks it in the hub access log. Keep credentials out of shared URLs.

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
