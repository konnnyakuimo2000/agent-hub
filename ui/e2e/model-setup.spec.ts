// 「モデルを設定する」: 使えるモデルがないとき、チャットの上のボタンから広い窓を開き、API キーを貼ってモデルを選ぶだけで使える
import { expect, test } from "@playwright/test";
import { AGENT, CHAT } from "./mock.ts";

const KEY = "sk-ant-api03-TESTKEY-anthropic-1234";
declare const process: { env: Record<string, string | undefined> };   // Node の型（@types/node）に頼らない（CI の svelte-check）
const SHOTS = process.env.SETUP_SHOTS || "";           // 画面の写しを残す場所（確かめるときだけ）
const CHECKED = { provider: "anthropic", provider_title: "Anthropic（Claude）", models: [
  { model: "claude-opus-5-6", title: "Claude Opus 5.6", capabilities: ["json_schema", "vision"], price: { input_per_mtok: 4, output_per_mtok: 20 }, price_source: "public", recommended: true },
  { model: "claude-sonnet-5-6", title: "Claude Sonnet 5.6", capabilities: ["json_schema", "vision"], price: { input_per_mtok: 2, output_per_mtok: 10 }, price_source: "public", recommended: true },
  { model: "claude-haiku-5-5", title: "Claude Haiku 5.5", capabilities: ["json_schema", "vision"], price: { input_per_mtok: 0.1, output_per_mtok: 0.5 }, price_source: "known", recommended: true },
  { model: "claude-sonnet-5-5", title: "Claude Sonnet 5.5", capabilities: ["json_schema", "vision"], price: { input_per_mtok: 2, output_per_mtok: 10 }, price_source: "known" },
  { model: "claude-experimental", title: "Claude Experimental", capabilities: ["json_schema", "vision"], price: null },
] };
const ADDED = { id: "anthropic-claude-sonnet-5-6", title: "Claude Sonnet 5.6", capabilities: ["json_schema", "vision"], available: true,
  external: true, price: { input_per_mtok: 2, output_per_mtok: 10 } };

test("モデルがないときは「モデルを設定する」から、鍵を貼って選ぶだけで使える", async ({ page }) => {
  let models: unknown[] = [];
  const added: any[] = [];
  await page.route("**/api/**", async (route) => {
    const req = route.request(), path = new URL(req.url()).pathname;
    const json = (v: unknown, status = 200) => route.fulfill({ status, contentType: "application/json", body: JSON.stringify(v) });
    if (path === "/api/agents") return json({ agents: [AGENT, CHAT], default: "steps" });
    if (path === "/api/models") return json({ available: true, default: models.length ? ADDED.id : "", roles: {}, models });
    if (path === "/api/models/status") return json({ available: false });
    if (path === "/api/models/keys/check") return json(CHECKED);
    if (path === "/api/models/keys" && req.method() === "POST") {
      added.push(req.postDataJSON()); models = [ADDED];
      return json({ id: "anthropic-1", added: [ADDED.id], default: ADDED.id, models: [] });
    }
    if (path === "/api/models/keys") return json({ keys: [] });
    if (path === "/api/plugins/asset-key") return json({ key: "" });
    if (path === "/api/status") return json({ agent: "steps", ok: true, checks: {} });
    if (path === "/api/runs") return json({ runs: [] });
    return json({ detail: path }, 404);
  });
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.goto("./");
  const open = page.locator("#setupBtn");
  await expect(open).toBeVisible();
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/1-nomodel.png` });
  await open.click();
  const win = page.locator("#modelSetup");
  await expect(win).toBeVisible();
  const box = (await win.boundingBox())!;
  expect(box.width).toBeGreaterThan(800);                 // 広い窓（前は設定のパネルの中の狭い欄）
  await page.locator("#setupKey").fill(KEY);               // 貼ると自動で確かめる
  await expect(page.locator("#setupRecommended")).toContainText("Claude Sonnet 5.6");
  await expect(page.locator("#setupList")).toContainText("値段が分かりません");
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/2-choose.png` });
  await page.locator('#setupRecommended [data-use="claude-sonnet-5-6"]').click();
  await expect(win).toContainText("これからは Claude Sonnet 5.6 を使います");
  expect(added[0]).toMatchObject({ key: KEY, default: true, models: [{ model: "claude-sonnet-5-6", price: { input_per_mtok: 2, output_per_mtok: 10 } }] });
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/3-done.png` });
  await page.locator("#setupStart").click();
  await expect(win).toBeHidden();
  await expect(page.locator("#setupBtn")).toHaveCount(0);  // 使えるモデルができたので、知らせは消える
  await expect(page.locator("#headSummary")).toContainText("Claude Sonnet 5.6");
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/4-ready.png` });
});
