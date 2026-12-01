# Gemini Enterprise link: what exists and what does not

Level reached: **E0**. Nothing in this project is deployed to Google Cloud or registered in the
Gemini Enterprise app.

## What exists

* `src/gva/mcp_server.py`: the same three tools as the voice agent, served over StreamableHTTP on
  `127.0.0.1:8766`.
* `src/gva/text_agent.py`: a text version of the agent (`gemini-3.8-flash`) with the same prompt
  minus its voice-only rules, the same three tools and the same guard object, fed text turns (any next message counts as the answer, which is weaker than voice).

Both run on the developer's machine against the synthetic database.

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
