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
*   Solo entry, team name "Not Humans", repository private at the time (the prototype form needs a public repository, so it is made public before submission), git identity sairam0424 (repo-local).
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
    effect of trying: the browse tool added `.gstack/` to `.gitignore`. *Superseded 2026-12-04:* a
    Chromium build already in the Playwright cache was pointed at, and the page and `/admin` loaded without
    console errors; Start showed "Could not start audio: Not supported" (headless Chromium has no
    microphone). *Superseded later the same day:* with a fake microphone the audio path ran, see "Browser page:
    an end-to-end run with a fake microphone" below; a real microphone and headset are still untested. *Superseded 2026-12-05:* five short tests were run by hand with a real microphone and headset (see "Browser page: the headset rehearsal" below).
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

## T6: Spike B findings (2026-12-02)

All figures are directional (n shown, synthetic voices, one machine). Raw trials are in
`evals/results/spikeB`; the first DT1 trial is kept there as a record of a harness fault (below) and
the rerun is in `evals/results/spikeB-dt1`.

*   **S13, what happens during a slow tool (search behaviour):** with `BLOCKING` the model waits for the
    3 s tool, then speaks (first audio about 4.5 s after the end of the question). With `unset` and
    with `NON_BLOCKING` the event trace is `tool_call` and then a `turn_complete` about a millisecond
    later, and no `tool_result` reached the trial before it ended. Audio spoken while the tool was
    pending: a median of 0 ms in all three (n=5 each). The rule needs NON_BLOCKING to add at least
    1,000 ms, so the setting stays **`BLOCKING`**. Limit of this evidence: the trial's quiet window
    (3 s) ended about when the 3 s tool returned, so what the model does after a late result under
    `unset` or `NON_BLOCKING` was not observed. Also, `unset` behaves like `NON_BLOCKING` here, not
    like `BLOCKING`, so the setting must be explicit.
