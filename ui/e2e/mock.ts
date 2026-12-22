// /api の返事を決める（ハブの代わり）。形は src/types/api.ts と同じ
import type { Page, Route } from "@playwright/test";

// 段階（step.*）を出す 1 段のエージェント（共通の流れの図と木で描く）
export const AGENT = {
  id: "steps", name: "Steps", version: "1", description: "", levels: [0, 1], extensions: [],
  capabilities: ["questions", "pause", "cancel"], ok: true, error: null, default: true, ui: {},
  settings_schema: { type: "object", properties: {
    max_seconds: { type: "integer", title: "時間の上限（秒）", default: 900, minimum: 420, maximum: 3600 },
    images: { type: "boolean", title: "画像も探す", default: true } } },
  presets: { quick: { title: "すばやく", values: { max_seconds: 420 } } },
  model_roles: [{ role: "chat", title: "答え", needs: [] }],
  graph: { nodes: [{ id: "start", label: "依頼", kind: "terminal" }, { id: "plan", label: "計画", kind: "hub" },
    { id: "search", label: "検索", kind: "step" }, { id: "respond", label: "報告", kind: "step" }, { id: "end", label: "終わり", kind: "terminal" }],
    edges: [["start", "plan"], ["plan", "search"], ["search", "plan"], ["plan", "respond"], ["respond", "end"]] },
};
export const CHAT = { ...AGENT, id: "chat", name: "チャット", levels: [0], extensions: [], default: false, background: true, ui: {} };

// コードなしでパネルを出すエージェント（examples/panels_agent.py の形）
export const PANELS_AGENT = { ...AGENT, id: "panels-demo", name: "Panels demo", default: false, extensions: [], graph: null, ui: {},
  settings_schema: { type: "object", properties: {} }, presets: {}, panels: [{ id: "plan", title: "Plan", widget: "list" }] };
export const PANELS_RUN = { id: "20261222-120000-pane", agent: "panels-demo", request: "tea", status: "done", question: "", created: 1795700000,
  events: 9, seconds: 9, models: {}, settings: {}, effective_settings: null };
const PANEL_EVENTS: [string, Record<string, unknown>][] = [
  ["run.start", { request: "tea" }],
  ["panel", { id: "plan", widget: "list", title: "Plan", items: [{ id: "a", title: "Search", status: "planned" }, { id: "b", title: "Read", status: "planned" }] }],
  ["step.start", { node: "Search" }],
  ["panel", { id: "plan", widget: "list", op: "upsert", items: [{ id: "a", status: "done" }] }],
  ["panel", { id: "sources", widget: "table", title: "Sources", key: "url", columns: [{ id: "title", title: "Title" }, { id: "url", title: "URL", format: "link" }],
    rows: [{ url: "https://example.org/", title: "Example Domain", status: "done", details: { markdown: "Read **Example**" } }] }],
  ["panel", { id: "topics", widget: "tree", title: "Topics", nodes: [{ id: "r", label: "tea" }, { id: "c", parent: "r", label: "green tea", status: "done" }] }],
  ["step.end", { node: "Search", seconds: 1 }],
  ["artifact", { id: "s.csv", title: "Sources table", media_type: "text/csv", data: "title,url\nExample,https://example.org/" }],
  ["run.end", { report: "# tea\nDone." }],
];

// 自分の図をプラグイン（examples/plugin_agent/plugin.js）で描くエージェント
export const PLUGIN_AGENT = { ...AGENT, id: "plugin-demo", name: "Plugin demo", default: false, extensions: ["demo/v1"], graph: null,
  ui: { plugin: "/agent/v1/ui/plugin.js" }, settings_schema: { type: "object", properties: {} }, presets: {} };
export const PLUGIN_RUN = { ...PANELS_RUN, id: "20261222-120000-plug", agent: "plugin-demo", request: "count to three" };
const PLUGIN_EVENTS: [string, Record<string, unknown>][] = [
  ["run.start", { request: "count to three" }],
  ["demo/v1:tick", { n: 1 }], ["demo/v1:tick", { n: 2 }], ["demo/v1:tick", { n: 3 }],
  ["run.end", { report: "Counted to three [1]." }],
];

