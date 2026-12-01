# gva: SiteSathi voice agent

A voice co-pilot for facility and maintenance technicians, built for the Build with Google
Gemini hackathon (problem statement 01). A technician speaks a fault in English, or in Hinglish
with less reliability (English was the only language that met the project's own language check on every run;
Hinglish met it once in three runs; Tanglish, Hindi and Tamil did not), asks
questions and hears an answer from a small knowledge base with its document id, and raises a work order that is
saved only after the model's read-back has ended and the technician's next turn has ended (the
guard cannot tell a yes from other sounds; see `docs/limitations.md`). It runs on the Gemini Live API
(`gemini-3.8-live`) through Google's Agent Development Kit, with a local FastAPI server, a
browser client and a synthetic SQLite work-order system.

Everything here is synthetic data. Keys live only in a git-ignored `.env` file. Every figure in this README, the
submission text and the drafts comes from a results file under `evals/results/` and is directional: small
samples, one machine, one network. What is not claimed is in `docs/limitations.md`.

## Prerequisites

* Python 3.12 and [uv](https://docs.astral.sh/uv/); Node for the browser tests (they were run on
  Node 26; no other version was tried).
* `ffmpeg` and macOS `say` to build the synthetic test audio.
* `gitleaks` for the commit hook.
* A Gemini Developer API key from Google AI Studio (free tier is enough; nothing here enables
  billing).

## Set-up

```bash
uv sync
git config core.hooksPath .githooks        # runs gitleaks before every commit
printf 'GEMINI_API_KEY=\n' > .env.example  # then put your own key in a git-ignored .env
```

Put the key on one line in `.env` as `GEMINI_API_KEY=<your key>`. The code never prints it and
refuses to start if a cloud-backend flag such as `GOOGLE_GENAI_USE_VERTEXAI` is set.

## Build the audio

The evaluation clips are generated, not committed.

```bash
uv run python -m tools.make_audio --utterances evals/utterances.yaml --out evals/audio --snr 15 5 0
uv run python -m tools.make_audio --check
```

Recording the twelve twin utterances in your own voice into `evals/audio/real/<id>.wav` lets the
evaluation compare synthetic and real speech; without them those rows are reported as skipped.

## Seed and start the server

```bash
uv run python -m gva.domain.seed --db data/demo.db --reset
uv run python -m gva.server --host 127.0.0.1 --port 8765 --db data/demo.db
```

Open `http://127.0.0.1:8765/` and press Start. Work orders appear at
`http://127.0.0.1:8765/admin`. A local MCP server with the same three tools runs with
`uv run python -m gva.mcp_server --db data/demo.db` on port 8766. Its save takes an extra
`confirmation_text` argument and has no read-back gate, and it accepts any `--host`, so run it on
loopback only.

## Run the checks

```bash
uv run pytest -q                                  # offline tests, no network
uv run ruff check .
node --test --test-reporter=tap web/lib.test.mjs  # browser logic
uv run python -m tools.check_claims               # wording the project does not use
uv run python -m tools.check_synthetic            # needs a .denylist of terms to keep out
uv run python -m tools.mutation_check             # do the safety tests fail when code is broken?
uv run pytest -m live -q                          # live tests; they call the model
```

## Run the evaluation

Suites call the live model and use the free-tier quota, one session at a time. Do not run the
offline tests while a suite is running: they compete for the CPU and can disturb the paced audio.

```bash
uv run python -m evals.run suite --suite spike_a --out evals/results/spikeA
uv run python -m evals.run suite --suite spike_b --out evals/results/spikeB
uv run python -m evals.run suite --suite product --subset tuning --cond clean,snr5 --out evals/results/baseline
uv run python -m evals.report --check evals/results/spikeA/summary.json --allow-pending
```

Every suite appends each trial to `events.jsonl` and rebuilds `summary.json` from it, so a
stopped run resumes where it stopped. Success is read from the trial's own database, never from
what the voice said.

## Limitations

See `docs/limitations.md`. In short: synthetic data and mostly synthetic voices; Hindi and Tamil
text not reviewed by a native reader; a read-back guard that does not understand speech; the agent
answers background speech; the browser page has never been run in a browser and the text sibling's
live test has not passed (the model it names is overloaded); no deployment or registration beyond
the developer's machine.

## Third-party notices

See `THIRD_PARTY.md`.