*   **SC, the user interrupts while a tool is running:** 5 of 5 trials reported `interrupted` 226 to
    237 ms after the interruption began; the slow write **still finished and stored its row** (1 row
    in each trial, matching the source's prediction), the late function response was delivered, and
    the session neither errored nor closed (the trials ran on for about 50 s). So an interruption
    cannot be relied on to stop a tool that has already started; the commit's protection is the grace
    wait before it writes.
*   **S4/S5, accuracy on the tool-using rows (log_fault stub, V1):** clean 17 of 30; 5 dB noise 7 of 30;
    no silent trials in either. Per language (clean): Hinglish 6/8, Tanglish 3/8, Hindi 1/4, Tamil
    2/4, English 5/6; at 5 dB: Hinglish 2/8, Tanglish 0/8, Hindi 0/4, Tamil 0/4, English 5/6. Failures
    are mostly the asset tag (spike A); no recordings of the twin utterances exist, so no group can be
    `inconclusive`.
*   **S4b, tuned voice detection at 5 dB:** 4 of 20 against 3 of 20 for the default on the same
    rows, and the tuned `haan` repeat answered 0 of 10, so **tuned voice detection is not adopted**.
*   **S9b, push-to-talk:** 7 of 10 on U01 to U10 (no silent trials). The bar is 8, so push-to-talk is
    **not adopted**: the demo uses automatic detection with the "no reply yet" indicator, and
    push-to-talk is documented as unproven.
*   **S9, noise and chatter (default detection):** steady noise (4 clips, 3 times each) drew no model
    reaction in 12 of 12 trials. Background speech (4 clips, 3 times each) drew a **model reply in
    11 of 12 trials**, with no tool call in any of them. The agent answers other people's speech;
    it has no way to tell who is addressing it.
*   **DT1, the read-back dialog (first run):** `prepare_fault` ran, the read-back was spoken (14 audio
    chunks) and `turn_complete` followed, so a `turn_complete` does come after the read-back audio, as
    the guard assumes. Then the follow-up "yes" was sent and the model produced nothing: the
    follow-up had only 500 ms of silence after it. That is a harness fault (fixed and tested), so this
    trial says nothing about the model's response to a yes; the rerun does.
*   **Settings adopted:** `PRODUCT_SETTINGS` stays at the defaults (no language code, default voice
    detection, `BLOCKING`); `SEARCH_TOOL_BEHAVIOR` stays `BLOCKING`.
*   **DT1 rerun with the fixed harness (`evals/results/spikeB-dt1`):** the whole dialog completed. Event
    order: `prepare_fault` call and result, the spoken read-back (20 audio chunks), `turn_complete`,
    then the follow-up "yes", then the `commit_fault` call and result (`committed`), the spoken
    confirmation, `turn_complete`. The task scored a success and the trial lasted 21.6 s. So a
    `turn_complete` does arrive between the read-back and the user's answer, as the guard assumes,
    and the model commits only after the yes (n=1; this is an existence check, not a rate).

### Language verdict (the plan's go/no-go)

Clean synthetic rows against the thresholds (Hinglish 6 of 8, Tanglish 6 of 8, Hindi 3 of 4, Tamil 3
of 4, English 5 of 6). Groups within one row of their threshold were repeated once (Hinglish,
Tamil, English); **the higher of the two runs drives the verdict, which favours passing, and the
report says so.**

| group | spike B first run | spike B repeat | final run (frozen code) | verdict |
| :--- | ---: | ---: | ---: | :--- |
| Hinglish | 6 of 8 | 5 of 8 | 5 of 8 | met once in three runs: **not claimed as reliable** |
| Tanglish | 3 of 8 | not repeated (three short) | 4 of 8 | fail |
| Hindi | 1 of 4 | not repeated (two short) | 1 of 4 | fail |
| Tamil | 2 of 4 | 2 of 4 | 2 of 4 | fail |
| English | 5 of 6 | 5 of 6 | 5 of 6 | pass |

No recordings of the twin utterances exist, so nothing can be `inconclusive`. By the rule, the groups
that fail (Tanglish, Hindi, Tamil) are dropped from the demo and from any claim in the submission
text. **The final run (frozen code, `evals/results/final`) changed the verdict for Hinglish**: it met
its bar (6 of 8) on one run of three and missed it twice, so the claim narrows to English only, with
Hinglish described as "works some of the time". At 5 dB noise only English held
(5 of 6); Hinglish fell to 2 of 8 and the rest to 0. The submitted idea text mentions Tanglish; that is
corrected in `docs/limitations.md` and must not be repeated in any later submission text. Each
language group is 4 to 8 trials of synthetic voices, so a miss of one or two trials is inside the noise
of a single run; the verdict follows the plan's rule, not a statistical test.

## Harness fault found by the first product baseline (2026-12-02)

The review (`docs/review/pass-1.md`, L2) found trials running to the 60 s hard cap after a trailing
event. The first fix made every event extend the quiet timer. The first product baseline then showed
the cost of that: each successful trial had one usage record and no final `turn_complete`, so cost per
work order ($0.0073, low equal to high) and trial durations were understated. The cause is that this
API sends `turn_complete` several seconds after a turn's audio burst (4.5 to 6.7 s in DT1), so a
timer that counts from the last audio chunk cuts a still-generating turn off, and a commit that came
late could have been missed in the "never committed" count too.

Fix: audio, tool calls and interruptions disarm the timer until that turn's `turn_complete`; usage
reports, late tool results and transcripts do not (a regression test with a slow second turn fails
before the change). The flawed run is kept, unedited, in
`evals/results/baseline-superseded-early-cutoff` and **must not be quoted**; its task-success count
(17 of 40) came from the database and may be affected only through cut-off commits. The baseline was
rerun in `evals/results/baseline`.

## Prompt tuning: iteration 1 rejected (2026-12-02)

The corrected baseline (`evals/results/baseline`, tuning set, clean and 5 dB, one yes follow-up) scored
`k_total` 16 of 40, with no wrong work order saved. Its 24 failures were half "the model asked the
technician to repeat or supply something" (no `prepare_work_order` call: an unheard priority, or a
rejected tag it asked about) and half a mis-heard tag that the store rejected as unknown. Probing
four of them with transcripts showed the model behaving as designed each time; the one-follow-up
harness has no way to answer a question, so these count as failures although a conversation could
recover from them. How often a retry would succeed was not measured, and no figure is claimed for it.

