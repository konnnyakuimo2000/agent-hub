# Agent Protocol v1

An agent is an HTTP service. The hub calls it; the browser never does. Anything that serves the endpoints below
can be plugged in: the Python SDK (`agenthub_sdk`) is one way to write it, not a requirement.

JSON Schemas for the manifest, the event envelope and the panel event are in [`protocol/`](../protocol).

## Levels

| Level | Endpoints | What the UI can do |
|---|---|---|
| 0 | `GET /agent/v1/manifest`, `POST /agent/v1/runs`, `GET /agent/v1/runs/{id}/events` | Request, streamed report, history |
| 1 | + `GET /agent/v1/runs/{id}`, `POST …/input`, `POST …/control`, `GET …/result`, `GET /agent/v1/health` | Steps, questions, pause / cancel, per-run settings, artifacts, panels |

An agent says which levels it implements in its manifest (`levels: [0]` or `[0, 1]`).

If the agent was registered with a key, the hub sends `Authorization: Bearer <key>` on every call.

## Endpoints

| Method and path | Body / reply |
|---|---|
| `GET /agent/v1/manifest` | The manifest (below) |
| `POST /agent/v1/runs` | `{input: {text, files?}, settings: {...}, models: {role: model}}` → `{run_id, status}` |
| `GET /agent/v1/runs/{id}` | `{run_id, status, question?}`; status is `running`, `paused`, `waiting`, `done`, `error` or `cancelled` |
| `GET /agent/v1/runs/{id}/events` | Server-sent events (below). Resumes after `?after=<seq>` or `Last-Event-ID` |
| `POST /agent/v1/runs/{id}/input` | `{kind: "answer", text}`: the user's answer to a question |
| `POST /agent/v1/runs/{id}/control` | `{action: "pause" \| "resume" \| "cancel"}` |
| `GET /agent/v1/runs/{id}/result` | `{report, artifacts}` |
| `GET /agent/v1/health` | `{checks: {...}}`: whether what the agent needs (models, services) is reachable |
| `POST /agent/v1/files` | Optional (`capabilities: ["files"]`): raw bytes, headers `X-File-Id`, `X-File-Name` |
| `DELETE /agent/v1/files/{id}` | Optional: forget a received file |
| `GET /agent/v1/ui/plugin.js` | Optional: the agent's UI plugin ([plugins.md](plugins.md)) |

### The event stream

Each event is one SSE message whose `id` is the event's sequence number and whose `data` is an **envelope**:

```json
{"v": 1, "seq": 42, "t": 61.3, "run_id": "…", "task_id": "", "type": "step.start", "data": {"node": "search"}}
```

- `seq` counts from 1 without gaps; `t` is seconds since the run started.
- `task_id` is set when the event belongs to one task of a run with several tasks.
- When the run is over, send `event: end`. When the run waits for an answer, send `event: rest` and close
  (waiting can take hours; the hub reconnects after it sends the answer). While paused, keep the stream open with empty lines.

## Events

### Level 0

| Type | Data |
|---|---|
| `run.start` | `{request}` |
| `status` | `{text}`: one line about what the agent is doing now |
| `message.delta` | `{text}`: a piece of the report, streamed |
| `run.end` | `{report}`: the final report (Markdown). `[n]` marks become citation buttons |
| `run.error` | `{error}` |
| `run.cancelled` | `{}` |

### Level 1

| Type | Data |
|---|---|
| `task.created`, `task.start`, `task.end` | `{task_id, title?}`: for runs split into tasks |
| `step.start`, `step.end` | `{node, step?, seconds?}`: a step of the work. `node` matches `graph.nodes[].id` if the manifest has a graph |
| `question` / `run.waiting` | `{question}`: the agent asks the user and waits |
| `answer` | `{text}` |
| `run.paused`, `run.resumed`, `run.held` | `{}` (`run.held`: the pause took effect at a step boundary) |
| `artifact` | `{id, title, media_type, data, kind?}`: a result file. `text/markdown`, `text/csv`, `application/json` and `image/*` are shown in the UI |
| `panel` | A panel (below) |

### Your own events

