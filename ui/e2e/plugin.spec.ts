// コードのプラグイン（docs/plugins.md）: 例のプラグイン（examples/plugin_agent/plugin.js。ビルドなしの素の JS）が
// sandbox の iframe で図を描き、名乗った図のボタン・出典番号・詳細の欄が画面とつながる
import { expect, test } from "@playwright/test";
import { PLUGIN_AGENT, PLUGIN_RUN, mockApi, stage } from "./mock.ts";

test("プラグインの図: iframe の中で描き、図のボタンと出典番号が使える", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await mockApi(page, [PLUGIN_RUN], "", [PLUGIN_AGENT]);
  await page.goto(`?run=${PLUGIN_RUN.id}&speed=0`);
  await expect(page.locator("#chat .a .body")).toContainText("Counted to three");
  const frame = page.locator("iframe.plugin:visible");
  await expect(frame).toHaveAttribute("sandbox", "allow-scripts allow-popups allow-popups-to-escape-sandbox");
  await expect(stage(page).locator(".tick")).toHaveText(["1", "2", "3"]);
  await expect(page.locator("#pluginViews button")).toHaveText(["Count", "Total"]);
  await expect(page.locator('[data-view="flow"]')).toBeHidden();                 // 共通の図のボタンは出さない
  await page.locator("#chat .cite").first().click();                             // [1] → プラグインが示し、画面の詳細の欄に出す
  await expect(stage(page).locator(".tick.cited")).toHaveText("1");
  await expect(page.locator("#drawer")).toHaveClass(/open/);
  await expect(page.locator("#dBody")).toContainText("Ticks so far");
  await page.locator("#pluginViews button", { hasText: "Total" }).click();
  await expect(stage(page).locator(".list")).toHaveText("3 ticks in this run");
  expect(errors).toEqual([]);
});

test("ログインのある入口（Codespaces）: 枠からの読み込みが断られても、プラグインと画像は画面が取って渡す", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await mockApi(page, [PLUGIN_RUN], "", [PLUGIN_AGENT]);
  // 枠（出どころがない）からの読み込みは、ログインの cookie が付かずに断られる、という入口をまねる
  const PNG = (globalThis as any).Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==", "base64");
  const fromFrame = (r: import("@playwright/test").Request) => r.frame() !== page.mainFrame();
  await page.route("**/plugins/*/plugin.js", (route) => fromFrame(route.request())
    ? route.fulfill({ status: 302, headers: { location: "https://github.com/login" } })
    : route.fulfill({ status: 200, contentType: "text/javascript", path: "../examples/plugin_agent/plugin.js" }));
  await page.route("**/api/image?**", (route) => fromFrame(route.request())
    ? route.fulfill({ status: 302, headers: { location: "https://github.com/login" } })
    : route.fulfill({ status: 200, contentType: "image/png", body: PNG }));
  await page.goto(`?run=${PLUGIN_RUN.id}&speed=0`);
  await expect(stage(page).locator(".tick")).toHaveText(["1", "2", "3"]);         // プラグインが動いた
  // 枠の中に、ハブの画像を出す（プラグインが図に画像を入れるのと同じ）
  const plugin = page.frames().find((f) => f.url().includes("plugin-frame.html"))!;
  await plugin.evaluate(() => {
    const box = document.createElement("div");
    box.innerHTML = `<img id="hubimg" src="/api/image?run=r&src=a" alt="" data-drop>`;
    document.body.appendChild(box);
  });
  const img = stage(page).locator("#hubimg");
  await expect(img).toHaveAttribute("src", /^blob:/);
  await expect.poll(() => img.evaluate((el: HTMLImageElement) => el.naturalWidth)).toBe(1);   // 読めた（外されていない）
  expect(errors).toEqual([]);
});
