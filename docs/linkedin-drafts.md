# LinkedIn drafts

Drafts only. Nothing here has been posted. Every figure comes from a results file under
`evals/results/` (a `summary.json` or `events.jsonl`); `docs/spike-results.md` and
`docs/submission/prototype.md` show the numbers with their sample sizes.

## Post 1

Building a voice co-pilot for maintenance technicians on the Gemini Live API for #BuildwithGemini, with Google Cloud, YourStory and Hack2skill.

The problem: a technician finds a fault on a chiller or a pump with busy hands, speaks Hindi, Tamil or English mixed with equipment terms, and then has to stop work to find a manual page and type a work order.

What I measured first (synthetic voices, one laptop, small samples, so directional):

- End of speech to first audio, no tool: median 1.16 s, 95th percentile 1.22 s (27 trials: 9 English questions, 3 times each).
- With a tool call: median 1.50 s (20 trials).
- Interrupting the agent: it noticed in 10 of 10 trials, and the old answer stopped about 0.2 s later (measured at the server).
- The surprise, on clean audio: in 60 tool-using trials (20 distinct utterances), 26 failed, and every failure was a mis-heard asset tag ("AHU-3" heard as "AHU-13", "PMP-2" as "Mines-2"). In all but one of them the tool call, priority and fault summary were right.

So on clean audio the question was less "can it understand?" than "how do you stop a wrong tag being saved?". Next: a read-back the technician has to confirm, and a save that cancels if they speak over it. Noise and other languages fail in other ways; the next post has the numbers.

All data is synthetic.

## Post 2

Final evaluation of my Gemini Live voice co-pilot for maintenance technicians, on frozen code, for #BuildwithGemini with Google Cloud, YourStory and Hack2skill. Replayed synthetic voices, one laptop, small samples: directional.

Does it finish in one go? Not often. Of 130 attempts (30 requests at clean, 15, 5 and 0 dB noise, plus 10 in babble), 46 saved the expected work order; 17 of 30 on clean audio.

How it fails matters more. 81 attempts saved nothing, mostly because the agent mis-heard: it asked me to repeat a tag or priority, or went off-topic in noise. Of the 49 orders it saved, 3 were for the wrong asset (6%). My simulated technician always says yes, so a real one might catch those.

Safety checks, small samples:
- After a spoken "no": 0 of 5 saved (5 more never reached a read-back).
- The test interrupted 100 ms after the save call: 5 of 5 cancelled (5 more attempts never reached the save). Interrupting later does not stop it.
- Time to first audio at the server: median 1.0 s, 1.5 s with a tool.
- Cost: $0.014 to $0.019 for a call that ended right, $0.027 to $0.035 per success counting failures.

Languages: English met my bar in every run, Hinglish once in three. Tanglish, Hindi and Tamil failed (the Hindi and Tamil sentences have no native review).

A change I threw out: giving the agent the valid asset tags. Completions stayed within noise (16, 18, 20 of 40), but wrong orders went from 0 or 1 to 7.

Synthetic data only.
