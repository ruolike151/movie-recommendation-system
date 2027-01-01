import { createServer } from "vite";
import { chromium } from "playwright-core";
import assert from "node:assert/strict";
import fs from "node:fs";
const server = await createServer({ mode: "demo", server: { port: 5193 } });
await server.listen();
const browser = await chromium.launch({
  channel: process.env.BROWSER || "msedge",
});
try {
  const p = await browser.newPage({ viewport: { width: 1360, height: 760 } });
  p.setDefaultTimeout(4000);
  p.on("pageerror", console.error);
  const click = (s) => p.locator(s).first().click();
  const nav = (id) => click('nav a[href="#' + id + '"]');
  const wait = (s) => p.waitForSelector(s);
  let frame = 0;
  let sub = 0;
  if (process.env.RECORD) {
    const client = await p.context().newCDPSession(p);
    fs.mkdirSync("../../frames/live", { recursive: true });
    client.on("Page.screencastFrame", ({ sessionId, data }) => {
      client.send("Page.screencastFrameAck", { sessionId }).catch(() => {});
      fs.writeFileSync(
        "../../frames/live/" + (frame + 1) + "_" + ++sub + ".jpg",
        Buffer.from(data, "base64"),
      );
    });
    await client.send("Page.startScreencast", { format: "jpeg", quality: 92 });
  }
  async function shot(s) {
    await wait(s);
    if (process.env.RECORD) {
      await p.waitForTimeout(350);
      await p.screenshot({ path: "../../frames/" + ++frame + ".png" });
    }
  }
  const film = ".grid a",
    rec = ".recs a",
    auth = ".auth .full";
  await p.goto(server.resolvedUrls.local[0]);
  await shot(film);
  await nav("movies");
  await shot(".filters");
  await click("header .btn");
  await shot(auth);
  await click(".auth a");
  await wait("button[type=button]");
  async function fill() {
    await p.locator(".auth input").first().fill("islander");
    await p.locator("[type=password]").fill("cinema-demo");
  }
  await fill();
  await p.getByText("Sci-Fi", { exact: true }).click();
  await shot(auth);
  await click(auth);
  await shot(rec);
  assert.equal(await p.locator(rec).count(), 10);
  await click("header button");
  await nav("rec");
  await wait(auth);
  await fill();
  await shot(auth);
  await click(auth);
  await shot(rec);
  await nav("movies");
  await wait(".filters");
  await p.selectOption("select", "Sci-Fi");
  await shot(film);
  await p.fill(".filters input", "contact");
  await click(".filters button");
  await shot(film);
  assert.equal(await p.locator(film).count(), 1);
  await click(film);
  await shot(".detail");
  await click(".detail button:not([aria-label])");
  await shot(".detail");
  await nav("fav");
  await shot(film);
  await click(film);
  await click('[aria-label="5星"]');
  await shot(".lit");
  await p.reload();
  await shot(".lit");
  assert.equal(await p.locator(".lit").count(), 5);
  await click(".detail a.btn");
  await shot(rec);
  assert(
    !(await p
      .locator(rec + " strong")
      .allTextContents()
      .then((x) => x.includes("Contact"))),
  );
  await click(rec);
  await shot(".detail");
  await click('[aria-label="4星"]');
  await shot(".lit");
  await click('[aria-label="3星"]');
  await shot(".lit");
  await nav("rec");
  await shot(rec);
  await click(".row button");
  await shot(rec);
  await nav("stats");
  await shot(".chart");
  await shot("article");
  await shot("article");
  await shot("article");
  await shot("article");
  await shot("article");
  await nav("fav");
  await shot(film);
  await click(film);
  await click(".detail button:not([aria-label])");
  await nav("fav");
  await wait("main p");
  assert.match(await p.innerText("main"), /还没有收藏/);
  await shot("main p");
  await nav("movies");
  await p.selectOption("select", "");
  await p.fill(".filters input", "");
  await click(".filters button");
  await click(".pager button:last-child");
  await shot(film);
  await nav("home");
  await shot(".hero");
  await p.setViewportSize({ width: 375, height: 812 });
  for (const r of ["home", "movies", "stats", "rec", "fav"]) {
    await nav(r);
    await wait("main h2");
    assert(await p.evaluate(() => document.body.scrollWidth <= innerWidth), r);
  }
  console.log("UI checks passed", frame);
} finally {
  await browser.close();
  await server.close();
}
