# SiteSathi: idea text as submitted

Record of the four idea-form fields the user submitted on 2026-12-01 (form limit 1,024 characters each). This file is not edited after submission. Figures in later documents come only from `docs/spike-results.md` (with their n) or `docs/assumptions.yaml` (marked assumed).

## What is your idea about

SiteSathi is a voice co-pilot for facility and maintenance technicians. A technician speaks a fault in Hinglish or Tanglish, for example "CH-2 ka low pressure alarm aa raha hai". The agent, built on the Gemini Live API (gemini-3.8-live, native audio) with Google's Agent Development Kit, turns the request into an English query and searches manuals, tickets and runbooks. It speaks the answer with its source id (for example MAN-1.2), then prepares a work order and reads asset, fault and priority back. Only after a clear yes does a guarded commit write the work order in a mock maintenance system. If the technician interrupts during the read-back, or just before the save, the save is cancelled and the read-back repeats. A live panel shows latency and cost for each turn, and an admin page lists the work orders. The same three tools are also exposed through an MCP server and a text agent. All prototype data is synthetic.

## What problem are you trying to solve

Technicians at commercial buildings and plants in India find a fault with their hands busy, often near loud equipment, and they speak Hindi or Tamil mixed with English equipment terms. The knowledge they need sits in English manuals, past tickets and runbooks. Today they stop work, look for the right page or ticket on a phone or call a supervisor, then type a work order into a form. Every fault costs minutes of lookup before work can resume. The costs are downtime while a fault waits for the right procedure, work orders raised against the wrong asset because a tag was mistyped, and expert time spent answering the same questions by phone. SiteSathi gives the technician the procedure and a logged work order in one hands-free spoken exchange.

## Technology stack

Gemini Live API (model gemini-3.8-live, native audio-to-audio); Google Agent Development Kit (ADK) 2.15 for Python; google-genai SDK; MCP (Model Context Protocol) server over StreamableHTTP; Python 3.12 with uv, FastAPI and WebSocket; SQLite with FTS5 full-text search (mock maintenance system and knowledge base); browser client with the Web Audio API and JavaScript modules; testing with pytest and the Node test runner; synthetic test audio from macOS text-to-speech and ffmpeg, plus the builder's own recorded voice; state-based scoring from database state; Jinja2 strict templates so every reported number traces to a run; gitleaks secret scanning. All data is synthetic.

## Impact of your solution

Faster, safer fault handling: the technician gets a cited procedure and a confirmed work order in one hands-free exchange instead of searching and typing. The guarded commit protects against wrong saves from interruptions, noise or a mistyped asset tag. Cost is metered per turn from usage data at published list prices (audio input $3.00 and audio output $12.00 per million tokens) and reported as cost per completed work order; a first unvalidated estimate is $0.026 to $0.035 per minute of conversation, to be replaced by a measured figure. Break-even containment (the share of queries the agent resolves without a human) equals AI cost per call divided by human cost per call, which the submission states as a labelled assumption. Proposed pricing, to be validated with buyers: per technician seat or per resolved work order, for facilities-management and manufacturing operators.
