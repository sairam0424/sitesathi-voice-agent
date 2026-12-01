import test from "node:test";
import assert from "node:assert/strict";

import {
  EnergyGate,
  NoReplyTimer,
  PlayerQueue,
  floatToInt16,
  handleServerMessage,
} from "./lib.mjs";

function fakeContext() {
  const sources = [];
  return {
    currentTime: 1.0,
    destination: {},
    sources,
    createBuffer(channels, length, rate) {
      return { length, duration: length / rate, copyToChannel() {} };
    },
    createBufferSource() {
      const source = {
        started: null,
        stopped: false,
        disconnected: false,
        connect() {},
        start(when) { this.started = when; },
        stop() { this.stopped = true; },
        disconnect() { this.disconnected = true; },
      };
      sources.push(source);
      return source;
    },
  };
}

function fakeOverlay() {
  const calls = [];
  const record = (name) => (...args) => calls.push([name, ...args]);
  return {
    calls,
    setLatency: record("setLatency"),
    setCost: record("setCost"),
    setStatus: record("setStatus"),
    addTranscript: record("addTranscript"),
    addCitation: record("addCitation"),
    showNoReply: record("showNoReply"),
    showError: record("showError"),
  };
}

function fakeTimers() {
  let nextId = 1;
  const pending = new Map();
  return {
    pending,
    setTimeout(callback, ms) { const id = nextId++; pending.set(id, { callback, ms }); return id; },
    clearTimeout(id) { pending.delete(id); },
    fireAll() { for (const [id, { callback }] of [...pending]) { pending.delete(id); callback(); } },
  };
}

test("test_floatToInt16_clamps", () => {
  const out = floatToInt16(Float32Array.from([-2, -1, 0, 0.5, 1, 2]));
  assert.deepEqual([...out], [-32767, -32767, 0, 16383, 32767, 32767]);
});

test("test_flush_stops_every_source", () => {
  const ctx = fakeContext();
  const player = new PlayerQueue(ctx);
  for (let i = 0; i < 3; i += 1) player.enqueue(new Int16Array(2400));
  assert.equal(player.activeCount(), 3);

  player.flush();

  assert.equal(player.activeCount(), 0);
  assert.ok(ctx.sources.every((s) => s.stopped && s.disconnected));
});

test("test_flush_resets_nextPlayTime", () => {
  const ctx = fakeContext();
  const player = new PlayerQueue(ctx);
  player.enqueue(new Int16Array(24000)); // one second of audio
  player.enqueue(new Int16Array(24000));
  assert.equal(ctx.sources[0].started, 1.0);
  assert.equal(ctx.sources[1].started, 2.0); // queued back to back
  assert.equal(player.nextPlayTime, 3.0);

  player.flush();
  assert.equal(player.nextPlayTime, 0);
  ctx.currentTime = 5.0;
  player.enqueue(new Int16Array(2400));
  assert.equal(ctx.sources[2].started, 5.0); // starts now, not at the old schedule
});

test("test_interrupted_message_flushes_player", () => {
  const ctx = fakeContext();
  const player = new PlayerQueue(ctx);
  player.enqueue(new Int16Array(2400));
  handleServerMessage({ type: "interrupted" }, player, fakeOverlay(), new NoReplyTimer(setTimeout, clearTimeout, () => {}));
  assert.equal(player.activeCount(), 0);
  assert.ok(ctx.sources[0].stopped);
});

test("test_no_reply_timer_fires_after_8s_and_cancels_on_audio", () => {
  const timers = fakeTimers();
  let fired = 0;
  const timer = new NoReplyTimer(timers.setTimeout, timers.clearTimeout, () => { fired += 1; });
  timer.arm();
  assert.equal([...timers.pending.values()][0].ms, 8000);
  timers.fireAll();
  assert.equal(fired, 1);

  timer.arm();
  // The first audio of the reply cancels it before it can fire.
  const player = new PlayerQueue(fakeContext());
  handleServerMessage(new Int16Array(100).buffer, player, fakeOverlay(), timer);
  assert.equal(timers.pending.size, 0);
  timers.fireAll();
  assert.equal(fired, 1);
});

test("test_energy_gate_fires_speech_start_once_per_onset", () => {
  const events = [];
  const gate = new EnergyGate(() => events.push("start"), () => events.push("end"));
  [0.0, 0.2, 0.3, 0.25].forEach((rms) => gate.push(rms));
  assert.deepEqual(events, ["start"]); // loud frames after the onset do not repeat it
  for (let i = 0; i < 8; i += 1) gate.push(0.0);
  gate.push(0.2); // a new onset
  assert.deepEqual(events, ["start", "end", "start"]);
});

test("test_energy_gate_ends_turn_after_8_quiet_frames", () => {
  const events = [];
  const gate = new EnergyGate(() => events.push("start"), () => events.push("end"));
  gate.push(0.2);
  for (let i = 0; i < 7; i += 1) gate.push(0.001);
  assert.deepEqual(events, ["start"]); // seven quiet frames are not enough
  gate.push(0.001);
  assert.deepEqual(events, ["start", "end"]);
});

test("test_energy_gate_resets_hold_on_loud_frame", () => {
  const events = [];
  const gate = new EnergyGate(() => events.push("start"), () => events.push("end"));
  gate.push(0.2);
  for (let i = 0; i < 7; i += 1) gate.push(0.0);
  gate.push(0.2); // a loud frame restarts the count
  for (let i = 0; i < 7; i += 1) gate.push(0.0);
  assert.deepEqual(events, ["start"]);
  gate.push(0.0);
  assert.deepEqual(events, ["start", "end"]);
});

test("test_server_messages_reach_the_overlay", () => {
  const overlay = fakeOverlay();
  const player = new PlayerQueue(fakeContext());
  const timer = new NoReplyTimer(setTimeout, clearTimeout, () => {});
  const send = (msg) => handleServerMessage(msg, player, overlay, timer);

  send({ type: "input_transcript", text: "CH-2", finished: false });
  send({ type: "output_transcript", text: "Okay", finished: true });
  send({ type: "tool_result", name: "search_knowledge", result: { hits: [{ cite: "MAN-1.1" }, { cite: "RB-01" }] } });
  send({ type: "tool_result", name: "commit_work_order", result: { status: "cancelled" } });
  send({ type: "latency", last_ms: 1500 });
  send({ type: "usage", cost_lo_usd: 0.01 });
  send({ type: "error", code: "bad_frame", message: "oops" });
  for (const ignored of ["ready", "turn_complete", "tool_call"]) send({ type: ignored });

  assert.deepEqual(overlay.calls, [
    ["addTranscript", "you", "CH-2", false],
    ["addTranscript", "agent", "Okay", true],
    ["addCitation", "MAN-1.1"],
    ["addCitation", "RB-01"],
    ["setStatus", "commit: cancelled"],
    ["setLatency", { type: "latency", last_ms: 1500 }],
    ["setCost", { type: "usage", cost_lo_usd: 0.01 }],
    ["showError", "oops"],
  ]);
});

test("test_search_result_without_hits_adds_no_citation", () => {
  const overlay = fakeOverlay();
  const player = new PlayerQueue(fakeContext());
  const timer = new NoReplyTimer(setTimeout, clearTimeout, () => {});
  handleServerMessage({ type: "tool_result", name: "search_knowledge", result: { status: "no_hits" } }, player, overlay, timer);
  assert.deepEqual(overlay.calls, []);
});
