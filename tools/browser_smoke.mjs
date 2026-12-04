// Drive the real browser page with a fake microphone and record what happened.
//
//   PLAYWRIGHT_CORE=/path/to/node_modules/playwright-core CHROMIUM_PATH=/path/to/chrome-headless-shell \
//   node tools/browser_smoke.mjs http://127.0.0.1:8777 /tmp/speech.wav evals/results/browser-smoke
//
// The WAV (16-bit PCM) is played once into the page as if it were the microphone: a fault report, a
// quiet gap long enough for the read-back, then a "yes". The script presses Start, watches the page,
// and afterwards reads /admin. It calls the live model through the page's own WebSocket. It needs no
// install: the Playwright library and the Chromium build are paths you already have.

import { createRequire } from "node:module";
import { mkdirSync, writeFileSync, renameSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { execSync } from "node:child_process";

const [baseUrl, wavPath, outDir] = process.argv.slice(2);
const maxSeconds = Number(process.env.MAX_SECONDS ?? 75);
if (!baseUrl || !wavPath || !outDir || !process.env.PLAYWRIGHT_CORE || !process.env.CHROMIUM_PATH) {
  console.error("usage: PLAYWRIGHT_CORE=... CHROMIUM_PATH=... node tools/browser_smoke.mjs BASE_URL WAV OUT_DIR");
  process.exit(2);
}
const { chromium } = createRequire(import.meta.url)(process.env.PLAYWRIGHT_CORE);
mkdirSync(outDir, { recursive: true });

const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM_PATH,
  headless: true,
  args: [
    "--use-fake-ui-for-media-stream",
    "--use-fake-device-for-media-stream",
    `--use-file-for-fake-audio-capture=${wavPath}%noloop`,
    "--autoplay-policy=no-user-gesture-required",
  ],
});
const browserVersion = browser.version();
const context = await browser.newContext({
  viewport: { width: 1280, height: 720 },
  permissions: ["microphone"],
  recordVideo: { dir: outDir, size: { width: 1280, height: 720 } },
});
const page = await context.newPage();

const consoleErrors = [];
const pageErrors = [];
const ws = { opened: false, sentBinary: 0, receivedBinary: 0, receivedText: [], closeSeen: false };
page.on("console", (m) => { if (m.type() === "error") consoleErrors.push(m.text().slice(0, 300)); });
page.on("pageerror", (e) => pageErrors.push(String(e).slice(0, 300)));
page.on("websocket", (socket) => {
  ws.opened = true;
  socket.on("framesent", (f) => { if (typeof f.payload !== "string") ws.sentBinary += 1; });
  socket.on("framereceived", (f) => {
    if (typeof f.payload === "string") {
      try { ws.receivedText.push(JSON.parse(f.payload).type ?? "?"); } catch { ws.receivedText.push("unparsed"); }
    } else ws.receivedBinary += 1;
  });
  socket.on("close", () => { ws.closeSeen = true; });
});

const text = async (sel) => (await page.locator(sel).first().innerText().catch(() => "")).trim();
await page.goto(baseUrl, { waitUntil: "load" });
await page.click("#start");

const timeline = [];
let savedSeenAt = null;
for (let t = 0; t < maxSeconds; t += 1) {
  await page.waitForTimeout(1000);
  const snap = { t: t + 1, status: await text("#status"), error: await text("#error"), latency: await text("#latency"), cost: await text("#cost"), transcript: await text("#transcript"), citations: await text("#citations") };
  timeline.push(snap);
  if ([4, 9, 14, 20, 28, 36, 46].includes(t + 1)) await page.screenshot({ path: join(outDir, `t${String(t + 1).padStart(2, "0")}.png`) });
  if (savedSeenAt === null && /saved|WO-?\d/i.test(snap.transcript)) savedSeenAt = t + 1;
  if (savedSeenAt !== null && t + 1 >= savedSeenAt + 5) break;
}
await page.screenshot({ path: join(outDir, "final-page.png") });
await page.goto(`${baseUrl}/admin`, { waitUntil: "load" });
await page.waitForTimeout(1500);
const adminText = (await page.locator("body").innerText()).trim();
await page.screenshot({ path: join(outDir, "final-admin.png") });
await context.close();
await browser.close();

const video = readdirSync(outDir).find((f) => f.endsWith(".webm"));
if (video) renameSync(join(outDir, video), join(outDir, "page-run.webm"));
const last = timeline[timeline.length - 1];
const summary = {
  schema: 1,
  suite: "browser_smoke",
  generated_utc: new Date().toISOString(),
  git_revision: (() => { try { return execSync("git rev-parse HEAD", { stdio: ["ignore", "pipe", "ignore"] }).toString().trim(); } catch { return "unknown"; } })(),
  chromium_version: browserVersion,
  base_url: baseUrl,
  fake_microphone_wav: wavPath,
  seconds_watched: last.t,
  console_errors: consoleErrors,
  page_errors: pageErrors,
  websocket: { opened: ws.opened, frames_sent_binary: ws.sentBinary, frames_received_binary: ws.receivedBinary, received_text_types: [...new Set(ws.receivedText)], saw_close: ws.closeSeen },
  final_status: last.status,
  final_error: last.error,
  final_latency: last.latency,
  final_cost: last.cost,
  final_transcript: last.transcript,
  final_citations: last.citations,
  admin_text: adminText,
  work_order_listed: /WO-1001/.test(adminText),
  timeline_status_changes: timeline.filter((s, i) => i === 0 || s.status !== timeline[i - 1].status).map((s) => ({ t: s.t, status: s.status })),
};
writeFileSync(join(outDir, "summary.json"), JSON.stringify(summary, null, 2) + "\n");
console.log(JSON.stringify({ errors: consoleErrors.length + pageErrors.length, sent: ws.sentBinary, received: ws.receivedBinary, work_order_listed: summary.work_order_listed }));
