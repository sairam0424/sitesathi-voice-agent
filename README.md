# SiteSathi (gva): a voice co-pilot for maintenance technicians

Built for the Build with Google Gemini: Voice & Conversational AI Challenge, problem statement 01
(Voice-Powered Enterprise Knowledge & Decision Agent). Team Not Humans.

Demo video (2 minutes): https://youtu.be/PVE73RJS6eQ

A technician speaks a fault or a question. The agent answers from a small knowledge base and says the
document id, or drafts a work order and reads asset, fault and priority back (the agent is told to spell the
asset tag; in a rough text check about 49 to 51 of 54 read-backs did).
The work order is saved only after the read-back has ended, the technician's next turn has ended and a
294 ms grace wait has passed without speech (the guard cannot tell a yes from other sounds; see
`docs/limitations.md`). In the tests English met the project's own language check (5 of 6 clean synthetic
utterances) in every run; Hinglish met its check once (6 of 8, in a pre-freeze run with a stub tool) and scored
5 of 8 in the final run; Tanglish, Hindi and Tamil did not.

Everything here is synthetic data. Keys live only in a git-ignored `.env` file. Every figure in this README,
the submission text and the drafts comes from a results file under `evals/results/` (the few exceptions are
marked where they occur) and is directional: small samples, one machine, one network.

## At a glance

| | |
| :--- | :--- |
| Gemini | Gemini Live API, `gemini-3.8-live` (native audio), through Google's Agent Development Kit 2.15.1 (`Runner.run_live`), on a free-tier Developer API key. A text agent (`gemini-3.8-flash`) and an MCP server exist; what was checked is in the table below. |
| Action | Three tools (`search_knowledge`, `prepare_work_order`, `commit_work_order`) behind a session guard; the save is idempotent per draft (`UNIQUE(draft_id)`). |
| Evidence | The results table just below: frozen code, replayed synthetic voices, one machine, directional. Details in `docs/submission/prototype.md` and `docs/limitations.md`; two full trials, one that worked and one that saved the wrong asset, in `docs/sample-trial.md`. |
| Deck | `docs/submission/SiteSathi-prototype-deck.pdf` |
| Not done | No deployment on Google Cloud, no registration in the Gemini Enterprise app (level E0, local only). The browser page ran end to end in headless Chromium with a fake microphone playing recorded text-to-speech (one saved run), and once by hand with the author's real microphone and a headset in Chrome (five short tests: an English fault report saved, a spoken question answered with a cited document, a Hinglish fault report saved with an English reply, "No, wait" before any read-back (no draft existed, so nothing was saved; not a test of declining), "Stop" during a long answer: the author heard the voice cut off right away, not timed); speakers, noise, other voices and a spoken no to a read-back are untested. No open-source licence is granted (all rights reserved unless the authors add one); the code is made public for hackathon evaluation. |

### What was measured

Frozen code, replayed text-to-speech voices, one machine, small samples: read these as a direction, not a rate.

