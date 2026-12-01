Directional figures from small samples on one machine and one network; they are not guarantees, and a p95 over fewer than 30 trials is marked indicative.

## spike_a (evals/results/spikeA/summary.json)

| row | n | success | p50 | p95 | min | max | indicative |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| S1 | 10 | 10 | 4,237 | 4,293 | 4,223 | 4,293 | yes |
| S11 | 20 | 20 |  |  |  |  |  |
| S2 (SKIPPED: pacing) | 27 | 27 | 1,165 | 1,266 | 932 | 1,340 | yes |
| S3 | 20 | 11 | 1,497 | 1,737 | 1,355 | 1,758 | yes |
| S6 | 10 | 10 | 208 | 242 | -84.1 | 242 | yes |
| S6b | 10 | 10 | 229 | 244 | 225 | 244 | yes |
| S7.haan | 10 | 0 |  |  |  |  |  |
| S7.haan.tuned | 10 | 0 |  |  |  |  |  |
| S7.hello | 10 | 0 |  |  |  |  |  |
| S7.nahi | 10 | 0 |  |  |  |  |  |
| S8.V1 | 20 | 11 | 1,561 | 1,717 | 1,399 | 1,797 | yes |
| S8.V2 | 20 | 12 | 1,515 | 1,912 | 1,346 | 1,920 | yes |

Other figures:

* `S11`: cost_hi_usd = 0.8904, cost_lo_usd = 0.2566, cost_per_min_hi_usd = 0.1628, cost_per_min_lo_usd = 0.0469, minutes = 5.47, turns_completed = 20
* `S3`: answer_after_tool_max = 694, answer_after_tool_min = 359, answer_after_tool_n = 20, answer_after_tool_p50 = 450, answer_after_tool_p95 = 546
* `S6`: interrupted_seen = 10, to_last_audio_max = 242, to_last_audio_min = -84.1, to_last_audio_n = 10, to_last_audio_p50 = 208, to_last_audio_p95 = 242
* `S7.haan`: responds = 0
* `S7.haan.tuned`: responds = 0
* `S7.hello`: responds = 0
* `S7.nahi`: responds = 0

## spike_a (evals/results/spikeA-rerun/summary.json)

| row | n | success | p50 | p95 | min | max | indicative |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| S2 | 27 | 27 | 1,164 | 1,217 | 934 | 1,245 | yes |

Rows not run in this summary: S1, S11, S3, S6, S6b, S7.haan, S7.haan.tuned, S7.hello, S7.nahi, S8.V1, S8.V2

## spike_a (evals/results/spikeA-extra/summary.json)

| row | n | success | p50 | p95 | min | max | indicative |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| S7c.no_hi | 5 | 5 | 1,284 | 1,309 | 1,280 | 1,309 | yes |
| S7c.yes_en | 5 | 5 | 1,263 | 1,293 | 1,246 | 1,293 | yes |
| S7c.yes_hi | 5 | 5 | 1,190 | 1,395 | 1,144 | 1,395 | yes |

Rows not run in this summary: S1, S11, S2, S3, S6, S6b, S7.haan, S7.haan.tuned, S7.hello, S7.nahi, S8.V1, S8.V2

Other figures:

* `S7c.no_hi`: responds = 5
* `S7c.yes_en`: responds = 5
* `S7c.yes_hi`: responds = 5

## spike_b (evals/results/spikeB/summary.json)

| row | n | success | p50 | p95 | min | max | indicative |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| DT1 | 1 | 0 |  |  |  |  |  |
| S13.BLOCKING | 5 | 5 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | yes |
| S13.NON_BLOCKING | 5 | 5 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | yes |
| S13.unset | 5 | 5 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | yes |
| S4S5.clean | 30 | 17 | 1,503 | 1,719 | 1,356 | 1,838 | no |
| S4S5.clean.repeat (SKIPPED: pacing) | 18 | 12 | 1,485 | 1,808 | 1,422 | 1,808 | yes |
| S4S5.real (SKIPPED: no recordings of the twin utterances) | 0 | 0 |  |  |  |  |  |
| S4S5.snr5 | 30 | 7 | 1,375 | 1,689 | 867 | 1,998 | no |
| S4b | 20 | 4 | 1,180 | 1,620 | 698 | 1,716 | yes |
| S9 | 24 | 13 | -898 | 217 | -2,846 | 217 | yes |
| S9b | 10 | 7 | 1,070 | 1,401 | 928 | 1,401 | yes |
| SC | 5 | 5 | 236 | 237 | 226 | 237 | yes |

Other figures:

* `DT1`: turn_completes = 1
* `S13.BLOCKING`: tool_called = 5
* `S13.NON_BLOCKING`: tool_called = 5
* `S13.unset`: tool_called = 5
* `S4S5.clean`: silent = 0
* `S4S5.clean.repeat`: silent = 0
* `S4S5.snr5`: silent = 0
* `S4b`: silent = 0
* `S9`: phantom = 11, phantom_rate = 0.4583
* `S9b`: pass_bar = 8, silent = 0
* `SC`: late_tool_results = 5, rows_written_max = 1

## spike_b (evals/results/spikeB-dt1/summary.json)

| row | n | success | p50 | p95 | min | max | indicative |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| DT1 | 1 | 1 |  |  |  |  |  |
| S4S5.real (SKIPPED: no recordings of the twin utterances) | 0 | 0 |  |  |  |  |  |

Rows not run in this summary: S13.BLOCKING, S13.NON_BLOCKING, S13.unset, S4S5.clean, S4S5.clean.repeat, S4S5.snr5, S4b, S9, S9b, SC

Other figures:

* `DT1`: turn_completes = 2

## Not ours: external references

These are other people's figures under different conditions; do not compare them as like for like.

| source | statistic | value | unit |
| :--- | :--- | ---: | :--- |
| kwindla/aiewf-eval, https://github.com/kwindla/aiewf-eval (Sept 2026, English only, 25 conversations per row, one maintainer) | median time to first speech, Gemini 3.8 Live (regular) | 1,536 | ms |
| Artificial Analysis, https://artificialanalysis.ai/speech-to-speech | average time to first audio on a no-tool dataset | 1.18 | s |
