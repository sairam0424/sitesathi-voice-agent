# Demo script

Drafts for the owner to record and rehearse. Nothing here has been recorded or posted. Every
figure to quote is read from `docs/submission/prototype.md`, which is rendered from the results
files; do not type a number from memory.

Ground rules for anything said aloud:

* Say "synthetic data" and "text-to-speech voices" once, early.
* Claim only what the language check supports: **English reliably**; Hinglish passed once and missed
  twice, so show it only as "works some of the time". Do not show Tanglish, Hindi or Tamil as working.
* The agent does not understand speech in the guard: say "it saves only after the read-back and
  your answer", never "it knows you said yes".
* The browser page has not been run in a browser by the author; rehearse it once with the
  headset before recording, and fall back to the recorded clips if the microphone path misbehaves.

## Video, 1 to 2 minutes

| time | what is on screen | what is said |
| :--- | :--- | :--- |
| 0:00 to 0:10 | The technician problem in one sentence, then one measured number from the rendered summary | "A technician finds a fault with busy hands. Today they stop and type." |
| 0:10 to 1:10 | Two separate steps. First ask a **question** (for example the low-pressure one) and hear the answer with its document id: in the cited-answers probe the agent searched on 9 of 9 questions and gave an id on 7. Then report a **fault** on CH-2, hear the read-back, say yes; `/admin` shows the new work order. A fault report goes straight to a work order and does not search. Include one barge-in: speak over an answer and show that playback stops. | Narrate only what is visible: "It gave the document, I reported the fault, it read it back, I said yes, one work order." |
| 1:10 to 1:30 | The measured table from `prototype.md` (accuracy by condition, time to first audio, cost per work order) | Read the numbers as printed, with their sample sizes |
| 1:30 to 2:00 | The architecture diagram, the level reached, the limits | "Runs on one machine, nothing is deployed, and it answers background speech. The limits file lists the rest." |

The noisy case: find a trial where the agent **asked the technician to repeat** at 5 dB and did not save
a wrong order (the `said` field in `evals/results/final/events.jsonl` shows what was spoken), and
record a live take of that kind of exchange; the results files hold transcripts, not audio. It is a
hand-picked example: at 5 dB most single tries fail, and one of 30 trials saved a wrong order. Do not
present noise as a success.

## Demo Day, 7 minutes

| time | part |
| :--- | :--- |
| 0:00 to 0:45 | Problem: the technician, the cost of stopping work |
| 0:45 to 2:15 | Live happy path: a question with its document id, then a fault, the read-back, yes, work order on `/admin` (English, or Hinglish if it behaves in rehearsal) |
| 2:15 to 2:45 | Barge-in: speak over the agent, show playback stop |
| 2:45 to 3:30 | The noise clip: the agent asks to repeat instead of guessing |
| 3:30 to 4:30 | The action: read-back and the save guard; state the stress result (a cancelled save is hard to show live) |
| 4:30 to 5:15 | Time to first audio and cost per work order, from `prototype.md` |
| 5:15 to 6:00 | Architecture and the level reached (E0: local only) |
| 6:00 to 6:45 | Unit economics only if the human-cost assumptions were supplied; otherwise say they were not |
| 6:45 to 7:00 | Limits: synthetic data, one reliable language, no deployment |

## Rehearsal checklist (owner)

* Headset on, quiet room; run `uv run python -m gva.server` and open `http://127.0.0.1:8765/`.
* Say a yes and clap straight after. The clap will most likely land *before* the save call starts (the
  model takes about 1.5 s to act on a yes), and the order will then be saved: that gap is described in
  `docs/limitations.md` and is not protected. To see a cancelled save the noise has to land inside the
  294 ms grace wait, which a manual clap rarely does. This is the one check the automated tests cannot
  make; report what you see rather than the outcome you expect.
* Record a fallback video of the full demo.
