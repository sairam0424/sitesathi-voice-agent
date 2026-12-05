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
{% for cond in ['clean', 'snr15', 'snr5', 'snr0', 'babble5'] -%}
{% set cells = m.product.cells | selectattr('set', 'equalto', 'synthetic') | selectattr('subset', 'equalto', 'holdout') | selectattr('followup', 'equalto', 'yes') | selectattr('cond', 'equalto', cond) | list -%}
{% if cells -%}
| {{ cond }} | {{ acc({'k': cells | sum(attribute='k'), 'n': cells | sum(attribute='n'), 'set': 'synthetic'}) }} |
{% endif -%}
{% endfor %}

The conditions mix text-to-speech speech with pink noise at 15, 5 and 0 dB signal to noise ratio, and
with a babble track at 5 dB (`babble5`). The holdout holds only 10 utterances, so it is not split by
language.

### Accuracy by language, clean audio, all 30 utterances

Includes the tuning set. The plan's bar for a language to be claimed was 6 of 8 for Hinglish and
Tanglish, 3 of 4 for Hindi and Tamil, and 5 of 6 for English.

| language | result |
| :--- | :--- |
{% for lang in ['english', 'hinglish', 'tanglish', 'hindi', 'tamil'] -%}
{% set cells = m.product.cells | selectattr('set', 'equalto', 'synthetic') | selectattr('followup', 'equalto', 'yes') | selectattr('cond', 'equalto', 'clean') | selectattr('lang', 'equalto', lang) | list -%}
| {{ lang }} | {{ acc({'k': cells | sum(attribute='k'), 'n': cells | sum(attribute='n'), 'set': 'synthetic'}) }} |
{% endfor %}

Only English met its bar in this run. Hinglish met its bar on one earlier run (6 of 8, `evals/results/spikeB`) and missed it on
two (5 of 8 each), so it is not claimed as reliable. Tanglish, Hindi and Tamil are not claimed.

### What the failures were

{% set everything = m.product.cells | selectattr('followup', 'equalto', 'yes') | list -%}
{% set tried = everything | sum(attribute='n') -%}
{% set right = everything | sum(attribute='k') -%}
{% set wrong = everything | sum(attribute='wrong') -%}
Of {{ tried }} trials, {{ right }} saved the expected work order, {{ wrong }} saved a different one, and
{{ tried - right - wrong }} saved nothing. In most of those the model had mis-heard the request: it asked the
technician to repeat a tag the store rejected or a priority it had not heard, or (mostly under noise) took the audio
for something unrelated and refused as out of scope or answered in another language. This harness cannot answer
a question, so a conversation might recover some of these; that was not measured.

The harmful kind is a saved work order that is not the expected one: **{{ wrong }} of the
{{ right + wrong }} work orders it saved ({{ '%.0f' | format(100 * wrong / (right + wrong)) }}%).** The harness's technician always says
"yes" to the read-back, so this does not show whether a real technician would catch a wrong tag in the
spelled-out read-back.

### Saying no

After a spoken "no", {{ m.product.decline.commits_after_no }} of {{ m.product.decline.n }} holdout trials saved a work order.
**Only 5 of those {{ m.product.decline.n }} trials reached a read-back to decline** (counted from the trials that ended
with a draft row in `evals/results/final/events.jsonl`); in the other 5 the store had rejected the tag and the "no"
answered a question about the tag, so the honest figure is 0 of 5.

### Time to first audio

From the end of the technician's speech to the first audio at the server. The counts include the decline trials.

| turn | median | 95th percentile | trials |
| :--- | ---: | ---: | ---: |
| no tool call | {{ m.product.latency.no_tool.p50_ms | round | int }} ms | {{ m.product.latency.no_tool.p95_ms | round | int }} ms | {{ m.product.latency.no_tool.n }} |
| with a tool call | {{ m.product.latency.tool.p50_ms | round | int }} ms | {{ m.product.latency.tool.p95_ms | round | int }} ms | {{ m.product.latency.tool.n }} |

### Cost of a successful call

Computed from usage metadata at list prices as of {{ prices_as_of }}, not from an invoice, under the
`per_message` reading of the usage data (the other reading would give lower figures at both ends).
The median call that ended in the expected work order cost
${{ '%.4f' | format(m.product.cost.median_wo_cost_lo_usd) }} to ${{ '%.4f' | format(m.product.cost.median_wo_cost_hi_usd) }}
(median over {{ m.product.cost.n }} calls of a median {{ '%.1f' | format(m.product.cost.median_call_minutes * 60) }} seconds).
This leaves out the failed attempts; the cost per success with all attempts counted is higher and is in
`docs/limitations.md`.

### Interrupting during the save

The interruption is sent 100 ms after the model calls the save, inside its grace wait. It is a spoken word
in some trials and a short noise burst in others.

* Cancelled: {{ m.stress.barge.cancelled }} of {{ m.stress.barge.n_graded }} graded trials. A trial is graded only if the model got as far as calling the save; {{ m.stress.barge.no_commit_call }} more trials never did and are not counted, so the sample is small. The count is of the first save attempt: in 2 of the 5 trials (the noise-burst ones) the test then sent a second yes and the order was saved (typed in from `evals/results/final-stress/events.jsonl`).
* Saved despite the interruption: {{ m.stress.barge.committed_despite_interrupt }} on the first save attempt. In 2 of the 5 graded trials (the noise-burst ones) the test then sent a second yes and the order was saved; that count is read from `evals/results/final-stress/events.jsonl`, not from the summary.
* Interruption sent just after the grace wait (reported, not graded): {{ m.stress.barge.after_grace.cancelled }} of {{ m.stress.barge.after_grace.n }} trials cancelled. The count includes trials that never reached the save; the others saved the order anyway, which is the limit of this protection: it covers the grace wait only.

## Unit economics

{% if a.usd_inr is not none and a.human_cost_per_min_inr.mid is not none -%}
Break-even containment (the share of calls the AI must resolve alone before it costs less than a
human), at the middle human-cost assumption: {{ '%.2f' | format(econ.hi.mid['0.5'].break_even_containment) }} using the high AI cost
bound and {{ '%.2f' | format(econ.lo.mid['0.5'].break_even_containment) }} using the low one. The human cost is an assumption supplied by
the owner, not a measurement.
{% else -%}
Not computed: the human-cost assumptions in `docs/assumptions.yaml` have not been supplied, and this
document does not invent them. The deck's slide 10 shows an illustrative what-if grid with assumed rates
(INR 85 per USD; 2, 4 and 6 minutes saved; INR 2, 4 and 8 per minute); those are not owner-supplied figures.
{% endif %}

## Gemini Enterprise level reached

{{ g.wording }}

The MCP server has one saved run over loopback HTTP (no MCP host connected) and the text agent passed one live probe run on gemini-3.6-flash; the text agent's committed live test on its named model (gemini-3.8-flash) returned 503 on every attempt, the last on 2026-12-04.

## Limitations

See `docs/limitations.md`. In short: synthetic data and text-to-speech voices only; Hindi and Tamil text
not reviewed by a native reader; only English is claimed reliably; the read-back guard cannot understand
speech; the agent answers background speech; the browser page has had one short hand-run rehearsal (five tests) and one fake-microphone run and nothing more, and the text
sibling's live test on its named model has not passed; no deployment.
