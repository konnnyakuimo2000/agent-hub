// チャットの頭の行の、次の依頼のエージェントのメニューと、履歴のメニューの「〇〇で調べ直す」
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { flushSync, mount, unmount } from "svelte";
import AgentSwitch from "./AgentSwitch.svelte";
import RunMenu from "../history/RunMenu.svelte";
import { agents, live, nextAgent, runMenu } from "../../stores/state.ts";
import { initSettings, rerunSettings, switchAgent, versionTag } from "../../panels/settings.ts";
import { store } from "../../core/api.ts";
import type { AgentInfo, RunSummary } from "../../types/api.ts";

const base: AgentInfo = {
  id: "research", name: "My Agent V1.0", version: "1.5.0", description: "", levels: [0, 1], extensions: ["research/v1"], capabilities: [],
  graph: null, model_roles: [], presets: {}, ok: true, error: null, default: true,
  settings_schema: { type: "object", properties: { max_pages: { type: "integer", title: "読むページの数", default: 12 }, images: { type: "boolean", title: "画像", default: true } } },
};
const V1 = base;
const V2: AgentInfo = { ...base, id: "research-v2", name: "My Agent V2.0", version: "2.0.0", default: false,
  settings_schema: { type: "object", properties: { max_pages: { type: "integer", title: "読むページの数", default: 12 } } } };
const CHAT: AgentInfo = { ...base, id: "chat", name: "チャット", levels: [0], default: false, background: true };
const RUN = { id: "20261207-120000-aaaa", agent: "research", request: "東京タワーの高さ", status: "done", settings: { max_pages: 6, images: false } } as unknown as RunSummary;

let app: ReturnType<typeof mount> | null = null;
const root = () => document.getElementById("root")!;
const openMenu = () => { root().querySelector<HTMLButtonElement>("#agentBtn")!.click(); flushSync(); };
const buttons = () => [...root().querySelectorAll<HTMLButtonElement>(".agentmenu [role=menuitemradio]")];
const names = () => buttons().map((b) => b.querySelector(".nm")!.textContent!.trim());
let current = "";
nextAgent.subscribe((a) => { current = a; });

beforeEach(() => {
  document.body.innerHTML = `<textarea id="input"></textarea><div id="root"></div>`;
  localStorage.clear();
  live.set({ state: "", waitingRun: null });
  agents.set({ research: V1, "research-v2": V2, chat: CHAT });
  initSettings("research");
});
afterEach(() => { if (app) unmount(app); app = null; runMenu.set(null); flushSync(); vi.unstubAllGlobals(); });

describe("エージェントのメニュー", () => {
  it("今のエージェントの名前を出し、開くと作業記録のあるエージェントを名前で並べる（裏処理のチャットは出さない）。押すと替わり覚える", () => {
    app = mount(AgentSwitch, { target: root() }); flushSync();
    expect(root().querySelector("#agentBtn")!.textContent!.trim()).toBe("My Agent V1.0");
    expect(buttons()).toHaveLength(0);                                    // 閉じている
    openMenu();
    expect(names()).toEqual(["My Agent V1.0", "My Agent V2.0"]);
    expect(buttons()[0].getAttribute("aria-checked")).toBe("true");
    buttons()[1].click(); flushSync();
    expect(current).toBe("research-v2");
    expect(store.get("agent", "")).toBe("research-v2");                  // 設定のパネルと同じ値に保存する
    expect(buttons()).toHaveLength(0);                                    // 選ぶと閉じる
    expect(root().querySelector("#agentBtn")!.textContent!.trim()).toBe("My Agent V2.0");
    openMenu();
    expect(buttons()[1].getAttribute("aria-checked")).toBe("true");
  });

  it("末尾の「エージェントを足す」で設定のエージェントの欄を開く。Esc で閉じる", () => {
    app = mount(AgentSwitch, { target: root() }); flushSync();
    openMenu();
    expect(root().querySelector("#agentMenuAdd")!.textContent).toContain("エージェントを足す");
    window.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" })); flushSync();
    expect(buttons()).toHaveLength(0);
  });

  it("調査が動いている・答えを待っている間は、ほかのエージェントに替えられない", () => {
    app = mount(AgentSwitch, { target: root() }); flushSync(); openMenu();
    live.set({ state: "running", waitingRun: null }); flushSync();
    expect(buttons()[1].disabled).toBe(true);
    live.set({ state: "", waitingRun: "r1" }); flushSync();
    expect(buttons()[1].disabled).toBe(true);
    live.set({ state: "", waitingRun: null }); flushSync();
    expect(buttons()[1].disabled).toBe(false);
  });

  it("つながらないエージェントは押せず、1 つだけでもメニューを出す（エージェントを足せるように）", () => {
    agents.set({ research: V1, "research-v2": { ...V2, ok: false }, chat: CHAT });
    app = mount(AgentSwitch, { target: root() }); flushSync(); openMenu();
    expect(buttons()[1].disabled).toBe(true);
    expect(buttons()[1].textContent).toContain("つながらない");
    unmount(app);
    agents.set({ research: V1, chat: CHAT });
    app = mount(AgentSwitch, { target: root() }); flushSync(); openMenu();
    expect(names()).toEqual(["My Agent V1.0"]);
    expect(root().querySelector("#agentMenuAdd")).not.toBeNull();
  });

  it("名前の末尾の版を札にする・調べ直す設定は相手の名乗りにある項目だけ", () => {
    expect([versionTag("My Agent V2.0"), versionTag("チャット"), versionTag("X V10")]).toEqual(["V2.0", "", "V10"]);
    expect(rerunSettings(RUN, "research-v2")).toEqual({ max_pages: 6 });     // images は V2.0 の名乗りにない
    switchAgent("research-v2");
    expect(current).toBe("research-v2");
  });
});

describe("履歴のメニュー", () => {
  it("調査の依頼には「もう一方で調べ直す」を出し、押すとそのエージェントで呼ぶ", () => {
    const onRerun = vi.fn();
    app = mount(RunMenu, { target: root(), props: { onDetail: vi.fn(), onDelete: vi.fn(), onRerun } }); flushSync();
    const anchor = document.createElement("button"); document.body.appendChild(anchor);
    runMenu.set({ run: RUN, anchor }); flushSync();
    const rerun = [...document.querySelectorAll<HTMLButtonElement>('[data-act="rerun"]')];
    expect(rerun.map((b) => b.textContent)).toEqual(["My Agent V2.0 で調べ直す"]);
    rerun[0].click(); flushSync();
    expect(onRerun).toHaveBeenCalledWith(RUN, "research-v2");
  });

  it("チャットの依頼には出さない", () => {
    app = mount(RunMenu, { target: root(), props: { onDetail: vi.fn(), onDelete: vi.fn(), onRerun: vi.fn() } }); flushSync();
    runMenu.set({ run: { ...RUN, agent: "chat" } as RunSummary, anchor: document.createElement("button") }); flushSync();
    expect(document.querySelectorAll('[data-act="rerun"]')).toHaveLength(0);
  });
});
