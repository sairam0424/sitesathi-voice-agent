// Drive the real browser page with a fake microphone and record what happened.
//
// 1. Build the fake-microphone WAV (16 kHz mono 16-bit; the clips come from `tools/make_audio`):
//      ffmpeg -y -f lavfi -t 1.5 -i anullsrc=r=16000:cl=mono -i evals/audio/clean/U17.wav \
//        -f lavfi -t 12.5 -i anullsrc=r=16000:cl=mono -i evals/audio/followup/yes_en.wav \
//        -f lavfi -t 14 -i anullsrc=r=16000:cl=mono \
//        -filter_complex "[0:a][1:a][2:a][3:a][4:a]concat=n=5:v=0:a=1[out]" -map "[out]" \
//        -ar 16000 -ac 1 -c:a pcm_s16le /tmp/speech.wav
//    The 1.5 s lead must outlast the time from opening the microphone to an open socket (the page drops
//    frames until then); the 12.5 s gap must outlast the read-back, because the "yes" arrives at a fixed
//    time: this is one open-loop timing, not a conversation the script reacts to.
// 2. Start the server on a freshly seeded throwaway database, on a spare loopback port:
//      uv run python -m gva.domain.seed --db /tmp/smoke.db --reset
//      uv run python -m gva.server --host 127.0.0.1 --port 8777 --db /tmp/smoke.db
// 3. Run (the Playwright library and a Chromium build are paths you already have; nothing is installed):
//      PLAYWRIGHT_CORE=/path/to/node_modules/playwright-core CHROMIUM_PATH=/path/to/chrome-headless-shell \
//      node tools/browser_smoke.mjs http://127.0.0.1:8777 /tmp/speech.wav /tmp/smoke-out
//    The output folder is overwritten; the committed evidence is evals/results/browser-smoke.
//
// The script presses Start, watches the page, then reads /admin. It calls the live model through the
// page's own WebSocket. It exits 1 when its checks fail (see `checks` in summary.json), 2 on bad usage.

import { createRequire } from "node:module";
import { mkdirSync, writeFileSync, renameSync, readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { createHash } from "node:crypto";
import { execFileSync } from "node:child_process";

const [baseUrl, wavPath, outDir] = process.argv.slice(2);
const maxSeconds = Number(process.env.MAX_SECONDS ?? 75);
if (!baseUrl || !wavPath || !outDir || !process.env.PLAYWRIGHT_CORE || !process.env.CHROMIUM_PATH) {
  console.error("usage: PLAYWRIGHT_CORE=... CHROMIUM_PATH=... node tools/browser_smoke.mjs BASE_URL WAV OUT_DIR");
  process.exit(2);
}
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_CORE);
const playwrightVersion = (() => { try { return require(join(process.env.PLAYWRIGHT_CORE, "package.json")).version; } catch { return "unknown"; } })();
mkdirSync(outDir, { recursive: true });

const wavBytes = readFileSync(wavPath);
const wavByteRate = wavBytes.readUInt32LE(28);
const launchArgs = [
  "--use-fake-ui-for-media-stream",
  "--use-fake-device-for-media-stream",
  `--use-file-for-fake-audio-capture=${wavPath}%noloop`,
  "--autoplay-policy=no-user-gesture-required",
];
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH, headless: true, args: launchArgs });
const browserVersion = browser.version();
const context = await browser.newContext({
  viewport: { width: 1280, height: 720 },
  permissions: ["microphone"],
  recordVideo: { dir: outDir, size: { width: 1280, height: 720 } },
});
// Count what the page's playback queue schedules: every AudioContext it creates and every buffer source it starts.
await context.addInitScript(() => {
  window.__audio = { contexts: [], sources: 0, started: 0 };
  const Original = window.AudioContext;
  window.AudioContext = class extends Original {
    constructor(options) {
      super(options);
      window.__audio.contexts.push(this);
      const make = this.createBufferSource.bind(this);
      this.createBufferSource = () => {
        const source = make();
        window.__audio.sources += 1;
        const start = source.start.bind(source);
        source.start = (...args) => { window.__audio.started += 1; return start(...args); };
        return source;
      };
    }
  };
});
const page = await context.newPage();

