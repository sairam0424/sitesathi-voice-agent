# Architecture

What is built, as of the code in this repository. Everything runs on one machine against a
synthetic SQLite database; nothing is deployed.

```mermaid
flowchart LR
    Browser["Browser<br/>mic 16 kHz, player 24 kHz,<br/>latency and cost overlay"]
    Server["Local server<br/>FastAPI, WS /run_live,<br/>origin allow-list"]
    Session["Session context<br/>SessionGuard + three tools"]
    Seam["Live seam<br/>AdkArm (Runner.run_live)"]
    Model["gemini-3.8-live<br/>Gemini Developer API"]
    Store[("Store<br/>SQLite: assets, documents,<br/>drafts, work orders")]
    Admin["Admin page<br/>/admin, /api/work_orders"]
    MCP["MCP server<br/>same three tools, loopback"]
    Text["Text sibling<br/>gemini-3.8-flash, same tools"]
    Harness["Evaluation harness<br/>WsArm + paced WAV sender"]

    Browser <-->|"PCM frames + control frames"| Server
    Harness <-->|"same wire protocol"| Server
    Server --> Session
    Server <--> Seam
    Seam <-->|"audio, tool calls, transcripts"| Model
    Session --> Store
    Server -->|"events: audio, interrupted,<br/>turn_complete, speech start, turn end"| Session
    Admin --> Store
    MCP --> Store
    Text --> Store
```

## Parts

* **Browser** (`web/`): captures the microphone in 40 ms frames, plays the model's audio through
  a queue that can be flushed when the model reports an interruption (about 0.2 s after the technician starts speaking), and shows latency, cost and
  citations. The pure logic is unit-tested in `web/lib.test.mjs`; the page ran end to end once with a fake microphone
  (`evals/results/browser-smoke`) and once by hand with a real microphone and headset (`evals/results/rehearsal-2026-12-05`); it has not been run with speakers, noise, other voices or a spoken no to a read-back.
* **Local server** (`src/gva/server.py`): one connection is one session, with its own context.
  Two relay tasks (browser to model, model to browser) run under `asyncio.wait`. It checks the
  `Origin` header, caps sessions and their length, and tracks time to first audio per turn.
* **Session context** (`src/gva/session.py`): one `SessionGuard`, the three tool functions bound
  to a database connection, and the voice agent.
* **SessionGuard** (`src/gva/live/guard.py`): a small state machine. A work order is saved only if
  the server saw the model's read-back audio and turn end, and then a technician turn end after it. It counts
  interruptions so the commit can be cancelled if the technician speaks during its short grace
  wait.
* **Tools** (`src/gva/domain/tools.py`): `search_knowledge`, `prepare_work_order` and
  `commit_work_order`. The commit is idempotent because the `work_orders.draft_id` column is
  `UNIQUE`, not because of a check in code.
* **Live seam** (`src/gva/live/bridge.py`): `AdkArm` turns ADK events into a small set of bridge
  events, so the server, the harness and the tests all speak the same vocabulary.
* **Store** (`src/gva/domain/`): SQLite with FTS5 full-text search over twelve invented documents.
* **MCP server and text sibling** (`src/gva/mcp_server.py`, `src/gva/text_agent.py`): the same
  tools for other clients. They run on the developer's machine only. See
  `docs/gemini-enterprise-link.md`.
* **Evaluation harness** (`evals/`): a paced WAV sender, trial records with a configuration
  fingerprint, a scorer that reads database state (never transcripts), and the suites. The product
  suite starts one server and one database per trial.

## What the diagram does not show

There is no authentication on the loopback routes, no deployment, and no registration in any
Google service. See `docs/limitations.md`.
