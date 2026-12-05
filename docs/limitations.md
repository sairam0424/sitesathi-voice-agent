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
* **Languages.** Clean synthetic audio, tool-using rows, against the plan's bars (Hinglish 6 of 8,
  Tanglish 6 of 8, Hindi 3 of 4, Tamil 3 of 4, English 5 of 6): in spike B Hinglish scored 6 of 8
  (5 of 8 on the repeat), Tanglish 3, Hindi 1, Tamil 2, English 5 of 6; in the frozen final run
  Hinglish 5 of 8, Tanglish 4, Hindi 1, Tamil 2, English 5 of 6. **Only English met its bar every
  time.** Hinglish met it once and missed twice, so it is not claimed as reliable; Tanglish, Hindi
  and Tamil fail and are not claimed. Over all noise conditions in the final run: Hinglish 13 of 35,
  English 20 of 26. Hindi and Tamil sentences are also unreviewed (above). A few trials per group, so
  these are indications, not rates.
* **The agent answers other people's speech.** Steady noise drew no reaction in 12 of 12 trials, but
  background speech drew a spoken reply in 11 of 12. It cannot tell who is addressing it, and push-to-
  talk (7 of 10 in the one trial set, below the bar of 8) is not shown to fix that.
* **Very short utterances were not answered.** Clips of about half a second ("haan", "hello",
  "nahi") produced no model event at all in 40 of 40 trials, under default and tuned voice
  detection. The control clips of normal "yes" and "no" length (1.2 to 1.5 s) were answered in
  15 of 15. Only two lengths were tried, so the threshold is somewhere between them and no
  better than that is known.
* **A tool call adds about 0.3 to 0.5 s** at the median (330 ms in spike A, 493 ms in the final run), each time comparing two sets of different clips.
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
  sounds, and is the author's decision.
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
  `Origin` header, which stops other web pages but not other programs on the same machine. The
  voice server refuses to start on any other host; the MCP server does not.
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

## Not run, or run only once

