// プラグインの橋渡し（core/plugin.ts）: sandbox の iframe、hello → init → ready の順、読み込まれる前のものを順に送る、
// イベントはまとめて 1 通、ほかの窓からのメッセージは受けない
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { PluginHost, frameUrl, pluginOf } from "./plugin.ts";
import { connect } from "./api.ts";
import type { AgentInfo } from "../types/api.ts";

const AGENT = { id: "research", name: "Research", ok: true, extensions: ["research/v1"], ui: { plugin: "/agent/v1/ui/plugin.js" } } as unknown as AgentInfo;
const tick = () => new Promise((r) => setTimeout(r, 0));
let host: PluginHost, sent: any[], on: Record<string, ReturnType<typeof vi.fn>>;

function fromPlugin(data: unknown, source: unknown = host.frame.contentWindow) {
  window.dispatchEvent(new MessageEvent("message", { data, source: source as Window }));
}

beforeEach(() => {
  document.body.innerHTML = `<div id="flow"></div>`;
  vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({ key: "asset-123" }), { status: 200 })));
  on = { ready: vi.fn(), status: vi.fn(), file: vi.fn(), scope: vi.fn(), details: vi.fn() };
  host = new PluginHost(AGENT, document.getElementById("flow")!, on as any);
  sent = [];
  vi.spyOn(host.frame.contentWindow!, "postMessage").mockImplementation((m: unknown) => { sent.push(m); });
});
afterEach(() => { host.destroy(); vi.unstubAllGlobals(); });

