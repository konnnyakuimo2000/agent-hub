// つなぐ先（デスクトップアプリ）: 住所の形・確かめ方・だめなときの理由。ゲートウェイの住所を前に付けて呼ぶこと
import { describe, expect, it, vi } from "vitest";
import { apiUrl, connect, gatewayBase, initSession, isLoopback, normalizeGateway, withKey } from "./api.ts";

const reply = (status: number) => vi.fn(async () => ({ status, ok: status < 400 }) as Response);

describe("つなぐ先", () => {
  it("住所の形をそろえる", () => {
    expect(normalizeGateway(" http://localhost:8100/ ")).toBe("http://localhost:8100");
    expect(normalizeGateway("https://192.0.2.10/ui/")).toBe("https://192.0.2.10");
    expect(normalizeGateway("localhost:8100")).toBe("http://localhost:8100");
    expect(normalizeGateway("127.0.0.1:8100")).toBe("http://127.0.0.1:8100");
    expect(normalizeGateway("192.0.2.10")).toBe("https://192.0.2.10");             // 別の PC は https://
    expect(normalizeGateway("hub.example.org/ui")).toBe("https://hub.example.org");
    expect(normalizeGateway("")).toBe("");
  });

  it("確かめてから覚え、以後はその住所の /api を鍵付きで呼ぶ", async () => {
    const f = reply(200);
    expect(await connect("https://192.0.2.10/", "k1", f)).toBe("https://192.0.2.10");
    expect(f).toHaveBeenCalledWith("https://192.0.2.10/api/agents", { headers: { Authorization: "Bearer k1" }, redirect: "error" });
    expect(gatewayBase()).toBe("https://192.0.2.10");
    expect(localStorage.getItem("gatewayUrl")).toBe("https://192.0.2.10");
    expect(apiUrl("/api/runs")).toBe("https://192.0.2.10/api/runs");
    expect(withKey("/api/runs/r1/events")).toBe("https://192.0.2.10/api/runs/r1/events?key=k1");
  });

  it("だめなときは理由を返し、覚えない", async () => {
    const before = gatewayBase();
    await expect(connect("https://x", "bad", reply(401))).rejects.toThrow("鍵が違います");
    await expect(connect("https://x", "", reply(403))).rejects.toThrow("AGENT_API_KEY");
    await expect(connect("https://x", "", vi.fn(async () => { throw new TypeError("fetch failed"); }))).rejects.toThrow("つながりません");
    await expect(connect("  ", "", reply(200))).rejects.toThrow("住所を入れてください");
    expect(gatewayBase()).toBe(before);
  });
});

describe("別の PC には HTTPS だけでつなぐ", () => {
  it("この PC の中の住所だけ http:// を許す", () => {
    for (const u of ["http://localhost:8100", "http://127.0.0.1", "http://[::1]:8100", "http://app.localhost"]) expect(isLoopback(u)).toBe(true);
    for (const u of ["http://192.0.2.10", "http://localhost.example.com", "http://128.0.0.1", "not a url"]) expect(isLoopback(u)).toBe(false);
  });

  it("別の PC の http:// は、鍵を送る前に断り、覚えない", async () => {
    const before = gatewayBase(), f = reply(200);
    await expect(connect("http://192.0.2.10:8100", "secret", f)).rejects.toThrow("https://");
    expect(f).not.toHaveBeenCalled();
    expect(gatewayBase()).toBe(before);
    expect(await connect("http://localhost:8100", "", reply(200))).toBe("http://localhost:8100");
  });
});

describe("鍵を URL に載せない（ブラウザ）", () => {
  it("cookie を置いてもらえたら、イベントの流れ・画像の URL に鍵を付けない。置けなければ前と同じく付ける", async () => {
    await connect("https://192.0.2.10", "k2", reply(200));
    const ok = vi.fn(async () => ({ ok: true, json: async () => ({ ok: true, cookie: true }) }) as Response);
    expect(await initSession(ok)).toBe(true);
    expect(ok).toHaveBeenCalledWith("https://192.0.2.10/api/session", { method: "POST", credentials: "same-origin", headers: { Authorization: "Bearer k2" } });
    expect(withKey("/api/runs/r1/events")).toBe("https://192.0.2.10/api/runs/r1/events");
    expect(await initSession(vi.fn(async () => ({ ok: false, status: 404 }) as Response))).toBe(false);   // 古いゲートウェイ
    expect(withKey("/api/runs/r1/events")).toBe("https://192.0.2.10/api/runs/r1/events?key=k2");
  });
});
