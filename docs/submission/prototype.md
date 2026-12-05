# SiteSathi: prototype summary

*Results below are filled in from `evals/results/` by `tools/render_submission.py`; a missing or empty
result stops the render. A few counts are typed in from other result files, and each names its file where it occurs: the trials that reached a read-back (`final/events.jsonl`), the second-yes trials (`final-stress/events.jsonl`), the 54 read-backs checked for a spelled tag (`final/events.jsonl`) and the earlier Hinglish runs (`spikeB/summary.json`). The protocol (noise levels, the 100 ms of the interruption test) is stated in
the text. All data is synthetic, and every evaluated voice is text-to-speech (no real-voice recordings were run). Figures are directional: small
samples, one machine, one network.*

## Problem and user

A technician at a commercial building or plant finds a fault on a chiller, air handler or pump with
busy hands. Many speak Hindi or Tamil mixed with English equipment terms, and the knowledge they need
sits in English manuals, past tickets and runbooks. Today they stop work, look for the page, and type a
work order. **The prototype handles English, and Hinglish with less reliability; Tanglish, Hindi and
Tamil did not pass its own language check** (below).

## What it does

The technician speaks a fault, or asks a question. A question is answered from a small knowledge base
with its document id spoken (measured separately: `docs/limitations.md`). A fault report becomes a draft
work order that the agent is told to read back with the asset tag spelled out (a rough text check of the 54 read-backs in `evals/results/final/events.jsonl`
found it did in most, not all), and it is saved only after the
read-back has ended and the technician's next turn has ended. A save is cancelled if the technician
speaks during its short grace wait. It runs on one machine against a synthetic work-order database, on
the Gemini Live API through Google's Agent Development Kit. The browser page ran end to end in
headless Chromium with a fake microphone playing recorded text-to-speech (one saved run: it saved the order and
listed it on `/admin`, with no console or page errors), and once by hand with the owner's real microphone and a
headset (five short tests: an English fault report saved, a spoken question answered, a Hinglish fault report saved with an English reply, "No, wait" saved nothing, "Stop" cut the voice off right away), but not with speakers, noise, other voices or a spoken no to a read-back; the evaluation replays recorded audio over the same WebSocket.

## Measured results

### Accuracy on the holdout set (utterances U21 to U30, never used to tune the prompt)

These utterances were also part of the earlier language and noise measurements (spike B), so the set is
held out from prompt tuning but not blind.

The agent is asked to raise a work order and the harness answers "yes" to the read-back once. A trial
counts as a success only if the database ends up holding the expected work order.

| condition | result |
| :--- | :--- |
| clean | 5 of 10 (95% CI 0.24 to 0.76; synthetic TTS audio, n=10) |
| snr15 | 5 of 10 (95% CI 0.24 to 0.76; synthetic TTS audio, n=10) |
| snr5 | 2 of 10 (95% CI 0.06 to 0.51; synthetic TTS audio, n=10) |
| snr0 | 1 of 10 (95% CI 0.02 to 0.40; synthetic TTS audio, n=10) |
| babble5 | 3 of 10 (95% CI 0.11 to 0.60; synthetic TTS audio, n=10) |


The conditions mix text-to-speech speech with pink noise at 15, 5 and 0 dB signal to noise ratio, and
with a babble track at 5 dB (`babble5`). The holdout holds only 10 utterances, so it is not split by
language.

### Accuracy by language, clean audio, all 30 utterances

Includes the tuning set. The plan's bar for a language to be claimed was 6 of 8 for Hinglish and
Tanglish, 3 of 4 for Hindi and Tamil, and 5 of 6 for English.

| language | result |
| :--- | :--- |
| english | 5 of 6 (synthetic TTS audio, n=6; no interval shown) |
| hinglish | 5 of 8 (95% CI 0.31 to 0.86; synthetic TTS audio, n=8) |
| tanglish | 4 of 8 (95% CI 0.22 to 0.78; synthetic TTS audio, n=8) |
| hindi | 1 of 4 (synthetic TTS audio, n=4; no interval shown) |
| tamil | 2 of 4 (synthetic TTS audio, n=4; no interval shown) |