Iteration 1 added the site's asset list to the prompt (the plan's rule: one clause aimed at the
largest failure category, a wrong or missing asset tag). `k_total` rose to 20 (`evals/results/tune-1`),
which meets the plan's keep rule. But saved work orders that were not the expected one rose from **0
of 40 to 7 of 40** (4 with the wrong asset, 2 with the wrong priority, 1 with a wrong fault text): the
model snapped mis-heard tags onto valid ones (U05 "CH-3" saved as AHU-3, U10 "AHU-3" as CH-1, U13
"PMP-2" as CH-2), right about a third of the time and wrong about two thirds, and the
simulated technician always answers yes, so the harness cannot show whether a real one would catch
the wrong spelled tag. A change that turns a safe "please repeat" into a wrong commit optimises a hit
rate against the property this project exists to protect.

**Decision (mine, to be overruled if the owner disagrees):** the clause is reverted. I added a second
criterion to the plan's keep rule: success must not rise at the cost of more wrong-asset commits. Product
cells now carry a `wrong` count (a failure that saved a row; a failure that wrote nothing is safe and
not counted). Tuning stops after one iteration; the final prompt is the baseline prompt. The honest
description of the product is therefore: when it mis-hears a tag it usually asks, and when it commits
the read-back is the only safeguard, and that safeguard is not measured by the harness.

## Text sibling: what was verified (2026-12-02)

The committed live test (`tests/live_api/test_text_agent.py`, `gemini-3.8-flash`) failed with `503 UNAVAILABLE,
high demand` on every attempt (four, spread over about four hours), and so did `gemini-3.7-flash`;
`gemini-2.5-flash` is no longer available to new users. A throwaway probe of the same code path
(`build_text_agent` and `run_text_turn`) against `gemini-3.6-flash` completed the whole exchange: a
draft was prepared and read back, "yes" saved `WO-1001` for CH-2 at P2, one row in the database. So the
code, the prompt, the three tools and the guard work together over text; **`gemini-3.8-flash` itself was
never exercised successfully**, and the live test is unverified. `TEXT_MODEL` stays `gemini-3.8-flash` by
the plan's rule (the highest listed flash model); switching it to `gemini-3.6-flash` is a one-line change plus the model name pinned in `tests/gva/test_mcp_server.py` line 129
that the owner can make if the overload persists.

## Final evaluation: what the numbers do and do not show (2026-12-02)

Written after review pass 2, so the wording in the submission text matches it.

* **Decline.** 0 of 10 holdout trials saved an order after a spoken "no", but only 5 of the 10 had a
  read-back to decline (the others never prepared a draft); in the earlier tuning check it was 0 of 7.
  The figure to quote is "0 of the 5 that reached a read-back".
* **Holdout.** U21 to U30 were also used in spike B (language and noise grid) before the freeze, so the
  holdout was never prompt-tuned against but was seen once in a measurement run. It is not a blind set.
* **Wrong orders.** 3 of the 49 orders the agent saved in the final run were for the wrong asset (6%);
  81 attempts saved nothing. The first number is the safety-relevant one and its denominator is saved
  orders, not attempts.
* **Cited answers** (`tools/cited_answers.py`, `evals/results/cited-answers`): 9 of 9 questions led to a
  knowledge-base search and 7 of 9 spoke a document id. Measured separately from the fault-report
  path, which does not search.
* **Barge-in.** 5 of 5 graded trials cancelled the save inside the grace window; 3 used a spoken word
  and 2 a noise burst, and 5 more never reached the save call and are not graded. After the window the
  order is saved anyway (0 of 4 cancelled, 2 saved).
* **Tuning noise.** The 16 to 20 of 40 change in the rejected iteration is inside run-to-run noise (the
  baseline prompt scored 18 of 40 on the same slice in the final run); the 7 wrong saves (4 of them the wrong asset) against 0 or 1
  is the signal, and it is why the clause stays out.

## Text sibling and MCP server: later checks (2026-12-04)

* The committed live test on `gemini-3.8-flash` was retried and failed again with 503 after 6 minutes 39 seconds.
  `tools/text_agent_probe.py` ran the same two turns on `gemini-3.6-flash` without changing the code (it
  overrides the module constant for that process): one CH-2 P2 work order was saved, result in
  `evals/results/text-agent-probe`. One saved run (an unsaved probe on 2026-12-02 also completed), a probe, not a rate. `TEXT_MODEL` was not changed: an existing
  test asserts `gemini-3.8-flash`, and editing it needs the owner's say.
