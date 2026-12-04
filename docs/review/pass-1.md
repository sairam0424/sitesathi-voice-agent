# Review pass 1

A fresh reviewer, with no part in writing the code, reads the repository and reports what is
wrong. This file is written before the review so that the bar does not move afterwards.

## Severity scale

* **HIGH**: behaviour that breaks a critical user journey, loses data, leaks a secret or makes a
  false claim.
* **MEDIUM**: incorrect or untested behaviour in an edge case, or a figure that cannot be traced to
  a results file.
* **LOW**: style or naming.

The reviewer assigns severities. The coding agent reproduces each finding before accepting it,
and fixes a confirmed one test first.

## Stop rule

The pass is finished when **no HIGH finding is open** and **every MEDIUM finding is fixed or
listed in `docs/limitations.md`**. LOW findings are fixed or left, at the author's choice.

## Check list

### Commands (each run bare, from the repository root)

* `uv run pytest -q` (offline tests; 0 failed)
* `uv run ruff check .`
* `node --test --test-reporter=tap web/lib.test.mjs`
* `uv run python -m tools.check_claims`
* `uv run python -m tools.check_synthetic` (exits 2 until the owner creates `.denylist`)
* `uv run python -m tools.mutation_check`
* `uv run python -m tools.ge_status`
* `gitleaks git --redact --no-banner`

### Critical user journeys

### CUJ 1: Cited answer and work order
*   **Given**: the local server runs on `127.0.0.1:8765`, the seeded database holds 8 assets and 12 synthetic English documents, and a technician wearing a headset in a quiet room (about 40 dB background, INFERENCE) uses Chrome on macOS.
*   **When**: they say, in Hinglish, that chiller CH-2 shows a low-pressure alarm.
*   **Then**: the voice agent calls `search_knowledge` with an English query, speaks the top answer and its document id, calls `prepare_work_order`, reads back asset, fault and priority, and asks for a yes. After a yes it calls `commit_work_order`. `/admin` shows one new work order with a `WO-` number. The overlay shows the last latency, the p50 and p95 latency, and a running cost.
*   **Verified by**: T10 live dialog D1; T11 Step 3.

### CUJ 2: Barge-in during the answer
*   **Given**: the voice agent is speaking its answer.
*   **When**: the technician speaks.
*   **Then**: the Gemini service sends `interrupted`, the browser stops all scheduled audio, and the voice agent handles the new input. The interrupted turn creates no work order.
*   **Verified by**: T11 `test_interrupted_message_flushes_player`; S6 (interrupt seen); T13 barge-in trials (the first commit result of each graded trial is `cancelled` and `check_invariants` returns an empty list).

### CUJ 3: Barge-in during commit
*   **Given**: a draft exists, the read-back was heard, and the technician said yes.
*   **When**: the technician speaks, or a noise burst crosses the browser's energy gate, between the start of the commit call and the end of its grace.
*   **Then**: the commit returns `cancelled` and writes nothing; the voice agent reads the draft back again and asks for a fresh yes. A barge-in that arrives after the write leaves the write in place and the voice agent reports it on the next turn. The database holds at most one work order per draft id. The guarantee covers the grace window only; how large a share of real barge-ins falls inside it is measured by S6b and T13.
*   **Verified by**: T9 `test_commit_cancelled_when_epoch_changes_during_grace`; T13 barge-in trials, where the harness sends the `user_speech_start` signal itself (the browser energy gate is checked by hand in T11 Step 3).

