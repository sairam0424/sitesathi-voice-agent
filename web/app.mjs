// Browser client: microphone in, model audio out, and an overlay of latency, cost and citations.
// The testable logic lives in lib.mjs; this file is the DOM and Web Audio glue.

import { EnergyGate, NoReplyTimer, PlayerQueue, floatToInt16, handleServerMessage } from "./lib.mjs";

const IN_RATE = 16000;
const OUT_RATE = 24000;
const FRAME_SAMPLES = 640; // 40 ms at 16 kHz
const GATE_DELAY_MS = 320; // 8 quiet frames of 40 ms: the back-dating offset for turn ends

const $ = (id) => document.getElementById(id);

// Collects the microphone into exact 640-sample frames and posts each one to the page.
const FRAMER_SOURCE = [
  "class Framer extends AudioWorkletProcessor {",
  "  constructor() { super(); this.buffer = new Float32Array(" + FRAME_SAMPLES + "); this.filled = 0; }",
  "  process(inputs) {",
  "    const channel = inputs[0][0];",
  "    if (!channel) return true;",
  "    for (let i = 0; i < channel.length; i += 1) {",
  "      this.buffer[this.filled++] = channel[i];",
  "      if (this.filled === this.buffer.length) {",
  "        this.port.postMessage(this.buffer.slice());",
  "        this.filled = 0;",
  "      }",
  "    }",
  "    return true;",
  "  }",
  "}",
  'registerProcessor("framer", Framer);',
].join("\n");

function rms(frame) {
  let sum = 0;
  for (let i = 0; i < frame.length; i += 1) sum += frame[i] * frame[i];
  return Math.sqrt(sum / frame.length);
}

function fmtMs(value) {
  return value === null || value === undefined ? "n/a" : Math.round(value) + " ms";
}

function describeGroup(label, group) {
  if (!group || group.n === 0) return label + ": no turns yet";
  const p95 = group.indicative ? "p95: n too small" : "p95 " + fmtMs(group.p95_ms);
  return label + ": p50 " + fmtMs(group.p50_ms) + ", " + p95 + " (n=" + group.n + ")";
}

const overlay = {
  current: { you: null, agent: null },
  setLatency(frame) {
    const last = "last " + fmtMs(frame.last_ms) + (frame.with_tool ? " (tool turn)" : "");
    $("latency").textContent = [
      last,
      describeGroup("no tool", frame.groups.no_tool),
      describeGroup("tool", frame.groups.tool),
    ].join(" | ");
  },
  setCost(frame) {
    const range = frame.cost_lo_usd === undefined
      ? "cost unavailable"
      : "$" + frame.cost_lo_usd.toFixed(4) + " to $" + frame.cost_hi_usd.toFixed(4);
    $("cost").textContent =
      range + " so far (" + frame.prompt_tokens + " in, " + frame.output_tokens + " out this turn)";
  },
  setStatus(text) {
    $("status").textContent = text;
  },
  addTranscript(role, text, finished) {
    let line = this.current[role];
    if (!line) {
      line = document.createElement("p");
      line.className = role;
      $("transcript").appendChild(line);
      this.current[role] = line;
    }
    line.textContent = (role === "you" ? "You" : "Agent") + ": " + text;
    line.classList.toggle("partial", !finished);
    if (finished) this.current[role] = null;
    $("transcript").scrollTop = $("transcript").scrollHeight;
  },
  addCitation(cite) {
    const chip = document.createElement("span");
    chip.className = "chip";
    chip.textContent = cite; // textContent, never innerHTML
    $("citations").appendChild(chip);
  },
  showNoReply() {
    $("noreply").hidden = false;
  },
  showError(message) {
    $("error").textContent = message;
  },
};

const state = { ws: null, audio: null, gate: null, talking: false, player: null, playCtx: null };
const timer = new NoReplyTimer(
  (fn, ms) => setTimeout(fn, ms),
  (handle) => clearTimeout(handle),
  () => overlay.showNoReply(),
);

function sendControl(action, fields = {}) {
  if (state.ws && state.ws.readyState === WebSocket.OPEN) {
    state.ws.send(JSON.stringify({ type: "control", action, ...fields }));
  }
}

