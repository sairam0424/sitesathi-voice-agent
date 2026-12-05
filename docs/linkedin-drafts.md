# LinkedIn drafts

Texts of the three posts as drafted; the posted versions may differ slightly. Every figure comes from a results file under
`evals/results/` (a `summary.json` or `events.jsonl`); `docs/spike-results.md` and
`docs/submission/prototype.md` show the numbers with their sample sizes.

## Post 1

Building a voice co-pilot for maintenance technicians on the Gemini Live API for #BuildwithGemini, with Google Cloud, YourStory and Hack2skill.

The problem, as I picture it (my assumption, not user research): a technician finds a fault on a chiller or a pump with busy hands, speaks Hindi, Tamil or English mixed with equipment terms, and then has to stop work to find a manual page and type a work order.

What I measured first (synthetic voices, one laptop, small samples, so directional):

- End of speech to first audio, no tool: median 1.16 s, 95th percentile 1.22 s (27 trials: 9 English questions, 3 times each).
- With a tool call: median 1.50 s (20 trials).
- Interrupting the agent: it noticed in 10 of 10 trials, and the old answer stopped about 0.2 s later (measured at the model connection, before any browser playback).
- The surprise, on clean audio: in 60 tool-using trials (20 distinct utterances), 26 failed, and every failure was a mis-heard asset tag ("AHU-3" heard as "AHU-13", "PMP-2" as "Mines-2"). In all but one of them the tool call, priority and fault summary were right.

So on clean audio the question was less "can it understand?" than "how do you stop a wrong tag being saved?". Next: a read-back the technician has to confirm, and a save that cancels if they speak over it. Noise and other languages fail in other ways; the next post has the numbers.

Runs locally, not in Gemini Enterprise. Code: github.com/sairam0424/sitesathi-voice-agent

All data is synthetic.

## Post 2

Final evaluation of my Gemini Live voice co-pilot for maintenance technicians, on frozen code, for #BuildwithGemini with Google Cloud, YourStory and Hack2skill. Replayed synthetic voices, one laptop, small samples.

Of 130 attempts (30 requests at clean, 15, 5 and 0 dB noise, plus 10 in babble), 46 saved the expected work order; 17 of 30 on clean audio.

How it fails matters more. 81 attempts saved nothing, mostly mis-hearings: it asked me to repeat, or went off-topic in noise. Of the 49 orders it saved, 3 were for the wrong asset (6%). My simulated technician always says yes; a real one might catch those.

Safety checks, small samples:
- After a spoken "no": 0 of 5 saved (5 more never reached a read-back).
- The test interrupted 100 ms after the save call: 5 of 5 first attempts cancelled, 2 saved on a second yes (5 more never reached the save). At 394 ms the save went through in the 2 trials that got there.
- First audio at the server: median 1.0 s with no tool call (40 trials, mostly noisy), 1.5 s with one (98).
- Cost (list prices, from usage): $0.014 to $0.019 for a call that ended right, $0.027 to $0.035 per success counting failures.

Clean audio, my own bar: English passed in all 3 runs (5 of 6); Hinglish once (6 of 8), then 5 of 8. Tanglish, Hindi, Tamil failed.

A change I threw out: giving the agent valid asset tags. Wrong orders went from 0 or 1 to 7.

Runs locally, not in Gemini Enterprise. Code: github.com/sairam0424/sitesathi-voice-agent

Synthetic data only.

## Post 3

Post 3 goes out after the prototype form has been submitted, with the two bracketed links filled in.

SiteSathi, my prototype for #BuildwithGemini with Google Cloud, YourStory and Hack2skill, is submitted.

A maintenance technician with busy hands speaks a fault or a question. It answers from a small knowledge base and, in 7 of my 9 test questions, says the document id (English, one run each), or drafts a work order, reads it back, and saves only after the technician's reply and a 294 ms wait. Built on the Gemini Live API (gemini-3.8-live) and Google ADK, in the open, with the figures traceable to the results files in the repository.

What I would want you to know before you watch: the app runs on my laptop and calls the Gemini API, with nothing deployed to Google Cloud; every test voice is synthetic; English met my clean-audio bar and Hinglish missed it in the final run (5 of 8); the app is not registered in Gemini Enterprise; and 3 of the 49 work orders it saved in my final run were for the wrong asset.

Demo video (about 2 minutes): [video link]
Code, deck and every result: [repo link]

Synthetic data only.
