// デスクトップアプリ: 覚えたつなぐ先も、つなぐときと同じく HTTPS（この PC の中は HTTP も可）だけを使う（再レビュー P2-6）。
// 前の版で覚えた別の PC の http:// の住所なら、鍵を読まずにつなぐ先の欄に戻す
import { beforeEach, describe, expect, it, vi } from "vitest";
import { get } from "svelte/store";

const invoke = vi.fn(async (cmd: string, _args?: unknown) => (cmd === "get_key" ? "secret" : null));
vi.mock("./desktop.ts", () => ({ DESKTOP: true, invoke: (cmd: string, args?: unknown) => invoke(cmd, args) }));

async function start(saved: string | null) {
  vi.resetModules();
  invoke.mockClear();
  if (saved === null) localStorage.removeItem("gatewayUrl"); else localStorage.setItem("gatewayUrl", saved);
  const api = await import("./api.ts");
  await api.initApi();
  return api;
}

describe("覚えたつなぐ先を確かめてから鍵を読む", () => {
  beforeEach(() => localStorage.clear());

  it.each(["http://192.0.2.10:8100", "http://hub.example"])("別の PC の http:// (%s) は使わない", async (saved) => {
    const api = await start(saved);
    expect(invoke).not.toHaveBeenCalled();                    // 鍵を読まない
    expect(api.gatewayBase()).toBe("");
    expect(get(api.needConnect)).toBe(true);                  // つなぐ先の欄に戻す
  });

  it.each([["https://hub.example/", "https://hub.example"], ["http://localhost:8100", "http://localhost:8100"],
    ["http://127.0.0.1:8100", "http://127.0.0.1:8100"]])("%s はそのまま使う", async (saved, base) => {
    const api = await start(saved);
    expect(invoke).toHaveBeenCalledWith("get_key", { gateway: base });
    expect(api.gatewayBase()).toBe(base);
    expect(get(api.needConnect)).toBe(false);
  });

  it("覚えたつなぐ先がなければ欄を出す", async () => {
    const api = await start(null);
    expect(invoke).not.toHaveBeenCalled();
    expect(get(api.needConnect)).toBe(true);
  });
});
