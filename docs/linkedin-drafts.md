# LinkedIn drafts

Drafts only. Nothing here has been posted. Every figure comes from a results file under
`evals/results/`; see `docs/spike-results.md` for the numbers with their sample sizes.

## Post 1

Building a voice co-pilot for maintenance technicians on the Gemini Live API for #BuildwithGemini, with Google Cloud, YourStory and Hack2skill.

The problem: a technician finds a fault on a chiller or a pump with busy hands, speaks Hindi, Tamil or English mixed with equipment terms, and then has to stop work to find a manual page and type a work order.

What I measured first (synthetic voices, one laptop, small samples, so directional):

- End of speech to first audio, no tool: median 1.16 s, 95th percentile 1.22 s (27 trials).
- With a tool call: median 1.50 s (20 trials).
- Interrupting the agent: it noticed in 10 of 10 trials, and the old answer stopped about 0.2 s later.
- The surprise: in 60 tool-using trials (20 distinct utterances), 26 failed, and every failure was a mis-heard asset tag ("AHU-3" heard as "AHU-13", "PMP-2" as "Mines-2"). In all but one of them the tool call, priority and fault summary were right.

So the question is no longer "can it understand?". It is "how do you make a wrong tag impossible to save?". Next: a read-back the technician has to confirm, and a save that cancels if they speak over it.

All data is synthetic.

## Post 2

Final evaluation of my Gemini Live voice co-pilot for maintenance technicians, run on frozen code for #BuildwithGemini with Google Cloud, YourStory and Hack2skill. Synthetic voices, one laptop, small samples, so directional.

Does it finish the job in one go? Not often. On 10 held-out requests: 5 completed on clean audio, 2 at 5 dB noise.

How it fails matters more. Of 130 attempts, 84 did not complete, and 81 of those saved nothing. Only 3 saved a wrong work order.

Safety checks:
- After a spoken "no": 0 of 10 saved.
- Interrupting during the save: 5 of 5 cancelled inside the grace window. Just after the window the order is saved anyway; that limit is in the write-up.
- Time to first audio: median about 1.0 s without a tool, 1.5 s with one.
- About $0.014 to $0.019 per completed work order, computed from usage.

Languages: only Hinglish (marginally) and English passed my bar. Tanglish, Hindi and Tamil did not, so I am not claiming them.

One thing I tried and threw out: giving the agent the list of valid asset tags raised completions from 16 to 20 of 40, but saved a wrong work order 7 times instead of 0. A better score is not worth that.

All data is synthetic.
