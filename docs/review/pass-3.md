# Review pass 3: the prototype submission package (2026-12-04)

Scope: the 13-slide deck, the form texts (`docs/submission/form-mapping.md`), the README opening, the posts
and the demo script. Reviewers were fresh read-only AI agents with no part in writing them. They were given the
files, the results and the code, not my conclusions. Two rounds, because the corrections from round 1 were
themselves new text.

## Round 1 (7 agents)

* Three fact-checkers (deck, form and README, posts and demo script): 46 findings, 1 HIGH.
* Three mock judges (a Google Cloud engineer, an automated first-pass evaluator, a sceptical engineer) scored the
  package 42, 43 and 44 of 90 on the four assessable criteria. Their weaknesses, most expensive first: the level
  reached is local only (10 to 11 of 25 for Gemini Enterprise capability), no business case (9 to 10 of 20), no
  demo video and no public repository yet, a low measured completion rate, code-switched speech weak.
* One release auditor: 1 blocker (the audited tree was not the committed tree; since committed), 7 warnings.
* A fresh clone of the repository: 218 tests pass and 8 fail (6 need the generated audio, 1 needs
  `core.hooksPath`, 1 needs `.env.example`). Documented in the README; no test was changed.

The HIGH finding: the deck said all six mutants were in the guard code; three of the six are. Reworded, and the
mutation check's output is now saved in `evals/results/mutation-check.txt`.

## Round 2 (4 agents, on the corrected text)

Three fact-checkers and one cross-document consistency reviewer: 52 findings, 1 HIGH, 16 MEDIUM.

The HIGH finding: the rejected prompt change raised "wrong-asset saves" from 0 to 7 of 40. Seven saved orders were
not the expected one, but only 4 had the wrong asset (2 the wrong priority, 1 a wrong fault text). Fixed in the
deck and in `docs/decisions.md`.

Other findings that changed the text: "5 of 5 cancelled" counts the first save attempt, and in 2 of the 5 trials the
test then sent a second yes and the order was saved; the 1.0 s median is the no-tool group, not the typical
work-order turn; "46 of 130" mixes clean and noisy audio; the guard counts any model speech after the draft as the
read-back and its cancel signal came from the test harness; the README said the code is public and the tag
"spelled out" without qualification; "mostly synthetic voices" should read "all evaluated voices are
text-to-speech"; the deck's what-if grid on slide 10 is assumed and now says so in the README, prototype text and
deck.

## Left as is, on purpose

* The cover tagline ("Designed to say please repeat. Not to guess a work order.") states intent; slide 8 gives the
  3 of 49 wrong saves.
* "Four checks" on slide 5 (the 120 s read-back expiry is in `docs/limitations.md`).
* The E0 wording in `tools/ge_status.py` ("run locally"): the submission text adds that the MCP server was tested in
  process only and the text agent's live test did not pass.
* `docs/submission/idea.md` is the text as submitted; its differences from the product are listed in
  `docs/limitations.md`.
* Whether to deploy to Google Cloud, the licence, and making the repository public are the owner's decisions.

## Stop rule status

No HIGH finding is open. Every MEDIUM finding is fixed or listed above. A third round on the round-2 corrections was
not run; the corrections are mechanical (rewording to match what the reviewers verified) and the claims checker, the
form-limit test and the full test suite were run after them.
