# LinkedIn drafts

Drafts only. Nothing here has been posted. Every figure comes from a results file under
`evals/results/`; see `docs/spike-results.md` for the numbers with their sample sizes.

## Post 1

Building a voice co-pilot for maintenance technicians on the Gemini Live API for #BuildwithGemini, with Google Cloud, YourStory and Hack2skill.

The problem: a technician finds a fault on a chiller or a pump with busy hands, speaks Hindi, Tamil or English mixed with equipment terms, and then has to stop work to find a manual page and type a work order.

What I measured first (synthetic voices, one laptop, small samples, so directional):

- End of speech to first audio, no tool: median 1.16 s, 95th percentile 1.22 s (27 trials: 9 questions, 3 times each).
- With a tool call: median 1.50 s (20 trials).
- Interrupting the agent: it noticed in 10 of 10 trials, and the old answer stopped about 0.2 s later (measured at the server).
- The surprise: in 60 tool-using trials (20 distinct utterances), 26 failed, and every failure was a mis-heard asset tag ("AHU-3" heard as "AHU-13", "PMP-2" as "Mines-2"). In all but one of them the tool call, priority and fault summary were right.

So the question is no longer "can it understand?". It is "how do you make a wrong tag impossible to save?". Next: a read-back the technician has to confirm, and a save that cancels if they speak over it.

All data is synthetic.

## Post 2

Final evaluation of my Gemini Live voice co-pilot for maintenance technicians, on frozen code, for #BuildwithGemini with Google Cloud, YourStory and Hack2skill. Synthetic voices, one laptop, small samples: directional.

Does it finish in one go? Not often. On 10 held-out requests: 5 completed on clean audio, 2 at 5 dB noise.

How it fails matters more. Of 130 attempts, 84 did not complete and 81 of those saved nothing, mostly because the agent mis-heard and asked me to repeat. Of the 49 work orders it did save, 3 were for the wrong asset (6%). My simulated technician always says yes, so a real one reading the spelled-out tag might catch those.

Safety checks, all small samples:
- After a spoken "no": 0 of 5 saved (5 more attempts never reached a read-back).
- Interrupting during the save: 5 of 5 cancelled inside the grace window (2 were noise bursts; 5 more attempts never reached the save). Just after the window, the 2 that got that far saved.
- Time to first audio: median about 1.0 s without a tool, 1.5 s with one.
- Cost: $0.014 to $0.019 for a call that ended in the right order, $0.027 to $0.035 per success once failed attempts are counted.

Languages: only English met my bar every time. Hinglish met it once and missed twice. Tanglish, Hindi and Tamil failed, so I am not claiming them.

One change I threw out: giving the agent the list of valid asset tags. Completions stayed within noise (16, 18, 20 of 40), but wrong work orders went from 0 or 1 to 7.

Synthetic data only.
