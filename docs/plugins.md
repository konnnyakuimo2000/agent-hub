# UI plugins

Most agents do not need one: steps, questions, artifacts and [panels](protocol.md#panels) cover tables, lists,
trees, graphs, metrics and images. Write a plugin when you want a view of your own (an animation, a map, a custom chart).

A plugin is **one script**. It draws the right-hand pane of the UI for runs of your agent, and gets the run's
events as they happen (and again when a run is replayed).

A complete example in plain JavaScript, with no build step: [examples/plugin_agent/plugin.js](../examples/plugin_agent/plugin.js).

## How it is loaded

1. The agent names the script in its manifest: `"ui": {"plugin": "/agent/v1/ui/plugin.js"}`.
   With the Python SDK, pass `ui_dir=` to `agent_app`: it serves `plugin.js` (and other `.js` / `.css` files) from
   that folder and adds `ui.plugin` to the manifest when the file exists.
2. The hub fetches it from the agent and serves it at `/plugins/<agent id>/plugin.js`. It keeps a copy, so old runs
   still replay when the agent is down.
3. The UI opens `plugin-frame.html#agent=<id>&lang=<en|ja>` in an iframe with
   `sandbox="allow-scripts allow-popups allow-popups-to-escape-sandbox"`, and that page loads the script as a
   classic script (not a module: bundle it, for example as an IIFE).

The frame has an opaque origin: the plugin cannot read the UI's storage, its key, the hub's API or other runs.
It only sees what the UI posts to it. Links open in a new tab (`<base target="_blank">`).

## Messages

Types are in [plugin-api/index.ts](../plugin-api/index.ts). Every message is a plain object with a `type`.

```
plugin                          UI
  hello  ───────────────────▶
         ◀───────────────────  init   {agent, lang, theme, assetKey}
  ready  ───────────────────▶          {views, panels?, cite?}
         ◀───────────────────  reset  {run, replay, tasks, scope, forget}
         ◀───────────────────  batch  {items: [{type: "event", e} | {type: "feed", e, instant}]}
         ◀───────────────────  view   {id}          (the user pressed one of your view buttons)
         ◀───────────────────  cite   {n}           (the user pressed [n] in the report)
         ◀───────────────────  theme  {theme}
  status / file / scope / details ─▶  (any time)
```

### UI → plugin

| Message | Meaning |
|---|---|
| `init` | The agent's manifest, the UI language, the theme (`light` or `dark`), and `assetKey` (below). Answer with `ready` |
| `reset` | A run was opened (`forget: true`: drop everything) or the user changed which task is shown (`scope`) |
| `batch` | Events, in order. An `event` item comes **once for every event of the run** (count things here). A `feed` item comes for the events **of what is on screen** (draw them); after `reset` the UI sends them again with `instant: true` (draw without animation) |
| `view` | Show one of the views you named in `ready` |
| `cite` | The user pressed citation `[n]` in the report (only if you said `cite: true`) |
| `theme` | `{theme}`: `"light"` or `"dark"`. The user switched (Settings › Display, or the button at the bottom left) or the OS did. `init` carries the current one. Set `document.documentElement.dataset.theme` and style from it |

Events are flattened: `{type, seq, t, task_id, ...data}`, and your extension prefix is removed
(`demo/v1:tick` arrives as `tick`).

### Plugin → UI

| Message | Meaning |
|---|---|
| `hello` | Sent once when the script has loaded |
| `ready` | `views: [{id, label, title?}]`: a button for each view. `panels`: ids of panels you draw yourself (their tabs are hidden). `cite: true`: send citation clicks to you |
| `status` | `{text}`: the one-line status under the chat |
| `file` | `{name}`: a file the agent read, shown on the request |
| `scope` | `{id}`: open one task of the run (`"all"` for the whole run) |
| `details` | `{title, markdown?, kv?}`: show details in the UI's drawer. Text only: the UI escapes it |

## Icons and images

The plugin cannot call the hub's API. For site icons and images found during the run, use the `assetKey` from
`init`: it opens only `/api/favicon?host=…&key=…` and `/api/image?src=…&run=…&key=…`, nothing else.
It is empty when the hub has no key.

## A minimal plugin

```js
(function () {
  const send = (m) => window.parent.postMessage(m, "*");
  const main = document.body.appendChild(document.createElement("main"));
  let seen = 0;
  window.addEventListener("message", (ev) => {
    if (ev.source !== window.parent) return;
    const m = ev.data;
    if (m.type === "init") send({ type: "ready", views: [{ id: "main", label: "Main" }] });
    if (m.type === "reset" && m.forget) { seen = 0; main.textContent = ""; }
    if (m.type === "batch") for (const it of m.items) if (it.type === "feed") main.textContent = `${++seen} events`;
  });
  send({ type: "hello" });
})();
```

With TypeScript, import the types and the two helpers (`send`, `listen`) from `plugin-api/index.ts` and bundle with
any tool that writes a single IIFE file (for example Vite with `build.lib.formats: ["iife"]`).
