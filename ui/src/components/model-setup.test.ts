// 「モデルを設定する」の窓（ModelSetup.svelte）: API キーを貼ってモデルを選ぶだけで使えるようにする
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { flushSync, mount, unmount } from "svelte";
import { get } from "svelte/store";
import ModelSetup from "./ModelSetup.svelte";
import { agents, catalog } from "../stores/state.ts";
import { setupOpen } from "../panels/models.ts";
import { current, initSettings } from "../panels/settings.ts";
import type { AgentInfo } from "../types/api.ts";

const AGENT = { id: "research", name: "調査", version: "1", description: "", levels: [0, 1], extensions: [], capabilities: [],
  graph: null, settings_schema: {}, presets: {}, model_roles: [{ role: "extract", title: "読み取り", needs: ["json_schema"] }],
  ok: true, error: null, default: true } as unknown as AgentInfo;
const KEY = "sk-ant-api03-TESTKEY-anthropic-1234";
const CHECKED = { provider: "anthropic", provider_title: "Anthropic（Claude）", models: [
  { model: "claude-new-6", title: "Claude New 6", capabilities: ["json_schema", "vision"], price: { input_per_mtok: 4, output_per_mtok: 20 },
    price_source: "public", recommended: true },
  { model: "claude-old", title: "Claude Old", capabilities: ["json_schema"], price: null } ] };

let app: ReturnType<typeof mount>;
let calls: { url: string; body: any }[];
function serve(routes: Record<string, unknown>) {
  calls = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    const body = init?.body ? JSON.parse(String(init.body)) : null;
    calls.push({ url: String(url), body });
    const path = new URL(String(url), "http://x").pathname;
    return { ok: true, status: 200, json: async () => routes[path] ?? {} };
  }));
}
const settle = () => new Promise((r) => setTimeout(r, 0)).then(() => flushSync());
const $ = (sel: string) => document.querySelector(sel) as HTMLElement;
const posted = (path: string) => calls.filter((c) => c.url.endsWith(path) && c.body);

beforeEach(() => {
  localStorage.clear();
  document.body.innerHTML = `<textarea id="input"></textarea><div id="root"></div>`;
  agents.set({ research: AGENT });
  initSettings("research");
  serve({ "/api/models/keys/check": CHECKED, "/api/models/keys": { id: "anthropic-x", added: ["anthropic-claude-new-6"], default: "anthropic-claude-new-6" },
          "/api/models": { available: true, default: "anthropic-claude-new-6", roles: {}, models: [
            { id: "anthropic-claude-new-6", title: "Claude New 6", capabilities: ["json_schema", "vision"], available: true, external: true,
              price: { input_per_mtok: 4, output_per_mtok: 20 } }] } });
  app = mount(ModelSetup, { target: document.getElementById("root")! });
  setupOpen.set(true); flushSync();
});
afterEach(() => { setupOpen.set(false); flushSync(); unmount(app); vi.unstubAllGlobals(); catalog.set(null); });

async function paste(key = KEY) {
  const input = $("#setupKey") as HTMLInputElement;
  input.value = key; input.dispatchEvent(new Event("input")); flushSync();
  ($("#setupCheck") as HTMLButtonElement).click(); await settle(); await settle();
}

describe("モデルを設定する", () => {
  it("鍵を貼って確かめると、おすすめを大きく、ほかを一覧に出す（値段と能力つき）", async () => {
    await paste();
    expect(posted("/api/models/keys/check")[0].body).toEqual({ key: KEY });
    expect($("#setupRecommended").textContent).toContain("Claude New 6");
    expect($("#setupRecommended").textContent).toContain("入力 $4・出力 $20");
    expect($("#setupRecommended").textContent).toContain("OpenRouter の公開の一覧");
    expect($("#setupList").textContent).toContain("Claude Old");
    expect($("#setupList").textContent).toContain("値段が分かりません");
  });

  it("「このモデルを使う」で、窓口に足して既定にし、このブラウザでもすべての役割に使う", async () => {
    await paste();
    ($('[data-use="claude-new-6"]') as HTMLButtonElement).click(); await settle(); await settle();
    const add = posted("/api/models/keys")[0].body;
    expect(add.key).toBe(KEY);
    expect(add.default).toBe(true);
    expect(add.models).toEqual([{ model: "claude-new-6", title: "Claude New 6", capabilities: ["json_schema", "vision"],
      price: { input_per_mtok: 4, output_per_mtok: 20 }, context_tokens: 0 }]);
    expect(current().models).toEqual({ all: "anthropic-claude-new-6", roles: {} });
    expect(JSON.parse(localStorage.getItem("models:research")!)).toEqual({ all: "anthropic-claude-new-6", roles: {} });
    expect($("#modelSetup").textContent).toContain("これからは Claude New 6 を使います");
    expect(JSON.stringify({ ...localStorage })).not.toContain(KEY);        // 鍵はブラウザに残さない
    ($("#setupStart") as HTMLButtonElement).click(); flushSync();
    expect(get(setupOpen)).toBe(false);
  });

  it("値段が分からないモデルは、値段を入れるか「値段なしで使う」を選ぶまで足さない", async () => {
    await paste();
    ($('[data-use="claude-old"]') as HTMLButtonElement).click(); await settle();
    expect(posted("/api/models/keys")).toHaveLength(0);
    expect($("#modelSetup").textContent).toContain("値段を 2 つとも入れるか");
    ($('[data-unpriced="claude-old"]') as HTMLInputElement).click(); flushSync();
    ($('[data-use="claude-old"]') as HTMLButtonElement).click(); await settle(); await settle();
    const m = posted("/api/models/keys")[0].body.models[0];
    expect(m.unpriced).toBe(true);
    expect(m.price).toEqual({});
  });

  it("値段を入れれば、その値段で足す", async () => {
    await paste();
    const inp = $('[data-in="claude-old"]') as HTMLInputElement, out = $('[data-out="claude-old"]') as HTMLInputElement;
    inp.value = "1.5"; inp.dispatchEvent(new Event("input")); out.value = "6"; out.dispatchEvent(new Event("input")); flushSync();
    ($('[data-use="claude-old"]') as HTMLButtonElement).click(); await settle(); await settle();
    const m = posted("/api/models/keys")[0].body.models[0];
    expect(m.price).toEqual({ input_per_mtok: 1.5, output_per_mtok: 6 });
    expect(m.unpriced).toBeUndefined();
  });

  it("鍵の形が分かる長さまで貼ると、ボタンを押さなくても確かめる", async () => {
    const input = $("#setupKey") as HTMLInputElement;
    input.value = "sk-ant-short"; input.dispatchEvent(new Event("input", { bubbles: true })); flushSync();
    await new Promise((r) => setTimeout(r, 700));
    expect(posted("/api/models/keys/check")).toHaveLength(0);           // 短すぎる・形が分からないうちは送らない
    input.value = KEY; input.dispatchEvent(new Event("input", { bubbles: true })); flushSync();
    await new Promise((r) => setTimeout(r, 700)); await settle();
    expect(posted("/api/models/keys/check")).toHaveLength(1);
  });

  it("Esc で閉じる", () => {
    document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" })); flushSync();
    expect(get(setupOpen)).toBe(false);
    expect(document.getElementById("modelSetup")).toBeNull();
  });
});
