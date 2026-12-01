// Pure browser-side logic: no DOM, no network. Everything here is unit-tested in lib.test.mjs.

const OUT_RATE = 24000;
const INT16_SCALE = 32768;

// Float samples in [-1, 1] to 16-bit PCM. Out-of-range values are clamped first.
export function floatToInt16(f32) {
  const out = new Int16Array(f32.length);
  for (let i = 0; i < f32.length; i += 1) {
    out[i] = Math.max(-1, Math.min(1, f32[i])) * 32767; // the typed array truncates
  }
  return out;
}

// Plays 24 kHz PCM16 chunks back to back. Each chunk is a pre-scheduled buffer source,
// so flush() can silence everything that is queued the moment the user barges in.
export class PlayerQueue {
  constructor(ctx, sampleRate = OUT_RATE) {
    this.ctx = ctx;
    this.sampleRate = sampleRate;
    this.nextPlayTime = 0;
    this.active = new Set();
  }

  enqueue(i16) {
    if (i16.length === 0) return;
    const samples = new Float32Array(i16.length);
    for (let i = 0; i < i16.length; i += 1) samples[i] = i16[i] / INT16_SCALE;
    const buffer = this.ctx.createBuffer(1, samples.length, this.sampleRate);
    buffer.copyToChannel(samples, 0);
    const source = this.ctx.createBufferSource();
    source.buffer = buffer;
    source.connect(this.ctx.destination);
    const startAt = Math.max(this.ctx.currentTime, this.nextPlayTime);
    source.start(startAt);
    this.nextPlayTime = startAt + buffer.duration;
    this.active.add(source);
    source.onended = () => this.active.delete(source);
  }

  flush() {
    for (const source of this.active) {
      source.stop();
      source.disconnect();
    }
    this.active.clear();
    this.nextPlayTime = 0;
  }

  activeCount() {
    return this.active.size;
  }
}

// Shows "no reply yet" if no audio arrives within `ms` of the end of the user's turn.
export class NoReplyTimer {
  constructor(setTimeoutFn, clearTimeoutFn, onFire, ms = 8000) {
    this.setTimeoutFn = setTimeoutFn;
    this.clearTimeoutFn = clearTimeoutFn;
    this.onFire = onFire;
    this.ms = ms;
    this.handle = null;
  }

  arm() {
    this.cancel();
    this.handle = this.setTimeoutFn(() => {
      this.handle = null;
      this.onFire();
    }, this.ms);
  }

  cancel() {
    if (this.handle !== null) {
      this.clearTimeoutFn(this.handle);
      this.handle = null;
    }
  }
}

// A small energy gate over 640-sample frames: one speech start per onset, and a turn end
// after `holdFrames` consecutive quiet frames (8 frames of 40 ms is 320 ms).
export class EnergyGate {
  constructor(onSpeechStart, onTurnEnd, { threshold = 0.01, holdFrames = 8 } = {}) {
    this.onSpeechStart = onSpeechStart;
    this.onTurnEnd = onTurnEnd;
    this.threshold = threshold;
    this.holdFrames = holdFrames;
    this.speaking = false;
    this.quiet = 0;
  }

  push(rms) {
    const loud = rms >= this.threshold;
    if (!this.speaking) {
      if (loud) {
        this.speaking = true;
        this.quiet = 0;
        this.onSpeechStart();
      }
      return;
    }
    if (loud) {
      this.quiet = 0;
      return;
    }
    this.quiet += 1;
    if (this.quiet >= this.holdFrames) {
      this.speaking = false;
      this.quiet = 0;
      this.onTurnEnd();
    }
  }
}

// Route one server message: a binary frame is audio, a parsed object is a JSON frame.
export function handleServerMessage(msg, player, overlay, timer) {
  if (msg instanceof ArrayBuffer) {
    player.enqueue(new Int16Array(msg));
    timer.cancel();
    return;
  }
  switch (msg.type) {
    case "interrupted":
      player.flush();
      break;
    case "input_transcript":
      overlay.addTranscript("you", msg.text, msg.finished);
      break;
    case "output_transcript":
      overlay.addTranscript("agent", msg.text, msg.finished);
      break;
    case "tool_result":
      if (msg.name === "search_knowledge") {
        for (const hit of msg.result?.hits ?? []) overlay.addCitation(hit.cite);
      } else if (msg.name === "commit_work_order") {
        overlay.setStatus(`commit: ${msg.result?.status}`);
      }
      break;
    case "latency":
      overlay.setLatency(msg);
      break;
    case "usage":
      overlay.setCost(msg);
      break;
    case "error":
      overlay.showError(msg.message);
      break;
    default: // ready, turn_complete, tool_call: nothing to show
      break;
  }
}