Any other type must start with an extension the agent names in `manifest.extensions`, for example
`demo/v1:tick`. The SDK adds the prefix for you (the first extension). The shared UI shows such events only in the
event list; to draw them, ship a plugin.

## Panels

Panels are how an agent shows its work without UI code. Each `panel` event changes one panel, and panels appear
as tabs in the right-hand pane. Replaying a run's events draws the same panels.

```json
{"type": "panel", "task_id": "", "data": {
  "id": "sources", "title": "Sources", "widget": "table", "op": "upsert", "key": "url",
  "columns": [{"id": "title", "title": "Title"}, {"id": "url", "title": "URL", "format": "link"}],
  "rows": [{"url": "https://example.org", "title": "Example", "status": "done",
            "details": {"markdown": "Three facts were read from this page."}}]}}
```

- `op`: `set` (replace), `append`, `upsert` (replace items with the same `key`, default `id`), `remove`, `clear`.
- `widget`:

| Widget | Fields |
|---|---|
| `markdown` | `text` |
| `kv` | `items: [{label, value}]` |
| `metrics` | `items: [{label, value, unit?, max?}]` |
| `progress` | `value`, `max`, `label?` |
| `table` | `columns: [{id, title, format?}]`, `rows: [{...}]` |
| `list` | `items: [{id, title, sub?, status?, badge?}]` |
| `tree` | `nodes: [{id, parent, label, sub?, status?, badge?}]` |
| `graph` | `nodes: [{id, label, status?}]`, `edges: [[from, to]]` |
| `images` | `items: [{src, caption?, link?}]` |

- Any item can have `status`: `planned`, `running`, `done`, `failed` or `skipped`. The UI picks the colours.
- Any item can have `details` (`{markdown}` or `{kv: [[label, value]]}`), shown when the user clicks the item.
- The manifest's `panels: [{id, title, widget}]` can fix the order of the tabs before the first event.

In Python: `run.panel(id, widget, op="set", title=…, **fields)` and `run.artifact(id, title, media_type, data)`.

## The manifest

```json
{
  "id": "my-agent", "name": "My agent", "version": "1.0.0", "protocol": "1",
  "description": "What it does, in one line",
  "levels": [0, 1],
  "extensions": ["demo/v1"],
  "capabilities": ["questions", "pause", "cancel", "files"],
  "model_roles": [{"role": "chat", "title": "Chat", "needs": ["json_schema"]}],
  "settings_schema": {"type": "object", "properties": {
    "max_seconds": {"type": "integer", "title": "Time limit (s)", "default": 300, "minimum": 60, "maximum": 3600}}},
  "presets": {"quick": {"title": "Quick", "values": {"max_seconds": 60}}},
  "graph": {"nodes": [{"id": "plan", "label": "Plan"}, {"id": "answer", "label": "Answer"}], "edges": [["plan", "answer"]]},
  "panels": [{"id": "sources", "title": "Sources", "widget": "table"}],
  "files": {"accept": [".pdf", ".txt"], "max_bytes": 20000000, "max_files": 5},
  "ui": {"greeting": "What should I look into?", "placeholder": "Ask anything", "plugin": "/agent/v1/ui/plugin.js"}
}
```

Only `id`, `name`, `version`, `protocol` and `levels` are required.

- `model_roles`: the kinds of model the agent needs. The user picks a model for each role (or one model for all).
  `needs` lists capabilities a model must have to be offered for the role (`json_schema`, `vision`).
- `settings_schema`: a JSON Schema (flat object of `integer`, `number`, `boolean`, `string` and `enum`) for the
  per-run settings the UI shows under the input box. `presets` are named sets of values.
- `graph`: the steps of the agent, drawn as a flow; `step.*` events light them up.
- `ui`: words for the empty chat and the input box, and the plugin.

## Models

Agents do not hold model keys. They call the hub's OpenAI-compatible endpoint:

```
POST {hub}/v1/chat/completions   model = "role:<role>"
```

The hub sends the call to the model the user chose for that role in this run (or in Settings), and counts the
cost of commercial APIs. The headers `X-Model-Budget: <run id>` and `X-Model-Role: <role>` let the hub attribute the
call to a run; `agenthub.llm.RoleLLM` adds them for you.
