import { createServer } from "vite";
import { chromium } from "playwright-core";
import assert from "node:assert/strict";
const server = await createServer({ server: { port: 5194 } });
await server.listen();
const browser = await chromium.launch({
  channel: process.env.BROWSER || "msedge",
});
try {
  const p = await browser.newPage();
  p.setDefaultTimeout(5000);
  const calls = [];
  const film = { itemId: 42, title: "UI test", genres: [], releaseDate: null };
  await p.route("**/api/**", async (route) => {
    const r = route.request(),
      path = new URL(r.url()).pathname.slice(4);
    calls.push([
      r.method(),
      r.url().split("/api/")[1],
      r.headers().authorization,
      r.postDataJSON(),
    ]);
    const fixtures = {
      "/movies": { items: [film], total: 1 },
      "/auth/login": { token: "test-token" },
      "/auth/me": { username: "test" },
      "/movies/42": film,
      "/movies/42/rating": { rating: 2 },
      "/recommendations": { algo: "test", items: [] },
      "/dashboard/model-metrics": {
        metrics: [{ algo: "TEST_ONLY", precisionAt10: 0, recallAt10: 1 }],
      },
      "/dashboard/rating-distribution": { buckets: [], total: 0 },
      "/dashboard/genre-popularity": { genres: [] },
    };
    await route.fulfill({
      status: fixtures[path] ? 200 : 401,
      json: fixtures[path] || { message: "expired" },
    });
  });
  await p.goto(server.resolvedUrls.local[0] + "#login");
  await p.fill("input:first-of-type", "test");
  await p.fill("[type=password]", "test-ui");
  await p.click(".full");
  await p.waitForSelector(".row");
  await p.click('nav a[href="#movies"]');
  await p.click(".grid a");
  await p.click('[aria-label="2星"]');
  await p.getByText("评分已保存，推荐已刷新").waitFor();
  assert.deepEqual(calls.at(-2), [
    "PUT",
    "movies/42/rating",
    "Bearer test-token",
    { rating: 2 },
  ]);
  assert.deepEqual(calls.at(-1).slice(0, 3), [
    "GET",
    "recommendations?size=10",
    "Bearer test-token",
  ]);
  await p.click('nav a[href="#stats"]');
  await p.getByText("TEST_ONLY").waitFor();
  assert.deepEqual(
    await p
      .locator(".chart i")
      .evaluateAll((el) => el.map((e) => e.style.width)),
    ["0%", "100%"],
  );
  await p.click('nav a[href="#fav"]');
  await p.waitForSelector(".auth");
  assert.equal(
    await p.evaluate(() => sessionStorage.getItem("isle.token")),
    null,
  );
  console.log("API client checks passed");
} finally {
  await browser.close();
  await server.close();
}