Only English met its bar in this run. Hinglish met its bar on one earlier run (6 of 8, `evals/results/spikeB`) and missed it on
two (5 of 8 each), so it is not claimed as reliable. Tanglish, Hindi and Tamil are not claimed.

### What the failures were

Of 130 trials, 46 saved the expected work order, 3 saved a different one, and
81 saved nothing. In most of those the model had mis-heard the request: it asked the
technician to repeat a tag the store rejected or a priority it had not heard, or (mostly under noise) took the audio
for something unrelated and refused as out of scope or answered in another language. This harness cannot answer
a question, so a conversation might recover some of these; that was not measured.

The harmful kind is a saved work order that is not the expected one: **3 of the
49 work orders it saved (6%).** The harness's technician always says
"yes" to the read-back, so this does not show whether a real technician would catch a wrong tag in the
spelled-out read-back.

### Saying no

After a spoken "no", 0 of 10 holdout trials saved a work order.
**Only 5 of those 10 trials reached a read-back to decline** (counted from the trials that ended
with a draft row in `evals/results/final/events.jsonl`); in the other 5 the store had rejected the tag and the "no"
answered a question about the tag, so the honest figure is 0 of 5.

### Time to first audio

From the end of the technician's speech to the first audio at the server. The counts include the decline trials.

| turn | median | 95th percentile | trials |
| :--- | ---: | ---: | ---: |
| no tool call | 999 ms | 1507 ms | 40 |
| with a tool call | 1492 ms | 1990 ms | 98 |

### Cost of a successful call

Computed from usage metadata at list prices as of 2026-11-30, not from an invoice, under the
`per_message` reading of the usage data (the other reading would give lower figures at both ends).
The median call that ended in the expected work order cost
$0.0140 to $0.0186
(median over 46 calls of a median 23.3 seconds).
This leaves out the failed attempts; the cost per success with all attempts counted is higher and is in
`docs/limitations.md`.

### Interrupting during the save

The interruption is sent 100 ms after the model calls the save, inside its grace wait. It is a spoken word
in some trials and a short noise burst in others.

* Cancelled: 5 of 5 graded trials. A trial is graded only if the model got as far as calling the save; 5 more trials never did and are not counted, so the sample is small. The count is of the first save attempt: in 2 of the 5 trials (the noise-burst ones) the test then sent a second yes and the order was saved (typed in from `evals/results/final-stress/events.jsonl`).
* Saved despite the interruption: 0 on the first save attempt. In 2 of the 5 graded trials (the noise-burst ones) the test then sent a second yes and the order was saved; that count is read from `evals/results/final-stress/events.jsonl`, not from the summary.
* Interruption sent just after the grace wait (reported, not graded): 0 of 4 trials cancelled. The count includes trials that never reached the save; the others saved the order anyway, which is the limit of this protection: it covers the grace wait only.

## Unit economics

Not computed: the human-cost assumptions in `docs/assumptions.yaml` have not been supplied, and this
document does not invent them. The deck's slide 10 shows an illustrative what-if grid with assumed rates
(INR 85 per USD; 2, 4 and 6 minutes saved; INR 2, 4 and 8 per minute); those are not owner-supplied figures.


## Gemini Enterprise level reached

ADK 2.15.1 and gemini-3.8-live on the Gemini Developer API; the MCP server and text sibling run locally; nothing is deployed to Google Cloud or registered in the Gemini Enterprise app.

The MCP server has one saved run over loopback HTTP (no MCP host connected) and the text agent passed one live probe run on gemini-3.6-flash; the text agent's committed live test on its named model (gemini-3.8-flash) returned 503 on every attempt, the last on 2026-12-04.

## Limitations

See `docs/limitations.md`. In short: synthetic data and text-to-speech voices only; Hindi and Tamil text
not reviewed by a native reader; only English is claimed reliably; the read-back guard cannot understand
speech; the agent answers background speech; the browser page has had one short hand-run rehearsal (five tests) and one fake-microphone run and nothing more, and the text
sibling's live test on its named model has not passed; no deployment.
