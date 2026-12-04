# Review pass 2: claims and figures

A second fresh reviewer, with no part in writing the documents, checks every claim and every
figure in the public-facing text against the code and the results files. Written before the review.

## Severity scale and stop rule

Same as `docs/review/pass-1.md`: HIGH = behaviour that breaks a critical journey, loses data, leaks
a secret or **makes a false claim**; MEDIUM = incorrect or untested behaviour in an edge case, or a
figure that cannot be traced to a results file; LOW = style or naming. The pass is finished when no
HIGH finding is open and every MEDIUM finding is fixed or listed in `docs/limitations.md`.

## Scope (full pass)

`README.md`, `docs/submission/prototype.md` (rendered from `evals/results/final*`), `docs/demo-script.md`,
`docs/linkedin-drafts.md` (posts 1 and 2), `docs/limitations.md`, `docs/architecture.md`,
`docs/gemini-enterprise-link.md`.

For each figure: find it in `evals/results/` (a summary or `events.jsonl`) and say whether it matches,
whether its sample size is stated, and whether the wording claims more than the sample supports. For
each sentence about behaviour: find the code that does it and say whether it does exactly that.
Pay particular attention to: the language claims, the safety claims about the save, the cost figures,
what is said about noise, and anything stated as verified that was not run.

## Findings

Reviewer: a fresh read-only general-purpose agent (Sonnet 5.5), given the files and the stop rule, not
my conclusions. It reported 2 HIGH, 10 MEDIUM and about 14 LOW. I re-derived the figures behind H2, M3,
M4, M5 and the tuning-noise point (M9) from `evals/results/` before changing text; each was right.
The reviewer ran no tests (it said so); the tests were run by me afterwards (see the end of this file).

### HIGH

| id | finding | disposition |
| :--- | :--- | :--- |
| H1 | README claimed Hindi and Tamil ("or a mix", which also covers Tanglish) | **Fixed.** README now says English, Hinglish with less reliability (met once in three runs), and names Tanglish, Hindi and Tamil as not claimed. |
| H2 | "0 of 10 saved after a no": only 5 of the 10 (U21, U22, U24, U29, U30) ended with a draft row; in the other 5 the store rejected the tag and the "no" answered that question. The tuning-set check had the same gap (7 of 10 had a draft) | **Fixed.** Every public text now says 0 of 5 that reached a read-back (limitations: 0 of 7 for the tuning check). Counted by me from `events.jsonl`. The renderer prints the summary's 0 of 10 together with the 5-of-10 explanation; the 5 is typed into the template, which the template's header now says. The upper bound for 0 of 5 is wide (Wilson 0.43). |

### MEDIUM

