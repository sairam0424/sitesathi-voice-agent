# SiteSathi: prototype summary

*Every number below is filled in from `evals/results/` by `tools/render_submission.py`; a missing or
empty number stops the render. All data is synthetic and most voices are text-to-speech. Figures are
directional: small samples, one machine, one network.*

## Problem and user

A technician at a commercial building or plant finds a fault on a chiller, air handler or pump with
busy hands. They speak Hindi, Tamil or English mixed with equipment terms, and the knowledge they need
sits in English manuals, past tickets and runbooks. Today they stop work, look for the page, and type a
work order.

## What it does

The technician speaks a fault. The agent (Gemini Live API through Google's Agent Development Kit)
searches a small knowledge base, speaks a cited answer, prepares a work order, reads it back with the
asset tag spelled out, and saves it only after the read-back has ended and the technician's next turn
has ended. A save is cancelled if the technician speaks during its short grace wait. It runs on one
machine against a synthetic work-order database.

## Measured results

### Accuracy on the holdout set (utterances U21 to U30, never used for tuning)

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
with a babble track at 5 dB (`babble5`). The holdout holds 10 utterances across five language groups, so
no language is broken out here.

**Languages claimed.** Only Hinglish (marginally) and English passed the plan's language check on clean
synthetic audio; Tanglish, Hindi and Tamil did not and are not claimed (`docs/decisions.md`).

A failure is usually safe: the model asks the technician to repeat a tag or a priority, which this
harness cannot answer. The harmful kind is a saved work order that is not the expected one:
3 of 130 trials in this evaluation.

### Saying no

After a spoken "no" to the read-back, 0 of 10 holdout
trials saved a work order.

### Time to first audio

From the end of the technician's speech to the first audio at the server.

| turn | median | 95th percentile | trials |
| :--- | ---: | ---: | ---: |
| no tool call | 999 ms | 1507 ms | 40 |
| with a tool call | 1492 ms | 1990 ms | 98 |

### Cost per successful work order

Computed from usage metadata at list prices as of 2026-11-30, not from an invoice, under the
`per_message` reading of the usage data (the other reading would give a lower low bound):
$0.0140 to $0.0186
per successful work order, median over 46 trials, with a median call of
23.3 seconds.

### Interrupting during the save

The technician speaks 100 ms after the model calls the save, inside its grace wait.

* Cancelled: 5 of 5 graded trials. A trial is graded only if the model got as far as calling the save; 5 more trials never did and are not counted, so the sample is small.
* Saved despite the interruption: 0.
* Interruption sent just after the grace wait (reported, not graded): 0 of 4 trials cancelled. The count includes trials that never reached the save; the others saved the order anyway, which is the limit of this protection: it covers the grace wait only.

## Unit economics

Not computed: the human-cost assumptions in `docs/assumptions.yaml` have not been supplied, and this
document does not invent them.


## Gemini Enterprise level reached

ADK 2.15.1 and gemini-3.8-live on the Gemini Developer API; the MCP server and text sibling run locally; nothing is deployed to Google Cloud or registered in the Gemini Enterprise app.

## Limitations

See `docs/limitations.md`. In short: synthetic data and mostly synthetic voices; Hindi and Tamil text
not reviewed by a native reader; only the languages that passed the language check are claimed; the
read-back guard cannot understand speech; the agent answers background speech; no deployment.
