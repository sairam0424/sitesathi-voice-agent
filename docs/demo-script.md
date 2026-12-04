# Demo script

Drafts for the owner to record and rehearse. Nothing here has been recorded or posted. Figures to quote
come from `docs/submission/prototype.md` and `docs/limitations.md` (the cited-answers result and the cost per
success counting failures are in the second); do not type a number from memory.

Ground rules for anything said aloud:

* Say "synthetic data" and "text-to-speech voices" once, early, and say that the table was measured on replayed
  synthetic audio: the live demo is a demonstration, not a measurement (about half of clean attempts complete).
* Claim only what the language check supports: English met our own bar (5 of 6 clean utterances) in all three
  runs; Hinglish met its bar once in three runs, so show it only as "works some of the time". Do not show
  Tanglish, Hindi or Tamil as working.
* The guard hears audio, not meaning: say "it saves only after the read-back and your reply, then a short wait",
  never "it knows you said yes".
* The browser page ran end to end in headless Chromium with a fake microphone (`evals/results/browser-smoke`)
  and once by hand with a real microphone and headset: an English fault report to a saved order, a spoken
  question, a Hinglish fault report (saved, but answered in English), "No, wait" (nothing saved) and "Stop" during a
  long answer (the voice cut off right away) (`evals/results/rehearsal-2026-12-05`). Not yet by hand: a spoken no to a
  read-back, speakers or noise. One rehearsal session ended with an `upstream_error` (a failed DNS lookup): keep the
  session short, check the network, press Restart before recording so the cost panel starts small, avoid asking
  the agent its name (it says "gva_voice"), and use the fallback video if the microphone path misbehaves.

## Lines to try first

These are the project's own test lines. In the final run (replayed text-to-speech voices, "yes" follow-up only) they
completed in 3 or more of 4 conditions (U21 had a fifth, babble, trial), so they are the likeliest to work for
you; they were chosen from this run's own outcomes and are not shown to be better than other lines. That is why they are suggested, not because they
represent typical performance (overall 46 of 130 attempts finished), and a live human voice may behave
differently: rehearse before relying on any of them.

| language | line to say | completed in the final run (all noise conditions) |
| :--- | :--- | :--- |
| English | "CH-2 is showing a low pressure alarm, raise a P2 work order" (U17) | 4 of 4 |
| English | "PMP-2 has a grinding noise, priority P3, no wait, make it P2" (U19; includes a correction) | 3 of 4 |
| English | "AHU-7 supply air temperature is 14 degrees above setpoint, log it as P1" (U18) | 3 of 4 |
| Hinglish | "CH-2 का low pressure alarm आ रहा है, priority P2 में work order बना दो" (U01) | 3 of 4 |
| Hinglish | "AHU-3 की fan belt से अजीब आवाज़ आ रही है, P3 में दर्ज करो" (U21) | 4 of 5 |

Lines that never completed in the final run, so avoid them on camera: "PMP-2 में vibration आ रही है,
reading 7.5 mm per second है, priority P2" (U03, 0 of 4), "CH-3 trip हो गया, P1" (U05, 0 of 4; in the clean trial the model chose AHU-3
and saved the wrong asset, see `docs/sample-trial.md`; the other three trials saved nothing) and "PMP-2 की vibration high है, P3, नहीं, P2 कर दो" (U23, 0 of 5).
A read-back that asks you to repeat is a normal outcome; say the tag again slowly rather than editing the take.

## What the problem statement asks the demo to show

(a) a live exchange with natural turn-taking and at least one interruption; (b) at least one exchange in
code-switched speech, ideally with noise; (c) a grounded answer; (d) a real backend action; (e) visible latency.
The video below covers all five. Keep the Latency and Cost panels in frame the whole time.

## Video, 1 to 2 minutes

