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

(none yet)
