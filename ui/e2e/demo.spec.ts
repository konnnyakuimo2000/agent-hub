// README demo video (about 25 s): the real Panels demo agent on a real hub, recorded with Playwright.
// Not part of the normal tests. Start a hub with the examples and an empty data folder, then record:
//   uv run agent-hub --examples --port 8198 --data <empty folder>
//   DEMO_HUB=http://127.0.0.1:8198/ui/ DEMO_VIDEO=<output folder> npx playwright test demo --project app
// Convert the WebM to MP4 with ffmpeg and attach it to a GitHub Release (videos are not committed).
import { copyFileSync } from "node:fs";
import { expect, test, type Locator, type Page } from "@playwright/test";

declare const process: { env: Record<string, string | undefined> };
const HUB = process.env.DEMO_HUB || "";
const OUT = process.env.DEMO_VIDEO || "";
const SIZE = { width: 1600, height: 900 };

test.use({ viewport: SIZE, locale: "en-US", video: OUT ? { mode: "on", size: SIZE } : "off" });

// Caption (bottom centre of the activity pane, away from what is clicked) and a dot where the click lands
// (the recording does not show the mouse pointer)
async function overlay(page: Page) {
  await page.evaluate(() => {
    const cap = document.createElement("div");
    cap.id = "demoCaption";
    cap.style.cssText = "position:fixed;bottom:52px;left:67.5%;transform:translateX(-50%);z-index:99999;pointer-events:none;"
      + "background:rgba(20,20,24,.86);color:#fff;font:600 22px/1.4 system-ui,sans-serif;padding:8px 18px;border-radius:10px;"
      + "transition:opacity .25s;opacity:0;white-space:nowrap";
    const dot = document.createElement("div");
    dot.id = "demoDot";
    dot.style.cssText = "position:fixed;left:-60px;top:-60px;width:28px;height:28px;margin:-14px 0 0 -14px;border-radius:50%;"
      + "z-index:99999;pointer-events:none;background:rgba(255,196,0,.45);border:2px solid rgba(255,160,0,.95);"
      + "transition:left .45s ease,top .45s ease,transform .15s";
    document.body.append(cap, dot);
  });
}

async function caption(page: Page, text: string) {
  await page.evaluate((t) => {
    const cap = document.getElementById("demoCaption")!;
    cap.textContent = t;
    cap.style.opacity = t ? "1" : "0";
  }, text);
}

async function press(page: Page, target: Locator, pause = 1800) {
  const box = await target.boundingBox();
  if (box) {
    await page.evaluate(([x, y]) => {
      const d = document.getElementById("demoDot")!;
      d.style.left = `${x}px`; d.style.top = `${y}px`;
    }, [box.x + box.width / 2, box.y + box.height / 2]);
    await page.waitForTimeout(550);
    await page.evaluate(() => { document.getElementById("demoDot")!.style.transform = "scale(.7)"; });
  }
  await target.click();
  await page.evaluate(() => { document.getElementById("demoDot")!.style.transform = ""; });
  await page.waitForTimeout(pause);
}

test("README video: from events to tables and files", async ({ page }) => {
  test.skip(!HUB || !OUT, "only with DEMO_HUB and DEMO_VIDEO");
  test.setTimeout(90_000);
  await page.goto(HUB);
  await expect(page.locator("#agentBtn")).toBeVisible();
  await overlay(page);

  // 0–4 s: pick the Panels demo and send a request
  await caption(page, "Panels demo · simulated research, no API key");
  await press(page, page.locator("#agentBtn"), 700);
  await press(page, page.locator('[data-agent="panels-demo"]'), 700);
  await page.locator("#input").pressSequentially("Compare green tea and black tea", { delay: 35 });
  await page.keyboard.press("Enter");

  // 4–9 s: the plan and the pipeline fill in as the agent sends events
  await caption(page, "Follow each step");
  const tabs = page.locator("#panelTabs button");
  await press(page, tabs.filter({ hasText: "Plan" }), 2200);
  await press(page, tabs.filter({ hasText: "Pipeline" }), 2200);
  await expect(page.locator("#chat .a .body")).not.toBeEmpty({ timeout: 20_000 });

  // 9–15 s: a row of the sources table opens its details
  await caption(page, "Inspect a source");
  await press(page, tabs.filter({ hasText: "Sources" }), 1000);
  await press(page, page.locator("#panels tr[data-pi]").first(), 2600);
  await press(page, page.locator("#dClose"), 500);

  // 15–20 s: the topic tree
  await caption(page, "Explore related topics");
  await press(page, tabs.filter({ hasText: "Topics" }), 3200);

  // 20–25 s: the CSV the agent produced
  await caption(page, "Preview the CSV output");
  await press(page, tabs.filter({ hasText: "Outputs" }), 900);
  await press(page, page.locator("#panels [data-pi]").first(), 3500);

  const video = page.video()!;
  await page.close();
  copyFileSync(await video.path(), `${OUT}/agent-hub-demo.webm`);
});
