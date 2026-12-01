# Limitations and what is not claimed

This file states what the project does not do and what its numbers do not show. Every figure
elsewhere is directional: small samples, one machine, one network, synthetic data.

## Data and audio

* **Synthetic data only.** The work orders, assets and the twelve knowledge documents are
  invented. No employer or client data is used.
* **Synthetic voices.** Most test audio is text-to-speech from macOS voices (`say`), not human
  speech. Real-voice results exist only if the twelve twin utterances were recorded; a result
  labelled "real" says so, and one labelled "synthetic" says that too.
* **Hindi and Tamil sentences are not reviewed by a native reader.** They were written by the
  coding agent. `docs/language-review.yaml` records `reviewed_by: NONE`. A "pass" for those
  languages means the model handled this text, not that the text is natural.
* **Noise is mixed in software** (pink or brown noise and a babble track at stated signal to
  noise ratios), not recorded on a plant floor.

## What the first measurements show, and how far they go

* **Asset tags are the weak point.** The tool-using trials of spike A (60 trials on clean
  synthetic audio, which are 20 distinct utterances: one row repeats U01 to U10 twice and another
  runs U01 to U20 once per language variant) had 26 failures, coming from 10 distinct utterances.
  Every one of the 26 had a wrong asset tag ("AHU-3" heard as "AHU-13", "PMP-2" as "Mines-2"). In
  25 of them the tool, priority and fault summary were right; in one the summary was too vague to
  match ("Fault reported"). The scorer's `args_ok` checks only the tag and the priority, so that
  one is visible in the data but not in that column.
* **Languages.** On clean synthetic audio the tool-using rows scored Hinglish 6 of 8 (5 of 8 on a
  repeat), Tanglish 3 of 8, Hindi 1 of 4, Tamil 2 of 4 and English 5 of 6. By the plan's thresholds
  only Hinglish (marginal, on the higher of two runs) and English pass; Tanglish, Hindi and Tamil
  fail and are not claimed. Hindi and Tamil sentences are also unreviewed (above). At 5 dB noise
  only English held (5 of 6; Hinglish 2 of 8, the rest 0 of 4 or 0 of 8). Only a few trials per
  group, so these are indications, not rates.
* **The agent answers other people's speech.** Steady noise drew no reaction in 12 of 12 trials, but
  background speech drew a spoken reply in 11 of 12. It cannot tell who is addressing it, and push-to-
  talk (7 of 10 in the one trial set, below the bar of 8) is not shown to fix that.
* **Very short utterances were not answered.** Clips of about half a second ("haan", "hello",
  "nahi") produced no model event at all in 40 of 40 trials, under default and tuned voice
  detection. The control clips of normal "yes" and "no" length (1.2 to 1.5 s) were answered in
  15 of 15. Only two lengths were tried, so the threshold is somewhere between them and no
  better than that is known.
* **A tool call adds roughly 330 ms** at the median, comparing two sets of different clips.
* **The first run of the no-tool latency row is marked `SKIPPED: pacing`** (my own test runs
  overlapped it). Its numbers are still in that file; the rerun is the one to quote.

## The read-back guard

* **What "heard" means.** The guard counts a read-back as heard when the server has received audio
  from the model and the model's turn has ended after the draft was prepared. It cannot know that
  the browser finished playing it (the browser sends no acknowledgement), and any later model
  speech counts as the read-back. **What "answered" means.** The technician's answer is the
  client's end-of-turn signal (the browser's energy gate, or the release of push-to-talk). The
  guard does not understand speech: noise, a cough or a "no" can stand in for a "yes". The
  decline test measures how often the model commits after a spoken no.
* **The cancel window is short and starts late.** A commit is cancelled if the technician speaks
  during its grace wait (294 ms). A barge-in between the technician's "yes" and the start of the
  commit call is not caught, and after a tool turn the model takes about 1.5 s to act, so that
  gap is longer than the window. The stress runs send the interruption inside the window
  themselves, so they test the mechanism, not how often a real barge-in lands in it. A stricter
  rule (refuse if any user speech started after the yes) is possible, would also refuse harmless
  sounds, and is the owner's decision.
* **A write that has started is not undone.** In the five interrupt-during-tool trials of spike B,
  the interruption was reported about 230 ms after it began and the slow write still finished and
  stored its row; the late result was delivered without closing the session.
* **A read-back older than 120 s is refused**, and the model has to read it back again; the
  guard then waits for fresh audio and a fresh answer.
* **One work order per asset per session.** A second, different fault on an asset that already has
  an open work order in the same session is refused as a duplicate and the technician is told the
  existing number. There is no way to raise a second order on that asset in that session.
* **`check_invariants` is a schema check, not evidence about interruptions.** The `UNIQUE` column
  means its duplicate query cannot return a row on the real schema. That a barge-in produced no
  write is shown by the first commit result being `cancelled`, not by that check.
* **The MCP path has no read-back gate.** The caller is a language-model client that supplies the
  confirmation words, and the server cannot verify them; it only requires that they are not
  blank. **The text sibling's guard is weaker than the voice one:** any next user message counts
  as the answer.

## Platform and security

* **No authentication on the loopback routes.** The server listens on `127.0.0.1` and checks the
  `Origin` header, which stops other web pages but not other programs on the same machine. It
  refuses to start on any other host.
* **Free-tier Developer API.** Quotas, availability of the model and its preview or general
  availability label can change. No billing is enabled and nothing is deployed to Google Cloud.