| time | what is on screen | what is said |
| :--- | :--- | :--- |
| 0:00 to 0:08 | The problem in one sentence; caption "synthetic data, runs locally" | "A technician finds a fault with busy hands. Today they stop and type." |
| 0:08 to 0:35 | **Grounded question, English.** Ask the low-pressure question; the answer names a document id and that id is among the chips under Cited documents. Caption: "9 of 9 questions searched, 7 of 9 spoke an id (English, one run each)". | Narrate only what is visible |
| 0:35 to 1:05 | **Code-switched fault report.** Say the Hinglish line for CH-2 (for example "CH-2 ka low pressure alarm aa raha hai, priority P2 mein work order bana do"), ideally with a steady fan nearby (not babble: the agent answers background speech). Read-back, yes, then cut to `/admin` showing the new work order. Caption: "Hinglish works some of the time (5 of 8 clean, fewer in noise)". In the hand rehearsal the order was saved but the agent read it back and replied in English, so do not say it answered in Hinglish. If the take fails, keep an honest take where it asks you to repeat. | "It read it back, I said yes, one work order." |
| 1:05 to 1:20 | **Interruption.** Speak over an answer; playback stops. Caption: "interruption noticed 10 of 10, old audio stopped about 0.2 s later (measured at the model connection)". | |
| 1:20 to 1:35 | Optional, only if it works in rehearsal: after the cited answer, say something like "raise a P2 work order for AHU-7, supply air too warm" (an asset not already used in that session), so the answer and the action sit in one session. | |
| 1:35 to 2:00 | A results card with the numbers as printed: 46 of 130 attempts saved the expected order; 3 of 49 saved orders were for the wrong asset; 0 of 5 saved after a no (among trials that reached a read-back); 5 of 5 graded first save attempts cancelled when the test interrupted 100 ms after the save call (in 2 of those 5, the noise-burst ones, a second yes then saved the order); 5 more trials never reached the save; interrupting at 394 ms did not stop the save in the 2 trials that reached it; median first audio at the server 999 ms with no tool call (40 trials, mostly noisy) and 1,492 ms with a tool (98 trials); $0.014 to $0.019 per successful call (46 calls), $0.027 to $0.035 counting failed attempts (128 attempts with usage); both computed from usage at list prices, not an invoice. Then the level: local only, nothing deployed. | "Synthetic data, small samples. The limits file lists the rest." |

The noisy case: find a trial where the agent **asked the technician to repeat** at 5 dB and did not save a
wrong order (the `metrics.said` field in `evals/results/final/events.jsonl` shows what was spoken), and record a live
take of that kind of exchange; the results files hold transcripts, not audio. It is a hand-picked example: at
5 dB 8 of 30 trials completed and one saved a wrong order. Do not present noise as a success.

## Demo Day, 7 minutes

| time | part |
| :--- | :--- |
| 0:00 to 0:45 | Problem: the technician, the cost of stopping work |
| 0:45 to 2:15 | Live happy path: a question with its document id, then a fault, the read-back, yes, work order on `/admin` (English, or Hinglish if it behaves in rehearsal) |
| 2:15 to 2:45 | Interruption: speak over the agent, show playback stop |
| 2:45 to 3:30 | A noisy example, hand-picked: the agent asks to repeat instead of saving (at 5 dB 8 of 30 trials completed and 1 saved a wrong order; say so) |
| 3:30 to 4:30 | The action: read-back and the save guard. Say: "5 of 5 graded trials cancelled when the test interrupted 100 ms after the save call; 5 others never reached the save; in the 2 trials that reached the save, interrupting 394 ms later did not stop it." A cancelled save is hard to show live. |
| 4:30 to 5:15 | Time to first audio, and cost of a successful call and cost counting failures, from `prototype.md` and `limitations.md` |
| 5:15 to 6:00 | Architecture and the level reached (local only, nothing deployed) |
| 6:00 to 6:45 | Unit economics: the measured model cost per saved order, and the assumed what-if grid on the deck, labelled as assumed |
| 6:45 to 7:00 | Limits: synthetic data, English only, no deployment |

## Rehearsal checklist (owner)

* Headset on, quiet room. Seed the demo database, start the server, open the page:
  `uv run python -m gva.domain.seed --db data/demo.db --reset`, then
  `uv run python -m gva.server --host 127.0.0.1 --port 8765 --db data/demo.db`, then `http://127.0.0.1:8765/`.
* Say a yes and clap straight after. The clap will most likely land *before* the save call starts (the
  model takes about a second to act on a yes), and the order will then be saved: that gap is described in
  `docs/limitations.md` and is not protected. To see a cancelled save the noise has to land inside the
  294 ms grace wait, which a manual clap rarely does. This is one of the checks the automated tests cannot
  make (the others are the energy gate on live noise and playback through speakers); report what you see rather than the outcome you expect.
* Record a fallback video of the full demo.