| Measured | Result |
| :--- | :--- |
| Expected work order saved | 46 of 130 attempts (30 utterances at clean, 15, 5 and 0 dB noise, plus 10 held-out utterances in babble at 5 dB; clean audio, all 30 utterances: 17 of 30). Of the other 84, 81 saved nothing (mostly mis-hearings, or a "please repeat" the test harness cannot answer) and 3 saved a different order (next row). 80 of the 130 attempts use utterances the prompt was tuned on; the 10 held-out utterances alone, 50 attempts, gave 16 of 50 |
| Wrong asset saved | 3 of the 49 saved orders (all three Hinglish) |
| Spoken no to a read-back | 0 of 5 saved (5 more trials never reached a read-back) |
| Interruption 100 ms after the save call | 5 of 5 first save attempts cancelled (2 were then saved by the test's second yes; 5 more trials never reached the save); interrupting 394 ms after the call did not stop the save in the 2 trials that reached it |
| Cited answers (English) | 9 of 9 searched, 7 of 9 spoke a document id |
| Time to first audio, at the server | median 999 ms with no tool call, 1,492 ms with one |
| Cost, list-price estimates, not invoices | $0.014 to $0.019 per successful call; $0.027 to $0.035 per success counting failed attempts |
| Languages, own bar on clean audio | English met it in all 3 runs; Hinglish once in three (6 of 8, then 5 of 8 twice); Tanglish, Hindi and Tamil did not and are not claimed |

| Judging criterion | Where to look |
| :--- | :--- |
| Gemini Enterprise capability | `docs/architecture.md` (Live API, ADK, tools, MCP, text agent), `docs/gemini-enterprise-link.md` (what exists and what does not) |
| Product quality and execution | the guard (`src/gva/live/guard.py`), the offline tests and mutation check (below), `evals/` (state-based scoring, frozen code), `docs/review/` (three review passes) |
| Use case and business impact | `docs/submission/prototype.md` (accuracy, safety, latency, cost); human-cost assumptions are not supplied, so unit economics are not computed |
| Innovation and presentation | success read from the database rather than from what the voice said; the rejected prompt change in `docs/decisions.md`; the deck |

### Gemini capabilities used, and how far each was checked

| Capability | Where | Status |
| :--- | :--- | :--- |
| Live API native audio in and out (`gemini-3.8-live`) | `src/gva/live/bridge.py`, `runconfig.py` | verified live: every evaluation trial |
| ADK `Runner.run_live` with a live request queue | `src/gva/live/bridge.py` | verified live |
| Tool calling (three tools, blocking) | `src/gva/domain/tools.py` | verified live: the dialog test and the product runs |
| Input and output audio transcription | `runconfig.py` | verified: transcripts are in the results files |
| Interruption (server voice activity detection) | `evals/suites/spike_a.py`, `stress.py` | measured: noticed 10 of 10, old audio stopped about 0.2 s later |
| Session resumption, context-window compression (25k to 8k tokens) | `runconfig.py` | configured; not shown to trigger in any run |
| Tuned voice detection, push-to-talk | `evals/suites/spike_b.py` | measured, not adopted |
| Browser page (microphone capture, energy gate, playback, live panels) | `web/` | one saved end-to-end run in headless Chromium with a fake microphone playing recorded text-to-speech: connected, 683 microphone frames sent, the page's energy gate sent its turn-end signal, 44 audio frames received and 44 playback buffers started, transcript and read-back shown, saved, `WO-1001` on `/admin`, no console or page errors (`tools/browser_smoke.mjs`, `evals/results/browser-smoke`; earlier runs with earlier versions of the script behaved the same); plus one short hand-run rehearsal on 2026-12-05 with a real microphone and headset in Chrome (five tests: an English fault report to a saved order, a spoken question answered with `MAN-1.1`, a Hinglish fault report saved but answered in English, "No, wait" before any read-back (no draft existed, so nothing was saved; not a test of declining), and "Stop" during a long answer: the author heard the voice cut off right away, not timed; the two saved rows and the server log agree: `evals/results/rehearsal-2026-12-05`); not run with speakers, noise, other voices or a spoken no to a read-back |
| MCP server (same tool names) | `src/gva/mcp_server.py` | tested in process; one saved run over loopback HTTP, driven by an MCP client (`tools/mcp_http_probe.py`, `evals/results/mcp-http`; the offline test suite also starts it on loopback); no MCP host connected |
| Text agent (`gemini-3.8-flash`) | `src/gva/text_agent.py` | structure checked offline; the committed live test on 3.8-flash returned 503 on every attempt, the last on 2026-12-04 (`evals/results/text-agent-live-503`); one saved probe run on `gemini-3.6-flash` passed (`tools/text_agent_probe.py`, `evals/results/text-agent-probe`) |
| Agent Platform, Agent Runtime, Cloud Run, Model Armor, Agent Gateway, Gemini Enterprise app | | not used (level E0) |

## Try it

```bash
uv sync
printf 'GEMINI_API_KEY=<your key>\n' > .env     # free-tier key from Google AI Studio
uv run python -m gva.domain.seed --db data/demo.db --reset
uv run python -m gva.server --host 127.0.0.1 --port 8765 --db data/demo.db
```

Open `http://127.0.0.1:8765/` and press Start (use a headset); work orders appear at `/admin`. The page ran end
to end in headless Chromium with a fake microphone playing text-to-speech (one saved run,
`evals/results/browser-smoke`), and once by hand with a real microphone and a headset (five short tests: an English
fault report, a spoken question, a Hinglish fault report, "No, wait" and "Stop";
`evals/results/rehearsal-2026-12-05`); speakers, noise, other voices and a spoken no to a read-back are untested
(see `docs/limitations.md`).

If the page says "upstream error", look at the terminal: "No API key was provided" means `.env` is missing or its key line is empty.

Running `uv run pytest -q` on a fresh clone: six tests in `tests/evals/test_product_suite.py` need the
generated audio (built on macOS with `say` and ffmpeg, see below) and one test expects
`git config core.hooksPath .githooks`. Without those steps those seven tests fail and the rest pass: a fresh clone
shows 7 failed, 234 passed; after building the audio (about 2 minutes) and setting the hooks path it shows
241 passed, 3 deselected.

## Prerequisites

* Python 3.12 and [uv](https://docs.astral.sh/uv/); Node for the browser tests (they were run on
  Node 26; no other version was tried).
* `ffmpeg` and macOS `say` to build the synthetic test audio.
* `gitleaks` for the commit hook.
* A Gemini Developer API key from Google AI Studio (free tier is enough; nothing here enables
  billing).

## Set-up

```bash
uv sync
git config core.hooksPath .githooks        # runs gitleaks before every commit
cp .env.example .env                       # then put your own key after GEMINI_API_KEY= (.env is git-ignored)
```

Put the key on one line in `.env` as `GEMINI_API_KEY=<your key>`. The code never prints it and
refuses to start if a cloud-backend flag such as `GOOGLE_GENAI_USE_VERTEXAI` is set.

## Build the audio

The evaluation clips are generated, not committed.

```bash
uv run python -m tools.make_audio --utterances evals/utterances.yaml --out evals/audio --snr 15 5 0
uv run python -m tools.make_audio --check
```

Recording the twelve twin utterances in your own voice into `evals/audio/real/<id>.wav` lets the
evaluation compare synthetic and real speech; without them those rows are reported as skipped.

## Seed and start the server

```bash
uv run python -m gva.domain.seed --db data/demo.db --reset
uv run python -m gva.server --host 127.0.0.1 --port 8765 --db data/demo.db
```

Open `http://127.0.0.1:8765/` and press Start. Work orders appear at
`http://127.0.0.1:8765/admin`. A local MCP server with the same three tool names is meant to run with
`uv run python -m gva.mcp_server --db data/demo.db` on port 8766 (one saved run over loopback HTTP: `tools/mcp_http_probe.py`). Its save takes an extra
`confirmation_text` argument and has no read-back gate, and it accepts any `--host`, so run it on
loopback only.

## Run the checks

```bash
uv run pytest -q                                  # offline tests, no external network (one starts a loopback MCP server); 241 passed after the audio build and the hooks path, see Try it
uv run ruff check .
node --test --test-reporter=tap web/lib.test.mjs  # browser logic
uv run python -m tools.check_claims               # wording the project does not use
uv run python -m tools.check_synthetic            # needs a .denylist of terms to keep out
uv run python -m tools.mutation_check             # do the safety tests fail when code is broken?
uv run pytest -m live -q                          # live tests; they call the model
uv run python -m tools.mcp_http_probe --out evals/results/mcp-http   # the MCP server over loopback HTTP
uv run python -m tools.text_agent_probe --model gemini-3.6-flash --out evals/results/text-agent-probe   # live
```

The browser page can be driven without a person by `tools/browser_smoke.mjs`: it presses Start in headless
Chromium while a fake microphone plays a WAV of recorded text-to-speech (the header comment gives the WAV recipe,
how to start the server on a freshly seeded database and the command; the Playwright library and the Chromium
build are paths you supply, nothing is installed). It calls the live model, checks eight things (no console or
page errors, `ready` from the server, microphone frames sent, the page's turn-end signal, audio frames received,
playback buffers started, status committed, exactly one work order on `/admin`) and exits 1 if one fails. The
saved run is in `evals/results/browser-smoke`.

## Run the evaluation

Suites call the live model and use the free-tier quota, one session at a time. Do not run the
offline tests while a suite is running: they compete for the CPU and can disturb the paced audio.

```bash
uv run python -m evals.run suite --suite spike_a --out evals/results/spikeA
uv run python -m evals.run suite --suite spike_b --out evals/results/spikeB
uv run python -m evals.run suite --suite product --subset tuning --cond clean,snr5 --out evals/results/baseline
uv run python -m evals.report --check evals/results/spikeA/summary.json --allow-pending
```

Every suite appends each trial to `events.jsonl` and rebuilds `summary.json` from it, so a
stopped run resumes where it stopped. Success is read from the trial's own database, never from
what the voice said.

## Limitations

See `docs/limitations.md`. In short: synthetic data, and every evaluated voice is text-to-speech (no real-voice recordings were run); Hindi and Tamil
text not reviewed by a native reader; a read-back guard that does not understand speech and does not catch speech between the yes and the save call; the agent
answers background speech; the browser page has had one short hand-run rehearsal with a real microphone and headset (five tests, English and Hinglish) and one fake-microphone run, and nothing more (no speakers, noise, other voices or a spoken no to a read-back; the agent answers Hinglish in English) and the text sibling's
live test has not passed (the model it names is overloaded); no deployment or registration beyond
the developer's machine.

## Licence

No licence file is included. The code is public so that the hackathon judges can read and run it; all rights are reserved by the authors and nothing here grants permission to copy, modify or redistribute it. Dependencies keep their own licences (`THIRD_PARTY.md`).

## Third-party notices

See `THIRD_PARTY.md`.
