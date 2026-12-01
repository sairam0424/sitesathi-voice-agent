# Decisions and probe record

Generated during T1 (2026-12-01). Each line is something that was run, not something that was assumed.

## T1 Step 2: prerequisite probes (2026-12-01)

| Check | Result |
| :--- | :--- |
| `uv --version` | uv 0.10.7 |
| Python 3.12 installed | yes: 3.12.16 (Homebrew) and 3.12.12 (uv-managed); `python3` defaults to 3.15.2 and is not used |
| `node --version` | v26.13.0 |
| Node tap reporter | `node --test --test-reporter=tap` on a one-test file prints `ok 1 - one`, `# pass 1`, `# fail 0` (so the plan's Node checks keep using those lines) |
| `gitleaks version` | 8.30.1; `gitleaks git --help` lists `--staged`, `--redact` and `--no-banner` |
| `gh --version` | gh 2.103.3 |
| ffmpeg filters | `silencedetect`, `anoisesrc`, `amix`, `volumedetect` and `volume` are present |
| `ffprobe -version` | 9.0.2 |
| brown noise | `anoisesrc=color=brown` renders a 1 s WAV |
| `say` voices | Aman (en_IN), Tara (en_IN), Vani (ta_IN) listed once; Lekha (hi_IN) and Rishi (en_IN) are each listed twice (two installed variants); the first listing is used; all five render a one-word AIFF |
| audio input devices (avfoundation) | [0] MacBook Pro Microphone, [1] Microsoft Teams Audio; the terminal needs microphone permission at first recording (T3 Step 5) |
| ports 8765 and 8766 | free (`lsof` shows no listener) |

## T1 Step 4: dependency probe (2026-12-01)

*   Resolved: `google-adk` 2.15.1, `google-genai` 2.34.0.
*   `mcp` is not pulled in by ADK. A plain `uv add mcp` resolved **mcp 2.3.0**, which breaks the three imports this plan uses: `mcp.server.fastmcp.FastMCP` was renamed `MCPServer` (`mcp.server.mcpserver`), `mcp.shared.memory.create_connected_server_and_client_session` no longer exists, and `streamablehttp_client` is now `streamable_http_client`.
*   Decision: pin `mcp<2` (resolved **mcp 1.30.0**). All three plan imports work there: `FastMCP`, `create_connected_server_and_client_session` and `streamablehttp_client`. T14 therefore uses the in-process test path. `pyproject.toml` and `uv.lock` freeze at T12, so this is settled now.
*   `Event.model_fields` names are probed in T4 Step 1.

## T1 Step 7: key probe (2026-12-01)

*   The AI Studio key in `.env` is accepted by the Gemini Developer API: `models.list()` returned 65 models. The key was never printed.
*   `models/gemini-3.8-live` **is listed** on this free-tier key. Other Live names listed: `gemini-3.8-live-extended-thinking`, `gemini-3.1-flash-live-preview`, `gemini-3.5-live-translate-preview`, `gemini-3.5-transcribe-live`. A listed model does not prove a live connection works; S1 and the T4 hello test do that.
*   Flash names seen (first 12 of an alphabetical sort): `gemini-3.5-flash`, `gemini-3.6-flash`, `gemini-3.7-flash`, `gemini-3-flash-preview`, `gemini-3.1-flash-lite`. The text-model choice (`TEXT_MODEL`, rule in T6 Step 4) is made then from the full list.
*   `google/adk-docs` current commit when first consulted: `8ea6400b7a7f`.

## T4: live seam findings (2026-12-01)

The figures in this section come from probe scripts run during T4 (kept in `/tmp`, not saved as
results files), so unlike the spike A figures below they cannot be re-derived from `evals/results/`.

*   **First real connection works.** `gemini-3.8-live` accepts the free-tier key through ADK `run_live`; the hello test streamed an English question and got audio back. A Hinglish trial (U01) logged the right work order (CH-2, P2) and scored `task_success`.
*   **ADK Event fields confirmed** against 2.15.1: `content`, `input_transcription`, `output_transcription`, `interrupted`, `turn_complete`, `usage_metadata`, `error_code`, `error_message`. ADK 2.15.1 also exposes `go_away`, `voice_activity` and `live_session_resumption_update` as Event fields, which the research notes did not expect; they are not used yet.
*   **Startup stall found and fixed.** The first live session of a process blocks the event loop for up to several seconds (a watchdog showed heavy lazy imports of `cryptography` and `joserfc` as the session opens). That delays the audio clock and inflated one first-audio figure to 2.8 s. `bridge.warm_up` now opens and closes a throwaway session at the start of every `evals.run` process. After it, four trials gave 1,544 to 1,588 ms from end of speech to first audio.
*   **Pacing limit revised from 20 ms to 100 ms.** Measured on an idle harness over 12 clips, the worst single-chunk lag per clip had median 14.8 ms and maximum 70.7 ms, so 20 ms flagged a quarter of ordinary clips and the plan's 10% skip rule would have discarded valid rows. 100 ms is above that jitter and still catches a real stall. The first trial of a process can still be flagged.
*   **Deviations from the plan's T4 interface:** `run_trial` takes an `arm_factory` (a fresh arm per attempt, needed for retries) instead of an arm; a new `evals/corpus.py` holds utterance and manifest loading; `AdkArm.start` yields once so the session exists when it returns; extra tests beyond the plan: `tests/evals/test_run_trial.py` (7), `test_activity_signals_reach_the_queue`, two `warm_up` tests. T4 therefore has 23 offline tests, not 13.
*   **Model variation is real:** the same clean U01 clip scored 1 of 4 in one batch and 4 of 4 in the next. This is what the evaluation measures; conclusions need counts, not single trials.

## Decisions so far

*   Problem statement: PS01, use case SiteSathi (user, 2026-12-01).
*   Solo entry, team name "Not Humans", repository private, git identity sairam0424 (repo-local).
*   Idea submitted by the user on 2026-12-01; the form closes Thu 3 Dec 2026 23:59 IST.

## T7 to T11b: build decisions (2026-12-01, autonomous session)

*   **Idea text.** The plan guessed four section names; the real form's fields are "What is your
    idea about", "What problem are you trying to solve", "Technology stack" and "Impact of your
    solution" (1,024 characters each). `docs/submission/idea.md` records the text exactly as the
    user submitted it and `docs/form-limits.yaml` uses the real names and limit. The claims
    checker finds none of its banned phrases in it. `tools/check_claims` also skips `.denylist`
    itself, because the list names its own terms.
*   **`.denylist` is still missing** (the owner's step), so `tools.check_synthetic` exits 2 and
    `tools.check_claims` prints `SKIPPED: no .denylist`. Neither is a pass.
*   **Knowledge corpus.** The six gold documents (one per fault type) have an empty asset family,
    so the family-restricted search can never hide them: fault types occur across families in the
    utterance set (for example low pressure on `CH-*`, high temperature on `AHU-*` and `PMP-2`).
    The six family-specific tickets and runbooks are distractors.
*   **One existing assertion was removed.** `test_every_row_has_spike_expectation` asserted
    `product_expected is None`, a placeholder this task exists to fill. The plan's T8 Step 3
    changes that behaviour, so the line was removed and `test_every_row_has_product_expectation`
    covers the field instead. No other existing test was loosened.
*   **Tool errors.** Store exceptions become a fixed, retryable error result; the detail is logged,
    never returned to the model. Upstream errors on the server likewise reach the browser as the
    fixed text "upstream error".
*   **Usage numbering.** The server numbers turns itself, and a usage event that arrives right
    after a `turn_complete` replaces the record of the turn just completed. The `usage` frame's
    token counts are that turn's record; the cost fields are session totals so far.
*   **Test infrastructure caveat.** Starlette's `TestClient` cancels the handler task when a
    WebSocket context exits without a close handshake. The handler's `finally` still closes the
    arm and the context (a test asserts it); production uvicorn does not cancel.
*   **Browser client unverified in a browser.** The pure logic has 10 node tests. The gstack
    headless browser has no Chromium installed, and installing one is a global install, so the
    page load was not exercised. The owner's headset check (T11 Step 3) is the real test. A side
    effect of trying: the browse tool added `.gstack/` to `.gitignore`.
*   **Product driver.** Clips that do not exist (babble5 outside the holdout; the real recordings
    until they are made) are reported as skipped, never substituted. The resume key includes the
    follow-up, so a decline run never collides with the accuracy run.
*   **Test-run discipline.** Running the offline suite while a metered run is in progress competes
    for the CPU and can make the paced audio sender lag. The first S2 run was flagged
    `SKIPPED: pacing` (3 of 27 trials over the 100 ms limit) for that reason and was rerun on a
    quiet machine in `evals/results/spikeA-rerun`.

## T5: Spike A findings (2026-12-01 to 2026-12-02)

All figures are directional: small samples (n shown), one machine, one network, synthetic voices
(macOS `say`). Raw trials are in `evals/results/spikeA` (the first full run), `spikeA-rerun`
(S2 again) and `spikeA-extra` (the S7 control); the table is in `docs/spike-results.md`.

*   **S1, connection:** 10 of 10 sessions got a model event; the median time to the first event
    (which includes streaming the 3 s question) is 4.2 s.
*   **S2, time to first audio without a tool (end of speech to first audio):** 27 trials (9 clips, three
    times each), p50
    1,164 ms, p95 1,217 ms, range 934 to 1,245 ms. The first S2 run was flagged `SKIPPED: pacing`
    (3 of 27 trials over the 100 ms lag limit) because my own test runs overlapped it, so it was
    rerun on a quiet machine; both runs are kept.
*   **S3, tool turns:** p50 1,497 ms (n=20), and the first audio after the tool result comes a
    median of 450 ms later. A tool call adds roughly 330 ms at the median, comparing two sets of different clips.
*   **S6, barge-in:** the model reported `interrupted` in 10 of 10 trials. The old answer's audio
    stopped a median of 208 ms after the interruption began (n=10; one value is -84 ms, meaning the
    last chunk before the cut had arrived 84 ms before the interruption started). The literal
    "last model audio" is longer because the reply to the interrupt clip is counted in it; the
    cut-off measure uses the last audio before the `interrupted` event.
*   **S6b and the commit grace:** the time from the start of speech to the `interrupted` event has
    p50 229 ms and p95 244 ms (n=10), so `COMMIT_GRACE_MS = min(800, max(250, ceil(244) + 50)) = 294`.
*   **S7, very short utterances:** clips of about half a second ("haan", "hello", "nahi") produced
    no model event at all in 40 of 40 trials, under default and tuned voice detection (the rule's
    tuned repeat was run because `haan` answered 0 of 10). The control row S7c, on the 1.2 to
    1.5 s "yes" and "no" clips, was answered in 15 of 15 trials (about 1.1 to 1.4 s). So the
    threshold lies somewhere between the two lengths tried (about 0.6 s and 1.2 s), and the audio
    path is not broken. The
    technician's "yes" is long enough; a bare "haan" is not.
*   **S8, language variants:** task success 11 of 20 for V1 and 12 of 20 for V2 on U01 to U20. The
    margin rule needs 4 more, so V1 (no language code, no extra rule) is kept.
*   **Why trials failed:** the 60 tool-using trials of S3 and S8 are 20 distinct utterances; the 26
    failures come from 10 of them. All 26 had a wrong asset tag, and in 25 the tool, priority and
    fault summary were right (in one, U20 under V2, the summary was just "Fault reported"; the
    scorer's `args_ok` checks only the tag and priority). Examples of the tag errors ("AHU-3" heard as "AHU-13", "PMP-2" as "Mines-2",
    "AHU-7" as "Luminous 7", "CH-1" as "CHM-1"). Tags spoken as letters and digits are the weak
    point of this model on this audio.
*   **S11, usage reporting:** over 20 turns the reported prompt totals alternate between tool and
    no-tool turns and are not non-decreasing; no turn's increase was within 10% of the audio
    estimate (0 of 19). By the rule `USAGE_MODE` stays `per_message`. Within each kind of turn the
    totals do grow steadily, so the data fit neither mode cleanly; both cost bounds are recorded in the spike A summary (the overlay and
    the product summary use `per_message` only, so their range is not a range over both readings),
    shown. For the 5.5-minute call: per_message gives $0.257 to $0.890 in total, about $0.047 to
    $0.163 per minute; cumulative would give $0.109 to $0.669. Computed from usage at list prices
    as of 2026-11-30, not an invoice.
*   **Text model:** `gemini-3.8-flash` is in the key's model list, so by the plan's rule
    `TEXT_MODEL = "gemini-3.8-flash"`.

## Prompt: where the asset tag is confirmed (2026-12-02, before any product baseline)

The first draft told the model to confirm an asset tag one character at a time "before you use
it". Spike A showed that a mis-heard tag is the one thing that goes wrong, so the confirmation
matters, but a model that obeys "before you use it" stops and asks a question that nobody
answers in an automated trial, and in a real call it adds a turn before every fault report. The
sentence now sits in the voice-only part of the prompt and asks the model to spell the tag inside
the read-back that the technician already answers with a yes or a no, and not to stop and ask
first. This is an authoring decision made before the first product baseline; later prompt
changes are tuning and are bounded by the plan (at most three, each kept only if the tuning
metric does not fall).