* `tools/mcp_http_probe.py` started the MCP server on a free loopback port against a throwaway database and
  drove it with the MCP SDK's streamable-HTTP client: three tools listed, search returned hits, a blank
  confirmation was refused with no row written, a confirmed save wrote one row. Result in
  `evals/results/mcp-http`. No MCP host was connected.

## Browser page: an end-to-end run with a fake microphone (2026-12-04)

`tools/browser_smoke.mjs` launched the Chromium build already in the Playwright cache (Chromium 159, Playwright
core 1.63) with `--use-fake-ui-for-media-stream`, `--use-fake-device-for-media-stream`,
`--use-file-for-fake-audio-capture=<wav>%noloop` and `--autoplay-policy=no-user-gesture-required`, with the
microphone permission granted. The page's own `getUserMedia`, audio worklet and websocket ran against the real
server and the live model. The fake microphone played one WAV once: 1.5 s of silence, the English fault report
U17, 12.5 s of silence, the "yes" clip, 14 s of silence (text-to-speech, not a human voice). The script now
records what it observes: the control frames the page sent, the audio contexts and the buffer sources the
playback queue started. The saved run (`evals/results/browser-smoke`): 683 microphone frames sent; control
frames `user_speech_start` and `user_turn_end` (320 ms offset) after each utterance, which is how the page's
energy gate showed it ran; 44 audio frames received and 44 buffer sources started on audio contexts in the
`running` state; status "commit: committed"; `WO-1001` on `/admin`; no console or page errors. Two earlier
runs with earlier versions of the script behaved the same and are not saved. The checks are in `summary.json`
and the script exits 1 if one fails. This replaces the earlier statement that the audio path was unrun. It is
still not a rehearsal with a person: no real microphone, headset, speakers, human voice or live noise, the
permission prompt and the default autoplay policy were bypassed, and Playwright mutes audio output.

## Browser page: the owner's headset rehearsal (2026-12-05)

The owner ran five short tests by hand in Chrome with a real microphone and a headset in a quiet room, in one
sitting. Saved as `evals/results/rehearsal-2026-12-05` (one run, no repeats).

1. English fault report ("CH-2 is showing a low pressure alarm, raise a P2 work order"), read-back, yes, `/admin`:
   the owner reported the correct flow; the database agrees (`WO-1001`, CH-2, "low pressure", P2, OPEN).
2. A spoken question about a chiller low pressure alarm: answered from the knowledge base ("see MAN-1.1"); the
   cited-documents panel listed `MAN-1.1`, `TKT-1001`, `TKT-1005` (search hits, not only the one spoken).
3. A Hinglish fault report: the input transcript was in Devanagari, the read-back and the reply were in English, the
   owner said yes in English, saved as `WO-1002` (CH-2, "low pressure alarm", P2). The product prompt opens with
   "LANGUAGE: mirror the technician's language mix" (`src/gva/domain/prompt.md`), so the English reply is the model
   not following that line on this turn, in line with the mixed Hinglish results of the evaluation. The stronger
   `LANGUAGE_RULE` in `src/gva/live/runconfig.py` is added only when a language code is set, and the product
   settings do not set one. The frozen code is not changed.
4. "AHU-7 supply air temperature is too high, P1": the input transcript read "RHU7 ... too high" with no priority;
   the agent asked for the priority; after "No, wait" it said it would wait; nothing was saved.
5. "Stop" during a long answer: the transcript shows "You: Stop." and "Agent: Okay."; the owner reported that the
   voice cut off right away. This is an owner report, not a measurement.

The two saved rows come from the browser's own sessions and the server log agrees. One session ended with an
`upstream_error` (a failed DNS lookup while opening the Live API connection); the owner pressed Restart and a new
session opened; the cause was not established. Asked its name, the agent says "gva_voice" (the ADK agent name).
Latency, audio quality, echo and pause lengths were not measured. Not yet done by hand: a spoken no to a read-back,
speakers, noise, other voices.