| id | finding | disposition |
| :--- | :--- | :--- |
| M1 | The "cited answer" step was never measured; the final run's fault reports did not search (5 of 130 trials called search, all failures) | **Fixed by measuring and by rewording.** `tools/cited_answers.py` ran nine questions through the product server: 9 of 9 searched, 7 of 9 spoke a document id (`evals/results/cited-answers`). The demo script now has a separate question step and states that a fault report does not search. |
| M2 | "Hinglish passed" is not borne out by the final run (5 of 8; across all conditions 13 of 35) | **Fixed.** Per-language clean table added to the submission text and limitations; the only claim is English, with Hinglish "some of the time" (5 of 8 twice, 6 of 8 once). `docs/decisions.md` language verdict updated. |
| M3 | The failure breakdown was inaccurate (rejected tags, "19 asked for a priority" were mis-hearings, out-of-scope refusals and foreign-language replies at 0 dB were not mentioned, "no phantom reply" was vacuous) | **Fixed.** Failure paragraph rewritten (mis-heard request; tags the store rejected; out-of-scope refusals and other-language replies mostly at 0 dB). The phantom sentence was removed; the background-speech figure (11 of 12, spike S9) is the relevant one. |
| M4 | "Cost per successful work order" is the cost of a successful call; spend per success is higher | **Fixed.** Renamed "Cost of a successful call"; all-in $0.027 to $0.035 per success stated in limitations and post 2; the other usage reading is stated as lower at both ends. |
| M5 | "Only 3 saved a wrong work order" used a diluted denominator | **Fixed.** 3 of the 49 saved orders (6%); the simulated technician always says yes, so the spelled read-back is untested. Computed in the template as `wrong / (right + wrong)`. |
| M6 | The browser client is described as working but never ran in a browser | **Fixed.** Stated in the README summary, the prototype text (what it does, limitations) and the demo script. |
| M7 | The text sibling on `gemini-3.8-flash` and the MCP transport over HTTP were never exercised, but listed as running | **Fixed.** Both are in limitations "Not run yet", `docs/gemini-enterprise-link.md` and the README. |
| M8 | A stale "no results yet" sentence contradicted the generated section | **Fixed.** Removed. |
| M9 | Post 2's "raised completions from 16 to 20 of 40" is inside run-to-run noise (the unchanged prompt scored 18 of 40 on the same slice in the final run, which I confirmed) | **Fixed.** Post 2 and `docs/decisions.md` now say the completions moved within noise and the 7 wrong saves is the signal. |
| M10 | Barge-in wording said more than the run shows (3 of the 5 graded trials used a spoken word, 2 a noise burst; 5 more never reached the save; the after-grace claim rests on 2 trials) | **Fixed.** Wording is "a spoken word in some trials and a noise burst in others"; post 2 states the 5 never-reached count and that the after-grace saves rest on a few trials. |

### LOW (all addressed unless noted)

* Latency counts include the decline trials, now stated; the yes-only tool figure (n=88) is in limitations.
* The literal `100 ms`, the utterance range and dB values are protocol text, now said to be so. The count under "Saying no" is the one typed-in number.
* The stale 330 ms figure now reads "330 ms in spike A, 493 ms in the final run".
* "Every figure comes from a results file" was softened (the T4 figures in `docs/decisions.md` cannot be re-derived, which the section says).
* MCP host and commit-tool differences are stated (README, limitations, `docs/gemini-enterprise-link.md`).
* The demo script's clap rehearsal now says the most likely outcome is a saved order, not a cancelled one.
* "Spelled tag" now says most, not all, read-backs spelled it (a rough text pattern found 49 to 51 of 54).
* Player flush timing, "recorded trial" (transcripts only, no audio), oracle turn-ends from clip bounds, the hand-picked noise clip (1 of 30 trials at 5 dB guessed), post 1 sample wording, holdout used in spike B, and the two grammar notes were all edited.
* **Not fixed:** none.

### Could not check (reviewer)

List prices and their 2026-11-30 date (no network); the text-sibling probe and the 50-turn crash (no saved record: both rest on my own account); anything in a browser; MCP over HTTP; the reviewer ran no tests. The reviewer also wrote two scratch scripts under `/tmp`, contrary to the instruction; no repository file was touched.

## Stop rule status

No HIGH finding is open. Every MEDIUM finding is fixed in the text. Two MEDIUM-adjacent items remain
**unverified by anyone** and are listed in `docs/limitations.md`: the browser page and the text
sibling's live test. The rewritten text was not given to a third reviewer; the checks below are mine and
mechanical (the claims checker and the tests), so a wording slip that I introduced would not be caught
by them.

## Later note (2026-12-04)

Two statements in this record were superseded after it was written: the text sibling's `gemini-3.6-flash`
probe is now saved (`evals/results/text-agent-probe`) and the MCP server now has one saved run over loopback
HTTP (`evals/results/mcp-http`). The findings above are left as they were.

The browser page also has one saved end-to-end run with a fake microphone (`evals/results/browser-smoke`); the
findings above that call it unrun predate it. A real microphone and headset are still untested.