function endTurn(offsetMs) {
  sendControl("user_turn_end", { speech_end_offset_ms: offsetMs });
  $("noreply").hidden = true;
  timer.arm();
}

async function openMicrophone(onFrame) {
  const stream = await navigator.mediaDevices.getUserMedia({
    audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true },
  });
  const ctx = new AudioContext({ sampleRate: IN_RATE });
  const url = URL.createObjectURL(new Blob([FRAMER_SOURCE], { type: "application/javascript" }));
  await ctx.audioWorklet.addModule(url);
  const node = new AudioWorkletNode(ctx, "framer");
  node.port.onmessage = (event) => onFrame(event.data);
  ctx.createMediaStreamSource(stream).connect(node);
  return { ctx, stream, node };
}

function onMicFrame(frame) {
  const ptt = $("ptt").checked;
  if (!ptt && state.gate) state.gate.push(rms(frame));
  if (!state.ws || state.ws.readyState !== WebSocket.OPEN) return;
  if (!ptt || state.talking) state.ws.send(floatToInt16(frame).buffer);
}

function connect(ptt) {
  const sid = crypto.randomUUID().replaceAll("-", "").slice(0, 24);
  const scheme = location.protocol === "https:" ? "wss" : "ws";
  const query = "sid=" + sid + (ptt ? "&ptt=1" : "");
  const ws = new WebSocket(scheme + "://" + location.host + "/run_live?" + query);
  ws.binaryType = "arraybuffer";
  ws.onmessage = (event) => {
    if (ws !== state.ws) return; // a socket that has been replaced by a restart
    const msg = typeof event.data === "string" ? JSON.parse(event.data) : event.data;
    if (msg instanceof ArrayBuffer) $("noreply").hidden = true; // a late reply clears the notice
    if (msg.type === "ready") overlay.setStatus("Connected (" + msg.model + ")");
    handleServerMessage(msg, state.player, overlay, timer);
  };
  ws.onclose = (event) => {
    // After a restart the old socket closes late: it must not reset the new session's controls.
    if (state.ws !== ws && state.ws !== null) return;
    overlay.setStatus(event.code === 1000 ? "Session ended" : "Disconnected (code " + event.code + ")");
    $("start").disabled = false;
    $("start").textContent = "Start";
    $("talk").disabled = true;
    if (state.ws === ws) state.ws = null;
  };
  return ws;
}

async function start() {
  // Both audio contexts are created inside this click handler; browsers block them otherwise.
  $("start").disabled = true;
  $("error").textContent = "";
  try {
    if (!state.playCtx) state.playCtx = new AudioContext({ sampleRate: OUT_RATE });
    await state.playCtx.resume();
    state.player = new PlayerQueue(state.playCtx);
    state.gate = new EnergyGate(
      () => sendControl("user_speech_start"),
      () => endTurn(GATE_DELAY_MS),
    );
    if (!state.audio) state.audio = await openMicrophone(onMicFrame);
    await state.audio.ctx.resume();
  } catch (error) {
    overlay.showError("Could not start audio: " + error.message);
    $("start").disabled = false;
    return;
  }
  const ptt = $("ptt").checked;
  state.ws = connect(ptt);
  $("start").textContent = "Restart";
  $("start").disabled = false;
  $("talk").disabled = !ptt;
}

function holdToTalk(down) {
  if (!$("ptt").checked || !state.ws || down === state.talking) return;
  state.talking = down;
  $("talk").classList.toggle("held", down);
  if (down) {
    sendControl("user_speech_start");
    sendControl("unmute");
  } else {
    sendControl("mute");
    endTurn(0);
  }
}

$("start").addEventListener("click", () => {
  if (state.ws) state.ws.close(1000);
  start();
});
$("ptt").addEventListener("change", () => {
  // The mode is fixed per session, so switching it starts a new one.
  if (state.ws) {
    state.ws.close(1000);
    start();
  }
});
$("talk").addEventListener("pointerdown", () => holdToTalk(true));
$("talk").addEventListener("pointerup", () => holdToTalk(false));
$("talk").addEventListener("pointerleave", () => holdToTalk(false));
