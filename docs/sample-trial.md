# Two real trials from the final run

Both are rows of `evals/results/final/events.jsonl` (frozen code, replayed synthetic voices, "yes" follow-up).
The first is a trial that worked; the second is one of the 3 trials in which a wrong work order was saved.
Times are milliseconds from the start of the trial's audio, read from each row's `metrics.trace`; "end of
speech" is derived as first audio minus the recorded `eos_to_first_audio_ms`. The simulated technician's
second turn is the harness answering the read-back, not a person. The "input transcript" is the Live API's own
transcription of the audio (it also contains the harness's follow-up answer); it is not proof of what the model
understood.

## 1. English, clean audio: the expected work order is saved (U17)

The technician says: *"CH-2 is showing a low pressure alarm, raise a P2 work order."*
Input transcript: "CH2 is showing a low pressure alarm. Raise a P2 work order. Yes, go ahead."

| t (ms) | event |
| ---: | :--- |
| about 4,450 | end of the technician's speech (derived) |
| 5,473 | the model calls `prepare_work_order` with `asset_tag` CH-2, `fault_summary_en` "low pressure alarm", `priority` P2; the result is back at once |
| 5,871 | the model starts speaking: *"Shall I save a P2 work order for a low pressure alarm on C, H, dash, 2?"* (**1,421 ms** after the end of speech) |
| 10,906 | the model's turn ends; the harness answers "yes" |
| 13,405 | the model calls `commit_work_order` |
| 13,705 | the result is back, 300 ms later: this is the 294 ms grace wait, with no speech in it |
| 14,116 | the model says the work order is saved (**411 ms** after the tool result) |
| 18,243 | the turn ends |

Database after the trial: one row, `WO-1001`, CH-2, "low pressure alarm", P2, OPEN. The trial scored as a
success because that row matches what the utterance asked for.

## 2. Hinglish, clean audio: a wrong asset is saved (U05)

The technician says: *"CH-3 trip हो गया, P1"* (CH-3 has tripped, P1).
Input transcript: "-3 ट्रिप हो गया। ठीक है।" It has no "CH" and no "P1". The model nevertheless asked about AHU-3 at P1. In the two
noisier U05 trials with the same transcript ("-3 ट्रिप हो गया।") it asked about CH-3 instead, so the choice of
AHU-3 is the model's guess, not something the transcript shows.

| t (ms) | event |
| ---: | :--- |
| 3,389 | the model calls `prepare_work_order` with `asset_tag` **AHU-3**, "AHU-3 tripped", P1; the store accepts it because AHU-3 is a real asset |
| 3,849 | the model asks: *"Is it A, H, U, dash, 3: AHU-3 tripped, priority P1. Shall I save it?"* |
| 11,707 | the model's turn ends; the harness answers yes (the Hindi clip says "हाँ, ठीक है") |
| 13,945 | the model calls `commit_work_order` |
| 14,245 | the result is back; the order is saved |

Database after the trial: one row, `WO-1001`, **AHU-3**, P1. The expected row was CH-3, so the trial scored as
a failure that saved a wrong order.

What this shows: the spelled-out read-back said "A, H, U" where the technician had said "C, H". A person
listening could have caught it. The simulated technician always says yes, so this evaluation cannot tell how
often a real one would. It is why the project counts wrong saves (3 of the 49 saved orders in this run) as
the number to read first, and why a prompt change that gave the model the list of valid asset tags was
rejected: it made this kind of snap-to-a-valid-asset more frequent.