export const DONE_RUN = {
  id: "20261125-134518-f70c", agent: "steps", request: "東京タワーの高さ", status: "done", question: "", created: 1795700000,
  events: 8, seconds: 40, models: {}, settings: { images: false }, effective_settings: { max_seconds: 900, images: false },
};
const EVENTS: [string, Record<string, unknown>][] = [
  ["run.start", { request: "東京タワーの高さ" }],
  ["step.start", { node: "plan", step: 1 }], ["step.end", { node: "plan", step: 1, seconds: 1 }],
  ["step.start", { node: "search", step: 2 }], ["step.end", { node: "search", step: 2, seconds: 2 }],
  ["step.start", { node: "respond", step: 3 }], ["step.end", { node: "respond", step: 3, seconds: 3 }],
  ["run.end", { report: "## 答え\n東京タワーの高さは 333 m です。" }],
];

export function sse(runId: string): string {
  const rows = runId === PANELS_RUN.id ? PANEL_EVENTS : runId === PLUGIN_RUN.id ? PLUGIN_EVENTS : EVENTS;
  const lines = rows.map(([type, data], i) => {
    const env = { v: 1, seq: i + 1, t: i * 2, run_id: runId, task_id: "", type, data };
    return `id: ${env.seq}\ndata: ${JSON.stringify(env)}\n\n`;
  });
  return lines.join("") + "event: end\ndata: {}\n\n";
}

const json = (route: Route, body: unknown, status = 200) =>
  route.fulfill({ status, contentType: "application/json", body: JSON.stringify(body) });

const PLUGIN = "../examples/plugin_agent/plugin.js";   // ui/ から見た場所（playwright は ui/ で動く）
/** プラグインの iframe（見えているもの） */
export const stage = (page: Page) => page.frameLocator("iframe.plugin:visible");

/** 画面が呼ぶ /api をすべて受ける。送られた依頼（POST /api/runs の中身）を posted に積む */
export async function mockApi(page: Page, runs: Record<string, unknown>[] = [DONE_RUN], key = "", extraAgents: unknown[] = []) {
  const posted: any[] = [];
  await page.route("**/plugins/*/plugin.js", (route) => route.fulfill({ status: 200, contentType: "text/javascript", path: PLUGIN }));
  await page.route("**/api/**", async (route) => {
    const req = route.request(), url = new URL(req.url()), path = url.pathname;
    // 鍵を求めるハブ（AGENT_API_KEY）。EventSource は ?key= で送る
    if (key && req.headers()["authorization"] !== `Bearer ${key}` && url.searchParams.get("key") !== key) return json(route, { detail: "API キーが違います" }, 401);
    if (path === "/api/agents") return json(route, { agents: [AGENT, CHAT, ...extraAgents], default: "steps" });
    if (path === "/api/models" || path === "/api/models/status") return json(route, { available: false });
    if (path === "/api/plugins/asset-key") return json(route, { key: "" });
    if (path === "/api/status") return json(route, { agent: "steps", ok: true, checks: {} });
    if (path === "/api/runs" && req.method() === "POST") {
      const body = req.postDataJSON(); posted.push(body);
      return json(route, { id: "20261127-120000-new0", agent: body.agent, models: body.models, settings: body.settings });
    }
    if (path === "/api/runs") return json(route, { runs });
    if (path.endsWith("/usage")) return json(route, { answered: [], usd: 0 });
    if (path.endsWith("/events")) {
      const id = decodeURIComponent(path.split("/")[3]);
      return route.fulfill({ status: 200, contentType: "text/event-stream", body: sse(id) });
    }
    if (path.startsWith("/api/favicon")) return route.fulfill({ status: 404 });
    return json(route, { detail: `テストで決めていない: ${path}` }, 404);
  });
  return posted;
}
