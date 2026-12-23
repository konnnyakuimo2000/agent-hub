// ?key= で開いたら、覚えてからアドレス欄の鍵を消す（履歴・画面の写しに残さない）
import { expect, it } from "vitest";

it("?key= はアドレス欄から消え、ほかの問い合わせは残る", async () => {
  history.replaceState(null, "", "/ui/?run=r1&key=secret-1");
  await import("./api.ts");
  expect(location.search).toBe("?run=r1");
  expect(localStorage.getItem("agentKey")).toBe("secret-1");
});
