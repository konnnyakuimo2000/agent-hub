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
