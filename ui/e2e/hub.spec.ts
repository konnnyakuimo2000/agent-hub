// Hub（README.md）: 設定の「エージェント」で、URL を入れてエージェントを足し、外せる
import { expect, test } from "@playwright/test";
import { AGENT, CHAT, mockApi } from "./mock.ts";

const ECHO = { ...AGENT, id: "echo", name: "Echo", default: false, extensions: [], graph: null, url: "http://localhost:8111", removable: true, ui: {},
  settings_schema: { type: "object", properties: {} }, presets: {} };

test("URL でエージェントを足すと一覧と選択肢に出て、外すと消える", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await mockApi(page);
  const added: unknown[] = [], calls: string[] = [];
  await page.route("**/api/agents**", async (route) => {
    const req = route.request(), path = new URL(req.url()).pathname;
    const body = (data: unknown, status = 200) => route.fulfill({ status, contentType: "application/json", body: JSON.stringify(data) });
    if (req.method() === "POST") {
      const { url } = req.postDataJSON(); calls.push(`add ${url}`);
      if (!url.includes("8111")) return body({ detail: "Could not read the manifest" }, 502);
      added.push(ECHO); return body(ECHO);
    }
    if (req.method() === "DELETE") { calls.push(`remove ${path.split("/").pop()}`); added.length = 0; return body({}); }
    return body({ agents: [AGENT, CHAT, ...added], default: "steps" });
  });
  await page.goto("?panel=agent");
  const list = page.locator("#agentList .srow");
  await expect(list).toHaveCount(1);
  await page.click("#agentAddOpen");
  await page.fill("#agentUrl", "http://localhost:9999");
  await page.click("#agentAdd");
  await expect(page.locator("[role=alert]")).toContainText("manifest");
  await page.fill("#agentUrl", "http://localhost:8111");
  await page.click("#agentAdd");
  await expect(list).toHaveCount(2);
  await expect(list.last()).toContainText("http://localhost:8111");
  page.once("dialog", (d) => d.accept());
  await page.locator("[data-remove-agent=echo]").click();
  await expect(list).toHaveCount(1);
  expect(calls).toEqual(["add http://localhost:9999", "add http://localhost:8111", "remove echo"]);
  expect(errors).toEqual([]);
});

test("ハブが名前（HUB_TITLE）を返すと、左上とタブの名前になり、次に開いたときもすぐ出る", async ({ page }) => {
  await mockApi(page);
  await page.goto("");
  await expect(page.locator(".brand")).toHaveAttribute("aria-label", "Agent Hub");   // 名前を決めていないハブ
  await page.route("**/api/agents", (route) => route.fulfill({ status: 200, contentType: "application/json",
    body: JSON.stringify({ agents: [], default: "", title: "Research-Agent" }) }));
  await page.reload();
  await expect(page.locator(".brand .word")).toHaveText("Research-Agent");
  await expect(page.locator(".brand .dash")).toHaveText("-");
  await expect(page).toHaveTitle("Research-Agent");
  await page.unroute("**/api/agents");
  await page.route("**/api/agents", (route) => route.abort());                    // つながらなくても、覚えた名前
  await page.reload();
  await expect(page.locator(".brand .word")).toHaveText("Research-Agent");
});

test("ハブが印（HUB_LOGO）を返すと、左上の印とタブのアイコンが替わり、次に開いたときも出る", async ({ page }) => {
  const LENS = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><circle id="lens" cx="12.5" cy="12.5" r="7.5"/><script>window.bad = 1</script></svg>';
  await mockApi(page);
  await page.route("**/api/agents", (route) => route.fulfill({ status: 200, contentType: "application/json",
    body: JSON.stringify({ agents: [], default: "", title: "Research-Agent", logo: "/brand/logo.svg" }) }));
  await page.route("**/brand/logo.svg", (route) => route.fulfill({ status: 200, contentType: "image/svg+xml", body: LENS }));
  await page.goto("");
  await expect(page.locator(".brand svg.mark #lens")).toHaveCount(1);
  await expect(page.locator(".brand svg.mark script")).toHaveCount(0);
  await expect(page.locator('link[rel="icon"]')).toHaveAttribute("href", "/brand/logo.svg");
  expect(await page.evaluate(() => (window as unknown as { bad?: number }).bad)).toBeUndefined();
  await page.unroute("**/api/agents");
  await page.route("**/api/agents", (route) => route.abort());                    // つながらなくても、覚えた印
  await page.reload();
  await expect(page.locator(".brand svg.mark #lens")).toHaveCount(1);
});

test("左下のボタンでライトとダークを入れ替え、次に開いたときも同じ色で出る", async ({ page }) => {
  await page.emulateMedia({ colorScheme: "light" });
  await mockApi(page);
  await page.goto("./");
  const bg = () => page.evaluate(() => getComputedStyle(document.body).backgroundColor);
  const light = await bg();
  await page.click("#themeBtn");
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  expect(await bg()).not.toBe(light);
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await page.click("#themeBtn");
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  expect(await bg()).toBe(light);
});
