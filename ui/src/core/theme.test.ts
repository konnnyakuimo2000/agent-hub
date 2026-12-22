import { describe, expect, it, vi } from "vitest";

describe("色（ライト・ダーク）", () => {
  it("入れ替えは、OS に合わせていたときは今の色の反対にし、プラグインに送る色も変わる", async () => {
    vi.stubGlobal("matchMedia", (q: string) => ({ matches: q.includes("dark"), media: q, addEventListener() {} }));
    const { effectiveTheme, setTheme, shownTheme, toggleTheme } = await import("./theme.ts");
    const seen: string[] = []; shownTheme.subscribe((v) => seen.push(v));
    setTheme("system");
    expect(effectiveTheme()).toBe("dark");          // OS がダーク
    toggleTheme();
    expect(document.documentElement.dataset.theme).toBe("light");
    toggleTheme();
    expect(document.documentElement.dataset.theme).toBe("dark");
    expect(seen.slice(-2)).toEqual(["light", "dark"]);
    vi.unstubAllGlobals();
  });
});
