// チャットの頭の行: エージェントは一覧のメニュー（足せる）、モデルは短い 1 つの表示（外部は小さな印）、
// 調査の費用は丸の印（上限に対する割合）
import { expect, test } from "@playwright/test";
import { AGENT, DONE_RUN, mockApi } from "./mock.ts";

declare const process: { env: Record<string, string | undefined> };   // Node の型（@types/node）に頼らない（CI の svelte-check）
const SHOTS = process.env.HEADER_SHOTS || "";          // 画面の写しを残す場所（確かめるときだけ）
const OTHER = { ...AGENT, id: "other", name: "Other Agent", description: "Writes a short answer from the web", default: false };
const MODEL = { id: "anthropic-claude-opus-5-6", title: "Claude Opus 5.6", capabilities: ["json_schema", "vision"], available: true,
  external: true, price: { input_per_mtok: 4, output_per_mtok: 20 } };
const RUN = { ...DONE_RUN, models: { decide: MODEL.id } };

test("エージェントはメニューから選んで足せ、モデルは短く、費用は丸の印で出る", async ({ page }) => {
  await mockApi(page, [RUN], "", [OTHER]);
  await page.route("**/api/models", (route) => route.fulfill({ contentType: "application/json",
    body: JSON.stringify({ available: true, default: MODEL.id, roles: {}, models: [MODEL] }) }));
  await page.route("**/api/runs/*/usage", (route) => route.fulfill({ contentType: "application/json",
    body: JSON.stringify({ answered: [], usd: 0.384, limit_usd: 1 }) }));
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.goto("./");
  await page.click("#themeBtn");                           // ダークでも見えるか（写しのため）

  // エージェント: 今の名前とメニュー。版の札だけの切り替えは出さない
  const btn = page.locator("#agentBtn");
  await expect(btn).toHaveText("Steps");
  await expect(page.locator(".agentswitch")).toHaveCount(0);
  await btn.click();
  const items = page.locator(".agentmenu [role=menuitemradio]");
  await expect(items.locator(".nm")).toHaveText(["Steps", "Other Agent"]);
  await expect(items.nth(1)).toContainText("Writes a short answer");
  await expect(page.locator("#agentMenuAdd")).toBeVisible();
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/1-menu.png` });
  await items.nth(1).click();
  await expect(btn).toHaveText("Other Agent");

  // モデル: 1 つの短い表示。外部に送ることは行を増やさず印で示す
  const head = page.locator("#headSummary");
  await expect(head).toContainText("Claude Opus 5.6");
  await expect(head.locator("svg.ext")).toHaveAttribute("aria-label", /外部のモデル/);
  await expect(page.locator("#headWarn")).toBeHidden();

  // 費用: 丸の印。数字は読み上げと title に
  await page.goto(`?run=${RUN.id}&speed=0`);
  const ring = page.locator("#runCost");
  await expect(ring).toHaveAttribute("data-frac", "0.384");
  await expect(ring).toHaveAttribute("aria-label", /0\.38/);
  await expect(page.locator("#runMeta")).toHaveAttribute("title", /0\.38/);
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/2-run.png` });
  await btn.click();
  await page.locator("#agentMenuAdd").click();              // 「エージェントを足す」は設定の足す欄を開く
  await expect(page.locator("#agentUrl")).toBeVisible();
});
