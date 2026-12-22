// 画面の印（HUB_LOGO）の SVG から、動くもの・外へ読みに行くものを取り除く
import { describe, expect, it } from "vitest";
import { cleanSvg } from "./logo.ts";

describe("cleanSvg", () => {
  it("形は残し、スクリプト・イベント・外への読み込みを取り除く", () => {
    const svg = cleanSvg(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32" onload="alert(1)">
      <script>alert(2)</script><style>circle{fill:url(https://x.test/a)}</style>
      <circle cx="12" cy="12" r="7" class="dot" style="fill:url(https://x.test/b)"/>
      <a href="javascript:alert(3)"><path d="M0 0"/></a><image href="https://x.test/c.png"/>
      <use href="#c"/><path d="M18 18l4 4" onclick="alert(4)"/></svg>`)!;
    expect(svg).not.toBeNull();
    const html = svg.outerHTML;
    for (const bad of ["script", "onload", "onclick", "url(", "javascript", "<a", "<image", "<use", "<style"]) expect(html).not.toContain(bad);
    expect(svg.querySelectorAll("circle.dot, path").length).toBe(2);
    expect(svg.getAttribute("viewBox")).toBe("0 0 32 32");
  });
  it("SVG でなければ使わない", () => {
    expect(cleanSvg("<html><body>x</body></html>")).toBeNull();
    expect(cleanSvg("not xml")).toBeNull();
  });
});
