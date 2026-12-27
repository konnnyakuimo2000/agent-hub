// 設定のパネル: 左に項目（一般・モデル・エージェント・使用量と接続）、右に 1 行ずつ。モデルは一覧から押して選び、その場で保存
import { expect, test } from "@playwright/test";
import { mockApi } from "./mock.ts";

declare const process: { env: Record<string, string | undefined> };   // Node の型（@types/node）に頼らない（CI の svelte-check）
const SHOTS = process.env.SETTINGS_SHOTS || "";        // 画面の写しを残す場所（確かめるときだけ）
const MODELS = [
  { id: "anthropic-claude-opus-5-6", title: "Claude Opus 5.6", provider: "anthropic", capabilities: ["json_schema", "vision"], available: true,
    external: true, price: { input_per_mtok: 4, output_per_mtok: 20 } },
  { id: "anthropic-claude-sonnet-5-6", title: "Claude Sonnet 5.6", provider: "anthropic", capabilities: ["json_schema", "vision"], available: true,
    external: true, price: { input_per_mtok: 2, output_per_mtok: 10 } },
  { id: "local-qwen", title: "Qwen (local)", provider: "openai", capabilities: ["json_schema"], available: true, external: false, price: {} },
];

test("設定は左の項目から開き、モデルは一覧を押すだけで選べて、その場で保存される", async ({ page }) => {
  await mockApi(page, []);
  await page.route("**/api/models", (route) => route.fulfill({ contentType: "application/json",
    body: JSON.stringify({ available: true, default: MODELS[0].id, roles: {}, models: MODELS }) }));
  await page.route("**/api/models/keys", (route) => route.fulfill({ contentType: "application/json",
    body: JSON.stringify({ keys: [{ id: "k1", provider_title: "Anthropic（Claude）", key: "…1234", models: MODELS.slice(0, 2) }] }) }));
  await page.route("**/api/models/status", (route) => route.fulfill({ contentType: "application/json",
    body: JSON.stringify({ available: true, models: {}, spend: { today_usd: 0.42, limits: { daily_usd: 5, run_usd: 1 } } }) }));
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.goto("./");

  await page.locator("#settingsBtn").click();
  const panel = page.locator("#setPanel");
  await expect(panel.locator(".setmain h3")).toHaveText("一般");
  await expect(panel.locator("#setTabs [role=tab]")).toHaveText(["一般", "モデル", "エージェント", "使用量と接続"]);
  await expect(page.locator("#applyOnce")).toHaveCount(0);                       // 適用・保存のボタンはない
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/1-general.png` });

  await panel.locator('[data-tab="models"]').click();
  const rows = panel.locator(".mlist .opt");
  await expect(rows).toHaveCount(4);                                              // 既定 + 3 つ
  await expect(rows.nth(1)).toContainText("Anthropic · 入力 $4・出力 $20");
  await expect(rows.nth(3)).toContainText("ローカル");
  await rows.nth(2).click();                                                      // 押せば決まる
  await expect(rows.nth(2)).toHaveAttribute("aria-checked", "true");
  await expect(page.locator("#headSummary")).toContainText("Claude Sonnet 5.6");   // チャットの上にもすぐ映る
  expect(await page.evaluate(() => JSON.parse(localStorage.getItem("models:steps") || "{}").all)).toBe("anthropic-claude-sonnet-5-6");
  await expect(panel.locator(".sources")).toContainText("Anthropic（Claude）");
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/2-models.png` });

  await panel.locator('[data-tab="agent"]').click();
  await panel.getByRole("button", { name: "すばやく" }).click();
  await expect(page.locator("#headSummary")).toContainText("すばやく");
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/3-agent.png` });

  await panel.locator('[data-tab="usage"]').click();
  await expect(panel.locator("#usageToday")).toContainText("$0.42");
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/4-usage.png` });

  await page.keyboard.press("Escape");
  await expect(panel).toHaveCount(0);
  await page.locator("#headSummary").click();                                     // モデルの表示を押すと「モデル」が開く
  await expect(page.locator("#setPanel .setmain h3")).toHaveText("モデル");
  if (SHOTS) {
    await page.setViewportSize({ width: 390, height: 780 });
    await page.screenshot({ path: `${SHOTS}/5-narrow.png` });
  }
});
