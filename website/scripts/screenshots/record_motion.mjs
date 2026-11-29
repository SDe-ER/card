// Record a short clip of the CARD Mobile motion (Arabic) on the CI demo site and convert it to a small GIF.
//
//   SITE=http://test_site:8000 USER_NAME=... PASS=... node scripts/screenshots/record_motion.mjs
//
// Manual use only (docs-screenshots.yml, workflow_dispatch). Writes src/assets/screenshots/ar/motion.gif
// (390 px wide, 10 fps). The API answers are delayed on purpose so the loading skeleton is visible.
// Needs ffmpeg on the machine. Use a disposable demo site with fictitious data only.
import { createRequire } from "node:module";
import { execFileSync } from "node:child_process";
import { mkdirSync, mkdtempSync, readdirSync, statSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const { chromium } = createRequire(
  process.env.PLAYWRIGHT_FROM || import.meta.url,
)("playwright");
const SITE = process.env.SITE || "http://demo.localhost:8000";
const USER = process.env.USER_NAME || "Administrator";
const PASS = process.env.PASS || "admin";
const OUT = join(here, "..", "..", "src", "assets", "screenshots", "ar");
const API_DELAY_MS = 700;
const pause = (ms) => new Promise((r) => setTimeout(r, ms));

async function setArabic(request) {
  const html = await (await request.get(`${SITE}/app`)).text();
  const token = html.match(/csrf_token["'\s:=]+["']([^"']{16,})["']/)?.[1];
  if (!token) throw new Error("csrf token not found on /app");
  const r = await request.post(`${SITE}/api/method/frappe.client.set_value`, {
    data: { doctype: "User", name: USER, fieldname: "language", value: "ar" },
    headers: { "X-Frappe-CSRF-Token": token },
  });
  if (!r.ok()) throw new Error(`set language: ${r.status()}`);
}

async function press(page, selector, ms) {
  const box = await page.locator(selector).first().boundingBox();
  if (!box) throw new Error(`nothing to press: ${selector}`);
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await page.mouse.down();
  await pause(ms);
  await page.mouse.up();
}

async function tour(page) {
  await page.goto(`${SITE}/cdms`, { waitUntil: "domcontentloaded" });
  await page.locator("[data-testid='kpis']").waitFor({ timeout: 20000 });
  await pause(1800); // skeleton, staggered cards, count-up
  await press(page, "nav.bottom-nav a[href$='/cdms/daily-logs']", 350); // press feedback
  await page.waitForURL(/daily-logs/, { waitUntil: "commit" });
  await pause(1600); // page transition, skeleton, staggered rows
  await page.locator("nav.bottom-nav a[href$='/cdms/profile']").click();
  await page.waitForURL(/profile/, { waitUntil: "commit" });
  await pause(1600);
  await page.locator("nav.bottom-nav a[href$='/cdms/']").click();
  await page.locator("[data-testid='kpis']").waitFor({ timeout: 20000 });
  await pause(1800);
}

async function run() {
  const browser = await chromium.launch();
  const login = await browser.newContext();
  const ok = await login.request.post(`${SITE}/api/method/login`, {
    data: { usr: USER, pwd: PASS },
  });
  if (!ok.ok()) throw new Error(`login failed: ${ok.status()}`);
  await setArabic(login.request);
  const dir = mkdtempSync(join(tmpdir(), "card-motion-"));
  const ctx = await browser.newContext({
    viewport: { width: 390, height: 844 },
    isMobile: true,
    hasTouch: true,
    locale: "ar",
    storageState: await login.storageState(),
    recordVideo: { dir, size: { width: 390, height: 844 } },
  });
  const page = await ctx.newPage();
  await page.route(/\/api\/method\/card\./, async (route) => {
    await pause(API_DELAY_MS);
    await route.continue();
  });
  try {
    await tour(page);
  } finally {
    await ctx.close(); // flushes the video
    await login.close();
    await browser.close();
  }
  const webm = readdirSync(dir).find((f) => f.endsWith(".webm"));
  if (!webm) throw new Error("no video was recorded");
  mkdirSync(OUT, { recursive: true });
  const gif = join(OUT, "motion.gif");
  const filter =
    "fps=10,scale=390:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=64[p];[b][p]paletteuse=dither=bayer:bayer_scale=5";
  execFileSync("ffmpeg", ["-y", "-i", join(dir, webm), "-vf", filter, gif], {
    stdio: "inherit",
  });
  const kb = Math.round(statSync(gif).size / 1024);
  console.log(`motion.gif ${kb} KB`);
  if (kb > 3500) throw new Error("the GIF is larger than 3.5 MB");
}

run().catch((e) => {
  console.error(e);
  process.exit(1);
});