const consoleErrors = [];
const pageErrors = [];
const ws = { created: false, sentBinary: 0, receivedBinary: 0, sentControl: [], receivedText: [], closeSeen: false };
page.on("console", (m) => { if (m.type() === "error") consoleErrors.push(m.text().slice(0, 300)); });
page.on("pageerror", (e) => pageErrors.push(String(e).slice(0, 300)));
page.on("websocket", (socket) => {
  ws.created = true;
  socket.on("framesent", (f) => {
    if (typeof f.payload !== "string") { ws.sentBinary += 1; return; }
    try { const m = JSON.parse(f.payload); ws.sentControl.push({ type: m.type, action: m.action, speech_end_offset_ms: m.speech_end_offset_ms }); } catch { ws.sentControl.push({ type: "unparsed" }); }
  });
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
  if ([9, 20].includes(t + 1)) await page.screenshot({ path: join(outDir, `t${String(t + 1).padStart(2, "0")}.png`) });
  if (savedSeenAt === null && /committed/i.test(snap.status)) savedSeenAt = t + 1;
  if (savedSeenAt !== null && t + 1 >= savedSeenAt + 5) break;
}
await page.screenshot({ path: join(outDir, "final-page.png") });
const audio = await page.evaluate(() => ({
  contexts: window.__audio.contexts.map((c) => ({ sample_rate: c.sampleRate, state: c.state, current_time_s: Math.round(c.currentTime * 100) / 100 })),
  buffer_sources_created: window.__audio.sources,
  buffer_sources_started: window.__audio.started,
}));
await page.goto(`${baseUrl}/admin`, { waitUntil: "load" });
await page.waitForTimeout(1500);
const adminText = (await page.locator("body").innerText()).trim();
await page.screenshot({ path: join(outDir, "final-admin.png") });
await context.close();
await browser.close();

const video = readdirSync(outDir).find((f) => f.endsWith(".webm"));
if (video) renameSync(join(outDir, video), join(outDir, "page-run.webm"));
const last = timeline[timeline.length - 1];
const workOrders = adminText.match(/WO-\d+/g) ?? [];
const checks = {
  no_console_or_page_errors: consoleErrors.length === 0 && pageErrors.length === 0,
  server_sent_ready: ws.receivedText.includes("ready"),
  microphone_frames_sent: ws.sentBinary > 100,
  page_sent_turn_end_signal: ws.sentControl.some((c) => c.action === "user_turn_end"),
  audio_frames_received: ws.receivedBinary > 0,
  playback_sources_started: audio.buffer_sources_started > 0,
  status_committed: /committed/i.test(last.status),
  exactly_one_work_order_listed: workOrders.length === 1,
};
const summary = {
  schema: 1,
  suite: "browser_smoke",
  generated_utc: new Date().toISOString(),
  git_revision: (() => { try { return execFileSync("git", ["rev-parse", "HEAD"], { stdio: ["ignore", "pipe", "ignore"] }).toString().trim(); } catch { return "unknown"; } })(),
  chromium_version: browserVersion,
  playwright_core_version: playwrightVersion,
  launch_args: launchArgs.map((a) => a.replace(wavPath, "<wav>")),
  permissions_granted: ["microphone"],
  base_url: baseUrl,
  fake_microphone_wav: { path: wavPath, sha256: createHash("sha256").update(wavBytes).digest("hex"), seconds_approx: Math.round((wavBytes.length - 44) / wavByteRate * 10) / 10 },
  seconds_watched: last.t,
  console_errors: consoleErrors,
  page_errors: pageErrors,
  websocket: {
    created: ws.created,
    frames_sent_binary: ws.sentBinary,
    frames_received_binary: ws.receivedBinary,
    control_frames_sent: ws.sentControl,
    received_text_types: [...new Set(ws.receivedText)],
    saw_close: ws.closeSeen,
  },
  playback: audio,
  final_status: last.status,
  final_error: last.error,
  final_latency: last.latency,
  final_cost: last.cost,
  final_transcript: last.transcript,
  final_citations: last.citations,
  admin_text: adminText,
  work_orders_listed: workOrders,
  timeline_status_changes: timeline.filter((s, i) => i === 0 || s.status !== timeline[i - 1].status).map((s) => ({ t: s.t, status: s.status })),
  checks,
  passed: Object.values(checks).every(Boolean),
};
writeFileSync(join(outDir, "summary.json"), JSON.stringify(summary, null, 2) + "\n");
console.log(JSON.stringify({ passed: summary.passed, failed_checks: Object.entries(checks).filter(([, ok]) => !ok).map(([k]) => k), mic_frames_sent: ws.sentBinary, audio_frames_received: ws.receivedBinary, buffer_sources_started: audio.buffer_sources_started }));
process.exit(summary.passed ? 0 : 1);