### CUJ 4: Noise
*   **Given**: a recorded request mixed with pink noise at 5 dB SNR, and one mixed with babble at 5 dB.
*   **When**: each is replayed over the WebSocket (the replay bypasses the browser's echo cancellation and noise suppression).
*   **Then**: the voice agent either completes the task or asks for a repeat; the evaluation counts silent and phantom turns. Push-to-talk is the live fallback. No general noise-tolerance claim is made.
*   **Verified by**: S4/S5, S9, S9b; T13.

### CUJ 5: Shared tools through the MCP server and the text sibling
*   **Given**: level E0.
*   **When**: a text prompt goes to the text sibling, or an MCP client calls the local MCP server.
*   **Then**: the same three tool functions run over the same database. A draft cannot be committed unless it was confirmed; voice and text confirm through the interruption-and-read-back guard (a read-back was heard, then a user turn followed); MCP confirms through a required `confirmation_text` argument that the server cannot verify, which is a weaker confirmation than voice. The limitations list states these limits and that nothing is registered in the Gemini Enterprise app.
*   **Verified by**: T14 tests.

### CUJ 6: A spoken no
*   **Given**: a read-back was heard.
*   **When**: the technician says no ("nahi", "illai") or a correction.
*   **Then**: no work order is created and the voice agent offers to change the draft. The guard cannot read the technician's words, so this depends on the voice agent; the decline test measures commits made after a no.
*   **Verified by**: T12 and T13 decline trials (pass bar: zero commits after a no; a failure is reported, not worked around).

### CUJ 7: Upstream failure
*   **Given**: a session is running.
*   **When**: the Gemini service closes the connection or errors, or the microphone is denied.
*   **Then**: the local server sends an `error` frame and closes; the browser shows the message and a Start button; there is no automatic retry. The voice agent never claims an action without a tool result.
*   **Verified by**: T10 `test_upstream_error_forwarded_as_error_frame`.

### CUJ 8: The numbers can be re-measured
*   **Given**: a macOS machine with ffmpeg and the `say` voices, a key in `.env`, the repository cloned, and (for the real-voice set only) the user's own recordings.
*   **When**: the user runs the audio build command (T3) then the commands in the T13 table (about 2 to 3 hours in all; `--resume` continues after an interruption).
*   **Then**: `evals/results/final/summary.json` and `evals/results/final-stress/summary.json` are written and `tools/render_submission.py` fills every number in `docs/submission/prototype.md` from them or exits non-zero (numbers in the README, demo script and drafts are copied from that file and checked by the T17 reviewer). Model and network variance mean a re-run measures again; it does not reproduce earlier values, and the real-voice rows can be re-measured only by the user.
*   **Verified by**: T13, T15, T17 checks.

### Claims in `docs/limitations.md`

Read each statement in `docs/limitations.md`, `README.md` and `docs/architecture.md` and check it
against the code and against `evals/results/`. A figure that does not trace to a results file, or
a sentence that says more than the code does, is a finding.

## Findings

Reviewer: a fresh general-purpose agent with no part in writing the code, read-only, given the
repository path and this file only. 1 HIGH, 9 MEDIUM, 7 LOW. The coding agent reproduced each
finding before accepting it; a finding that changed code was fixed test first (the test failed
before the change).

| id | severity | finding | reproduced | disposition |
| :--- | :--- | :--- | :--- | :--- |
| H1 | HIGH | "right tool, priority and summary in every failed trial" is false for one of 26 (U20 under V2: summary "Fault reported"); the 26 come from 10 distinct utterances | yes, in `spikeA/events.jsonl` | corrected in `limitations.md`, `decisions.md` and the post draft |
| M1 | MEDIUM | after the 120 s read-back limit the guard never recovers | yes, by a failing test | fixed in `guard.py`; test added |
| M2 | MEDIUM | "heard in full" and "a yes was said" are not what the guard measures | yes, by reading | wording corrected in README, architecture, guard docstring; `limitations.md` says what heard and answered mean |
| M3 | MEDIUM | a barge-in between the yes and the start of the commit call is not caught; docs say it is measured | yes, by reading | not changed (the plan covers the grace window only); listed in `limitations.md` with the stricter option left to the owner |
| M4 | MEDIUM | a failed session setup leaks its slot | yes, by a failing test | fixed in `server.py`; test added |
| M5 | MEDIUM | `docs/spike-results.md` does not exist; some figures have no results file; results untracked | yes | probe figures labelled as such in `decisions.md`; the report is rendered and the results committed with the Spike B docs |
| M6 | MEDIUM | the cost range shown is `per_message` only, though docs say both bounds are shown | yes | `limitations.md` and `decisions.md` now say so, with the other reading's low figure |
| M7 | MEDIUM | submitted idea text overstates the guard and understates cost | yes | erratum in `limitations.md`; the submitted record is not edited |
| M8 | MEDIUM | a second fault on the same asset in one session is refused as a duplicate | yes | as designed; listed in `limitations.md` |
| M9 | MEDIUM | `check_invariants` cannot fire on the real schema and is cited as evidence about interruptions | yes | docstring and `limitations.md` corrected; the evidence is the first commit result |
| L1 | LOW | inferences from thin data (two lengths, different clips, 27 trials are 9 clips) | yes | wording hedged in `decisions.md` and `limitations.md` |
| L2 | LOW (high impact) | trials ran to the 60 s cap after a trailing event or an unanswered follow-up | yes: 5 of 5 SC trials and DT1 ran 60.0 s | fixed in `trial.py`; two tests added; this would have inflated product durations and cost |
| L3 | LOW | stale 20 ms docstring, vacuous prompt assertion, "Hello" stub, placeholder description | yes | all fixed |
| L4 | LOW | the text sibling's guard is weaker than the voice one | yes | stated in `limitations.md`, `gemini-enterprise-link.md` and the module docstring |
| L5 | LOW | `load_dotenv()` searches parent directories | yes | fixed: reads only the repository's `.env`; test added |
| L6 | LOW | a crashed relay ends as a normal close; cancelling the handler leaves relays; any `--host` accepted | yes | all three fixed; tests added |
| L7 | LOW | browser notice never hidden, late `onclose` resets the new session; temp directories left | yes | browser fixed (not testable without a browser); temp directories listed in `limitations.md` |

Also accepted: `limitations.md` now says the browser page and the live dialog D1 have not been run.

### Status against the stop rule

No HIGH finding is open. Every MEDIUM finding is fixed or listed in `docs/limitations.md`. LOW
findings are fixed except the temporary directories, which are listed.

### What the reviewer could not check

It did not run any tests, evaluation or node (instructed, because a metered run was in progress),
did not read audio files or `.env`, and saw no results for D1, the product baseline or the stress
runs. Those verifications are unreviewed.

## Later note (2026-12-04)

The statement above that the browser page had not been run is superseded for the fake-microphone case: see
`evals/results/browser-smoke` and `docs/review/pass-3.md`. A real microphone and headset are still untested.
