# Demo script

Drafts for the owner to record and rehearse. Nothing here has been recorded or posted. Every
figure to quote is read from `docs/submission/prototype.md`, which is rendered from the results
files; do not type a number from memory.

Ground rules for anything said aloud:

* Say "synthetic data" and "text-to-speech voices" once, early.
* Claim only the languages that passed the language check: **Hinglish and English**. Do not
  show or mention Tanglish, Hindi or Tamil as working.
* The agent does not understand speech in the guard: say "it saves only after the read-back and
  your answer", never "it knows you said yes".
* The browser page has not been run in a browser by the author; rehearse it once with the
  headset before recording, and fall back to the recorded clips if the microphone path misbehaves.

## Video, 1 to 2 minutes

| time | what is on screen | what is said |
| :--- | :--- | :--- |
| 0:00 to 0:10 | The technician problem in one sentence, then one measured number from the rendered summary | "A technician finds a fault with busy hands. Today they stop and type." |
| 0:10 to 1:10 | Live Hinglish exchange: report a fault on CH-2, hear the cited answer, hear the read-back with the tag spelled out, say yes; `/admin` shows the new work order. Include one barge-in: speak over the answer and show that playback stops. | Narrate only what is visible: "It spelled the tag, I said yes, one work order." |
| 1:10 to 1:30 | The measured table from `prototype.md` (accuracy by condition, time to first audio, cost per work order) | Read the numbers as printed, with their sample sizes |
| 1:30 to 2:00 | The architecture diagram, the level reached, the limits | "Runs on one machine, nothing is deployed, and it answers background speech. The limits file lists the rest." |

The noisy case: use a recorded trial where the agent **asked the technician to repeat** at 5 dB and
did not save a wrong order. Pick it from `evals/results/final/events.jsonl` (the `said` field shows
what was spoken). Do not present noise as a success: at 5 dB the single-try success rate is low.

## Demo Day, 7 minutes

| time | part |
| :--- | :--- |
| 0:00 to 0:45 | Problem: the technician, the cost of stopping work |
| 0:45 to 2:15 | Live happy path in Hinglish: fault, cited answer, spelled read-back, yes, work order on `/admin` |
| 2:15 to 2:45 | Barge-in: speak over the agent, show playback stop |
| 2:45 to 3:30 | The noise clip: the agent asks to repeat instead of guessing |
| 3:30 to 4:30 | The action: read-back and the save guard; show a cancelled save (the stress result) |
| 4:30 to 5:15 | Time to first audio and cost per work order, from `prototype.md` |
| 5:15 to 6:00 | Architecture and the level reached (E0: local only) |
| 6:00 to 6:45 | Unit economics only if the human-cost assumptions were supplied; otherwise say they were not |
| 6:45 to 7:00 | Limits: synthetic data, two languages, no deployment |

## Rehearsal checklist (owner)

* Headset on, quiet room; run `uv run python -m gva.server` and open `http://127.0.0.1:8765/`.
* Say a yes and clap straight after: the status line should show `commit: cancelled` if the clap
  crossed the energy gate inside the grace wait, or no new work order on `/admin` if nothing was
  committed. This is the one check the automated tests cannot make.
* Record a fallback video of the full demo.