* **Cost figures are computed from usage metadata at list prices, not from an invoice.** The free
  tier produces no invoice. How the model reports usage (per message or as a running total) was
  decided by a numeric rule on one 5-minute call, and the data fit neither reading cleanly. The
  overlay and the product summary use the `per_message` reading only. Under the other reading the
  low figure for that call would be about 2.4 times lower ($0.109 instead of $0.257), so the
  displayed range is not a range over both readings; both are recorded in the spike A summary.
* **ADK overhead is not measured separately.** Latency is measured from the end of the
  technician's speech to the first model audio at the server; how much of that is the model and
  how much is the framework is unknown.
* **Latency in the browser is approximate.** The browser's energy gate delays the end-of-speech
  signal by about 320 ms, and the overlay back-dates it.
* **Temporary directories.** `spawn_server` leaves a `gva-server-*` directory in `/tmp` per
  trial; they are small and can be cleared by hand.

## Not run yet

* **The browser page has never been run in a browser.** Its pure logic has unit tests; the page,
  the microphone path and the playback queue have not been exercised (no Chromium here).
* **The live dialog test (D1), the product baseline and the stress runs** have no results yet, so
  nothing in this repository claims anything about them.

## Corrections to the submitted idea text

`docs/submission/idea.md` records the text as submitted and is not edited. Two statements in it
say more than the measurements support: that the guard protects against wrong saves from "noise
or a mistyped asset tag" (it covers interruptions during the grace wait; noise can stand in for a
yes, and a mis-heard tag is caught only if the technician notices it in the spelled-out
read-back), and that the agent handles Hinglish or Tanglish (Tanglish failed the language check), and its early cost estimate of $0.026 to $0.035 per minute (the measured range in
spike A is about $0.047 to $0.163 per minute under the `per_message` reading).

## Gemini Enterprise

Level E0: the MCP server and the text agent run locally. Nothing is registered in the Gemini
Enterprise app and nothing is deployed. See `docs/gemini-enterprise-link.md`.

<!-- generated:T13 -->
## Final evaluation on frozen code (2026-12-02)

Run after the `eval-freeze` tag, from `evals/results/final` and `evals/results/final-stress`. All
synthetic text-to-speech audio; one machine and one network; small samples. The headline accuracy is
the holdout (utterances U21 to U30, never used for tuning); the all-utterance rows include the tuning set.

* **Accuracy (one yes follow-up, success read from the database).** Holdout: clean 5 of 10, 15 dB 5 of
  10, 5 dB 2 of 10, 0 dB 1 of 10, babble at 5 dB 3 of 10. All 30 utterances: clean 17 of 30, 15 dB 14
  of 30, 5 dB 8 of 30, 0 dB 4 of 30. Overall 46 of 130. The confidence intervals on n=10 are wide (see
  `docs/submission/prototype.md`); none of these is a rate.
* **How failures looked.** Of the 84 failures, 47 never reached `prepare_work_order` (19 of those
  asked the technician for the priority; the model asking is the designed behaviour, which this
  harness cannot answer), 34 prepared a work order but nothing was saved (mostly a tag the store
  rejected, which the model asked about), and **3 saved a work order that was not the expected one**
  (U05 clean, U22 at 5 dB, U22 in babble). Two trials were silent and none produced a phantom reply.
  A conversation that lets the technician answer a question would recover some failures; that was not
  measured, so no completion rate is claimed.
* **Languages.** Hinglish and English are the only claimed groups (see above); accuracy is not broken
  out by language here because each holdout language group has between 1 and 3 utterances.
* **Saying no.** 0 of 10 holdout trials saved a work order after a spoken no (n=10; the earlier
  tuning-set check was also 0 of 10).
* **Interrupting during the save.** The interruption is sent 100 ms after the model calls the save,
  inside the 294 ms grace wait. 5 of 5 graded trials were cancelled and none saved despite it; 5 more
  trials never reached a save call and are not graded, so the sample is small. The pre-freeze dry run
  gave 7 of 7 with 3 ungraded. Sent just after the grace wait (394 ms after the call), the order was
  saved anyway in every trial that reached the save (2 of 4 trials; the other 2 never reached it). No
  database invariant finding in any barge trial. The protection covers the grace wait and nothing after.
* **Long call.** The planned 50-turn call would run about 16 minutes, longer than the server's own
  15-minute session limit; the server ended it with a normal close and the harness (frozen) crashed
  on that instead of recording it. The plan's `long_12min` cut was used: 25 turns, 492 s, completed
  with no error. The call has no commit, so it says nothing about duplicate writes, and under
  `per_message` usage it cannot show whether context compression engaged (`unknown`).
* **Metered call (5-minute plan, final prompt).** 6.6 minutes, $0.52 to $0.80 in total, up to $0.12
  per minute (the `per_message` reading; computed from usage, not an invoice). Per successful work
  order the median is $0.0140 to $0.0186 over 46 trials, a median call of 23 s.
* **Time to first audio.** No tool call: median 999 ms, 95th percentile 1,507 ms (40 trials); with a
  tool call: 1,492 ms and 1,990 ms (98 trials). Measured at the server, so the browser's playback
  buffer and the energy gate are not included.
* **Replay is not the browser.** The harness replays WAV files over the WebSocket, which bypasses the
  browser's echo cancellation and noise suppression; the noise rows say nothing about a real microphone.
  Noise is pink noise or a babble track mixed in software at stated ratios.
* **Not run:** the real-voice set (no recordings; the `real` cut is recorded), push-to-talk (not
  adopted), the browser page, and a retry-capable conversation.
<!-- /generated:T13 -->
