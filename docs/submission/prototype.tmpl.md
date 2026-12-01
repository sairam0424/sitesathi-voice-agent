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
{% for cond in ['clean', 'snr15', 'snr5', 'snr0', 'babble5'] -%}
{% set cells = m.product.cells | selectattr('set', 'equalto', 'synthetic') | selectattr('subset', 'equalto', 'holdout') | selectattr('followup', 'equalto', 'yes') | selectattr('cond', 'equalto', cond) | list -%}
{% if cells -%}
| {{ cond }} | {{ acc({'k': cells | sum(attribute='k'), 'n': cells | sum(attribute='n'), 'set': 'synthetic'}) }} |
{% endif -%}
{% endfor %}

The conditions mix text-to-speech speech with pink noise at 15, 5 and 0 dB signal to noise ratio, and
with a babble track at 5 dB (`babble5`). The holdout holds 10 utterances across five language groups, so
no language is broken out here.

**Languages claimed.** Only Hinglish (marginally) and English passed the plan's language check on clean
synthetic audio; Tanglish, Hindi and Tamil did not and are not claimed (`docs/decisions.md`).

A failure is usually safe: the model asks the technician to repeat a tag or a priority, which this
harness cannot answer. The harmful kind is a saved work order that is not the expected one:
{% set everything = m.product.cells | selectattr('followup', 'equalto', 'yes') | list -%}
{{ everything | sum(attribute='wrong') }} of {{ everything | sum(attribute='n') }} trials in this evaluation.

### Saying no

After a spoken "no" to the read-back, {{ m.product.decline.commits_after_no }} of {{ m.product.decline.n }} holdout
trials saved a work order.

### Time to first audio

From the end of the technician's speech to the first audio at the server.

| turn | median | 95th percentile | trials |
| :--- | ---: | ---: | ---: |
| no tool call | {{ m.product.latency.no_tool.p50_ms | round | int }} ms | {{ m.product.latency.no_tool.p95_ms | round | int }} ms | {{ m.product.latency.no_tool.n }} |
| with a tool call | {{ m.product.latency.tool.p50_ms | round | int }} ms | {{ m.product.latency.tool.p95_ms | round | int }} ms | {{ m.product.latency.tool.n }} |

### Cost per successful work order

Computed from usage metadata at list prices as of {{ prices_as_of }}, not from an invoice, under the
`per_message` reading of the usage data (the other reading would give a lower low bound):
${{ '%.4f' | format(m.product.cost.median_wo_cost_lo_usd) }} to ${{ '%.4f' | format(m.product.cost.median_wo_cost_hi_usd) }}
per successful work order, median over {{ m.product.cost.n }} trials, with a median call of
{{ '%.1f' | format(m.product.cost.median_call_minutes * 60) }} seconds.

### Interrupting during the save

The technician speaks {{ 100 }} ms after the model calls the save, inside its grace wait.

* Cancelled: {{ m.stress.barge.cancelled }} of {{ m.stress.barge.n_graded }} graded trials. A trial is graded only if the model got as far as calling the save; {{ m.stress.barge.no_commit_call }} more trials never did and are not counted, so the sample is small.
* Saved despite the interruption: {{ m.stress.barge.committed_despite_interrupt }}.
* Interruption sent just after the grace wait (reported, not graded): {{ m.stress.barge.after_grace.cancelled }} of {{ m.stress.barge.after_grace.n }} trials cancelled. The count includes trials that never reached the save; the others saved the order anyway, which is the limit of this protection: it covers the grace wait only.

## Unit economics

{% if a.usd_inr is not none and a.human_cost_per_min_inr.mid is not none -%}
Break-even containment (the share of calls the AI must resolve alone before it costs less than a
human), at the middle human-cost assumption: {{ '%.2f' | format(econ.hi.mid['0.5'].break_even_containment) }} using the high AI cost
bound and {{ '%.2f' | format(econ.lo.mid['0.5'].break_even_containment) }} using the low one. The human cost is an assumption supplied by
the owner, not a measurement.
{% else -%}
Not computed: the human-cost assumptions in `docs/assumptions.yaml` have not been supplied, and this
document does not invent them.
{% endif %}

## Gemini Enterprise level reached

{{ g.wording }}

## Limitations

See `docs/limitations.md`. In short: synthetic data and mostly synthetic voices; Hindi and Tamil text
not reviewed by a native reader; only the languages that passed the language check are claimed; the
read-back guard cannot understand speech; the agent answers background speech; no deployment.