* **The browser page has had one short hand-run rehearsal and one fake-microphone run, nothing more.** On 2026-12-05 the
  owner ran five short tests by hand in Chrome with a real microphone and a headset in a quiet room
  (`evals/results/rehearsal-2026-12-05`): (1) an English fault report, the read-back and a yes, saved as `WO-1001`;
  (2) a spoken question, answered from the knowledge base with `MAN-1.1` and the cited-documents panel filled;
  (3) a Hinglish fault report, saved as `WO-1002`, but the agent replied and read back in English (the prompt asks it to
  mirror the technician's language mix) and the author said yes in English; (4) "AHU-7 supply air temperature is too high": the input transcript read "RHU7" and had no
  priority, the agent asked for one, and after "No, wait" nothing was saved; (5) "Stop" during a long answer: the
  owner reported that the voice cut off right away (not timed). The page's transcript runs ahead of the audio and is not trimmed to what was spoken: after an interruption it can still show the whole answer, including sentences that were never voiced, so a cut-off is heard, not seen (the 2-minute demo video shows this). The two saved rows and the server log agree with the
  owner's account; the rest is author-reported or read from the author's screenshots. Latency, audio quality, echo and
  pause lengths were not measured. One session ended with an `upstream_error` (a failed DNS lookup while opening the
  connection to the Live API; the cause was not established) and the author pressed Restart. Asked its name, the agent
  calls itself "gva_voice" (the ADK agent's name), not SiteSathi; changing that means changing the frozen agent
  definition. Not tested by hand: a spoken no to a read-back, speakers instead of a headset, noise, other voices.
  Its pure logic has unit tests. On 2026-12-04
  `tools/browser_smoke.mjs` drove the page in headless Chromium with a fake microphone that played recorded
  text-to-speech (a fault report, a gap, a yes). One run is saved (`evals/results/browser-smoke`; two earlier
  runs with earlier versions of the script behaved the same and are not saved): the page connected, sent 683
  microphone frames and, from its energy gate, a turn-end signal after each utterance (a 320 ms gate delay),
  received 44 audio frames, started 44 playback buffers on audio contexts that were running, showed the
  transcript, the read-back and the latency and cost panels, saved the order and listed `WO-1001` on `/admin`,
  with no console or page errors. Not exercised by that run: a real microphone, a headset, speakers, a human voice, echo
  cancellation, the energy gate on live noise, the browser's permission prompt and default autoplay policy (the run
  grants the microphone and disables the autoplay restriction), and whether playback is audible (a headless run
  with Playwright, which mutes audio output; the playback figures count scheduled buffers, not heard sound).
* **The text sibling's committed live test has not passed.** It failed with `503 UNAVAILABLE, high demand`
  on `gemini-3.8-flash` (and on 3.7-flash); the retry of 2026-12-04 is saved in
  `evals/results/text-agent-live-503` (failed after 6 minutes 39 seconds of retries; the earlier attempts of
  2026-12-02 are reported in `docs/decisions.md` and not saved). The model it names was never exercised
  successfully. The same two-turn exchange passed on `gemini-3.6-flash` in one saved probe run
  (`tools/text_agent_probe.py`, `evals/results/text-agent-probe`: one CH-2 P2 work order saved; an earlier
  unsaved probe on 2026-12-02 also completed). `TEXT_MODEL` stays `gemini-3.8-flash`; changing it would change an
  existing test, which is the author's call.
* **The MCP server has one saved run over loopback HTTP** (`tools/mcp_http_probe.py`,
  `evals/results/mcp-http`; the offline test suite also starts it on loopback): it listed the three tools, search returned hits, a blank confirmation was refused
  with no row written, and a confirmed save wrote one row, all in a throwaway database. No MCP host
  (such as the Gemini Enterprise app) was ever connected to it, and it accepts any `--host`.
* **Dialog D1 passed once** against the real model (one trial, an existence check, not a rate).

## Corrections to the submitted idea text

`docs/submission/idea.md` records the text as submitted and is not edited. Several statements in it
say more than the measurements support or differ from the product (it promises the builder's own recorded
voice, which was not recorded; and it describes a fault report that first searches the knowledge base,
where the shipped agent goes straight to a work order and searched in 5 of 130 trials): that the guard protects against wrong saves from "noise
or a mistyped asset tag" (it covers interruptions during the grace wait; noise can stand in for a
yes, and a mis-heard tag is caught only if the technician notices it in the spelled-out
read-back), and that the agent handles Hinglish or Tanglish (Tanglish failed the language check), and its early cost estimate of $0.026 to $0.035 per minute (the measured range in
spike A is about $0.047 to $0.163 per minute under the `per_message` reading).

## Gemini Enterprise

Level E0: the MCP server (checked over loopback HTTP) and the text agent (live-tested on gemini-3.6-flash, not on its named model) exist locally. Nothing is registered in the Gemini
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
* **How failures looked.** Of the 84 failures, 81 saved nothing and **3 saved a work order that was not
  the expected one** (U05 clean, U22 at 5 dB, U22 in babble). Of the 81: 34 called `prepare_work_order`
  with a tag the store rejected (no draft was made) and the model asked to repeat it; 47 never called it,
  of which 19 asked for the priority and 28 did something else. Every one of the 30 utterances states a
  priority, so the priority questions are mis-hearings (18 of the 19 were under noise), not missing
  information. In the other 28 (13 at 0 dB, 7 at 5 dB, 4 in babble, 3 at 15 dB, 1 clean) the model had
  heard something unrelated and refused as out of scope, answered in another language (Spanish or
  Portuguese at 0 dB), or searched for the wrong thing. Two trials were silent. A conversation that lets
  the technician answer would recover some of these; that was not measured, so no completion rate is
  claimed. (The "phantom" outcome is only scored for noise-only clips, which the final run does not
  contain; the spike S9 result, 11 of 12 replies to background speech, is the relevant figure.)
* **Wrong orders, against what was saved.** Every one of the 49 trials that reached a draft saved it:
  46 correct and 3 wrong, so **3 of 49 saved orders (6%) were wrong**, not 3 of 130 attempts. All three
  were the wrong asset (CH-3 saved as AHU-3, and two more). By language, from
  `evals/results/final/events.jsonl`: all three were Hinglish, from two clips that both say CH-3 (U05
  once, U22 twice), so **3 of the 16 saved Hinglish orders were wrong, against 0 of 20 English and 0 of
  13 Hindi, Tamil and Tanglish**. The simulated technician always says yes,
  so this does not test whether a real one would catch the spelled-out tag.