describe("プラグインの橋渡し", () => {
  it("同じ出どころにしない sandbox の iframe で、エージェントと言語を URL で渡す", () => {
    expect(host.frame.getAttribute("sandbox")).toBe("allow-scripts allow-popups allow-popups-to-escape-sandbox");
    expect(host.frame.getAttribute("sandbox")).not.toContain("allow-same-origin");
    expect(host.frame.src).toMatch(/plugin-frame\.html#agent=research&lang=(en|ja)$/);
  });

  it("hello に init（アイコンと画像の鍵）で答え、ready の後に、待たせていたものを順に送る。イベントは 1 通にまとめる", async () => {
    host.post({ type: "reset", run: "r1", replay: true, tasks: false, scope: "all", forget: true });
    host.event({ type: "run.start" }); host.feed({ type: "run.start" }, true); host.event({ type: "step.start" });
    await tick();
    expect(sent).toEqual([]);                               // まだ読み込まれていない
    fromPlugin({ type: "hello" }); await tick(); await tick();
    expect(sent[0]).toMatchObject({ type: "init", agent: { id: "research" }, assetKey: "asset-123" });
    fromPlugin({ type: "ready", views: [{ id: "flow", label: "Flow" }, { id: 3 }], panels: ["plan"], cite: true });
    await tick();
    expect(sent.slice(1).map((m) => m.type)).toEqual(["reset", "batch"]);
    expect(sent[2].items).toEqual([{ type: "event", e: { type: "run.start" } }, { type: "feed", e: { type: "run.start" }, instant: true }, { type: "event", e: { type: "step.start" } }]);
    expect(host.views).toEqual([{ id: "flow", label: "Flow", title: "" }]);   // 形の違う図は捨てる
    expect(host.panels).toEqual(["plan"]);
    expect(on.ready).toHaveBeenCalledWith(host);
    // 読み込まれた後も、間に挟んだ知らせの順を保つ
    sent = [];
    host.event({ type: "a" }); host.post({ type: "view", id: "tree" }); host.event({ type: "b" });
    await tick();
    expect(sent.map((m) => m.type)).toEqual(["batch", "view", "batch"]);
  });

  it("枠の boot に、画面が取ったプラグインのコードを渡す（枠からは取らない。ログインのある入口で断られるため）", async () => {
    const fetchMock = vi.fn(async () => new Response("window.loaded = 1;", { status: 200 }));
    vi.stubGlobal("fetch", fetchMock);
    fromPlugin({ type: "boot" }); await tick(); await tick();
    expect(fetchMock).toHaveBeenCalledWith(expect.stringMatching(/\/plugins\/research\/plugin\.js$/));
    expect(sent).toEqual([{ type: "code", code: "window.loaded = 1;" }]);
    fromPlugin({ type: "boot" }, window); await tick(); await tick();
    expect(sent.length).toBe(1);                            // ほかの窓からの boot には答えない
  });

  it("コードが取れなければ何も渡さない", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response("no", { status: 404 })));
    fromPlugin({ type: "boot" }); await tick(); await tick();
    expect(sent).toEqual([]);
  });

  it("枠の画像（/api/image・/api/favicon）は画面が取って Blob で渡す。ほかの住所・画像でないものは取らない", async () => {
    // 本文は文字列で作る（jsdom の Blob を Node の Response に渡すと、Node の版によって扱いが違うため）
    const fetchMock = vi.fn(async () => new Response("png-bytes", { status: 200, headers: { "content-type": "image/png" } }));
    vi.stubGlobal("fetch", fetchMock);
    const here = location.origin;
    fromPlugin({ type: "asset", id: 1, url: `${here}/api/image?run=r&src=a&key=k` });
    await vi.waitFor(() => expect(sent).toHaveLength(1));    // 取って読み終えるまで待つ（遅い PC でも）
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(sent[0]).toMatchObject({ type: "asset", id: 1 });
    expect(sent[0].blob?.size).toBe(9);                        // 中身（Blob）を渡した
    sent = [];
    fromPlugin({ type: "asset", id: 2, url: `${here}/api/runs` }); await tick(); await tick();
    fromPlugin({ type: "asset", id: 3, url: "https://evil.example/api/image?src=a" }); await tick(); await tick();
    expect(fetchMock).toHaveBeenCalledTimes(1);                // 決めた住所のほかは取らない
    expect(sent).toEqual([{ type: "asset", id: 2, blob: null }, { type: "asset", id: 3, blob: null }]);
    sent = [];
    vi.stubGlobal("fetch", vi.fn(async () => new Response("<html>", { status: 200, headers: { "content-type": "text/html" } })));
    fromPlugin({ type: "asset", id: 4, url: `${here}/api/favicon?host=a` });
    await vi.waitFor(() => expect(sent).toHaveLength(1));
    expect(sent).toEqual([{ type: "asset", id: 4, blob: null }]);   // ログインの画面などが返ったら渡さない
  });

  it("プラグインからの知らせを画面へ渡す。ほかの窓からのものは受けない", () => {
    fromPlugin({ type: "status", text: "ページを読んでいる" });
    fromPlugin({ type: "file", name: "a.pdf" });
    fromPlugin({ type: "scope", id: "t2" });
    fromPlugin({ type: "details", title: "x", markdown: "m", kv: [["k", 1]] });
    fromPlugin({ type: "status", text: "偽物" }, window);
    expect(on.status).toHaveBeenCalledTimes(1);
    expect(on.status).toHaveBeenCalledWith("ページを読んでいる");
    expect(on.file).toHaveBeenCalledWith("a.pdf");
    expect(on.scope).toHaveBeenCalledWith("t2");
    expect(on.details).toHaveBeenCalledWith("x", "m", [["k", "1"]]);
  });

  it("名乗りの ui.plugin。つながらないエージェントは、前に名乗ったもの", () => {
    expect(pluginOf("research", { research: AGENT })).toBe("/agent/v1/ui/plugin.js");
    expect(pluginOf("chat", { chat: { ...AGENT, ui: {} } })).toBe("");
    localStorage.setItem("plug:old", JSON.stringify("/agent/v1/ui/plugin.js"));
    expect(pluginOf("old", { old: { ...AGENT, ok: false } })).toBe("/agent/v1/ui/plugin.js");
  });
});

describe("プラグインのページ", () => {
  it("デスクトップ版（ゲートウェイが別の住所）では、ゲートウェイが配るページを開く", async () => {
    expect(frameUrl()).toBe(`${import.meta.env.BASE_URL}plugin-frame.html`);   // ブラウザ: 画面と同じところ
    await connect("https://gw.test:8100/", "", (async () => new Response("{}", { status: 200 })) as typeof fetch);
    expect(frameUrl()).toBe("https://gw.test:8100/ui/plugin-frame.html");
  });
});
