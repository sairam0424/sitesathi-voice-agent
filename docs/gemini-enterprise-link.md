# Gemini Enterprise link: what exists and what does not

Level reached: **E0**. Nothing in this project is deployed to Google Cloud or registered in the
Gemini Enterprise app.

## What exists

* `src/gva/mcp_server.py`: the same three tools by name as the voice agent, served over StreamableHTTP on
  `127.0.0.1:8766` (the commit tool differs: see below).
* `src/gva/text_agent.py`: a text version of the agent (`gemini-3.8-flash`) with the same prompt
  minus its voice-only rules, the same three tools and the same guard object, fed text turns (any next message counts as the answer, which is weaker than voice).

Both run on the developer's machine against the synthetic database. Their verification status:

* The MCP server is tested in process (`tests/gva/test_mcp_server.py`) and has one saved run over loopback
  HTTP (`tools/mcp_http_probe.py`, result in `evals/results/mcp-http`). No MCP host was connected to it.
  Its commit tool takes an extra
  `confirmation_text` argument and has **no read-back guard**; it accepts any `--host`, so run it on
  loopback only. It is not the same safety surface as the voice agent's tools.
* The text sibling completed a full exchange on `gemini-3.6-flash` in one saved probe run
  (`evals/results/text-agent-probe`). The committed live test on `gemini-3.8-flash` failed with 503 on every
  attempt, including a retry on 2026-12-04, so that model was never exercised successfully
  (`docs/decisions.md`, "Text sibling: what was verified").

## What is not done

* Registration of the MCP server or the text agent in the Gemini Enterprise app.
* A deployment on Agent Runtime or Cloud Run.
* Model Armor, Agent Gateway, or any other Google Cloud service.

A loopback address cannot be registered in the app, because Google's services have no route to a
developer's machine. Reaching the MCP server from the app would need a deployed, authenticated
endpoint, which this project does not have and which would need billing.

## Quota facts to re-check before quoting

From the research notes of 2026-11-30, not re-verified here: agent creation is limited to one
per user per day on the Standard licence and ten on Plus, and whether a trial licence allows it
is unconfirmed.

## Where the commands would live

The registration commands are in `docs/ge-registration.md` (written with the level record), and
nowhere else. Never run `agents-cli setup` or `agents-cli update` in this environment.