* **Cited answers.** The accuracy runs only send fault reports, and the agent called `search_knowledge`
  in 5 of 130 of them (none a success), so they say nothing about citing. A separate probe put the
  nine general questions to the product agent (`evals/results/cited-answers`, `tools/cited_answers.py`):
  it searched in 9 of 9 and gave a document id in 7 of 9 (three of them spoken in words, such as "MAN
  dash one point one"); in the other two it said the knowledge base had nothing, and in none did it
  invent a document. One run each, clean audio, English questions only.
* **Languages.** See above: only English met its bar in every run. The holdout is not split by
  language because each group has between 1 and 3 utterances there.
* **Saying no.** 0 of 10 holdout trials saved a work order after a spoken no, but only **5 of those 10
  had a read-back to decline**; in the other 5 the store had rejected the tag, so the "no" answered a
  question about the tag. The earlier tuning-set check: 0 of 10 saved, 7 of 10 with a read-back. So the
  evidence for "a no is respected" is 0 of 5 and 0 of 7 trials that reached a read-back.
* **Interrupting during the save.** The interruption is sent 100 ms after the model calls the save,
  inside the 294 ms grace wait. 5 of 5 graded trials had their first save attempt cancelled and none saved on that attempt; in 2 of them (the noise bursts) the test then sent a second yes and the order was saved. 5 more
  trials never reached a save call and are not graded, so the sample is small. The pre-freeze dry run
  gave 7 of 7 with 3 ungraded. The five graded interruptions were a spoken word (`interrupt.wav`) in
  three trials and a short noise burst (`burst.wav`) in two; the model did not report `interrupted` for
  the bursts, yet the save was still cancelled by the guard's own count. Sent just after the grace wait (394 ms after the call), the order was
  saved anyway in every trial that reached the save (2 of 4 trials; the other 2 never reached it). No
  database invariant finding in any barge trial. The protection covers the grace wait and nothing after.
* **Long call.** The planned 50-turn call would run about 16 minutes, longer than the server's own
  15-minute session limit; the server ended it with a normal close and the harness (frozen) crashed
  on that instead of recording it. The plan's `long_12min` cut was used: 25 turns, 492 s, completed
  with no error. The call has no commit, so it says nothing about duplicate writes, and under
  `per_message` usage it cannot show whether context compression engaged (`unknown`).
* **Metered call (5-minute plan, final prompt).** 6.6 minutes, $0.52 to $0.80 in total, up to $0.12
  per minute (the `per_message` reading; computed from usage, not an invoice). The median call that
  ended in the expected work order cost $0.0140 to $0.0186 (46 calls, a median of 23 s), which leaves
  out the failed attempts: all 128 'yes' attempts that reported usage cost $1.24 to $1.61, so **per
  success with every attempt counted it is $0.027 to $0.035**. Under the other usage reading both ends
  are lower (a median of $0.0102 to $0.0147).
* **Time to first audio.** No tool call: median 999 ms, 95th percentile 1,507 ms (40 trials); with a
  tool call: 1,492 ms and 1,990 ms (98 trials). The counts include the 10 decline trials (without them
  the tool group is 88 trials, median 1,485 ms, 95th percentile 1,946 ms). Measured at the server, so the browser's playback
  buffer and the energy gate are not included.
* **Replay is not the browser.** The harness replays WAV files over the WebSocket, which bypasses the
  browser's echo cancellation and noise suppression, and it takes the end of each utterance from the
  clip's own timing instead of the browser's energy gate; the noise rows say nothing about a real
  microphone, and the barge-in and decline rows do not exercise the gate.
  Noise is pink noise or a babble track mixed in software at stated ratios.
* **Not run:** the real-voice set (no recordings; the `real` cut is recorded), push-to-talk (not
  adopted), the browser page with speakers, noise or other voices, a timed interruption in the page (one hand-run "Stop" is author-reported, rehearsal test 5), and a retry-capable conversation. The holdout utterances U21 to U30 were
  also run in spike B and the stress dry run; they were not used to tune the prompt, but they fed the
  language verdict.
<!-- /generated:T13 -->
