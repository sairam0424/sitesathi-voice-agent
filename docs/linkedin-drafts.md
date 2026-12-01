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
