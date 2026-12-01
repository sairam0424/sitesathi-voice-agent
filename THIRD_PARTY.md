# Third-party notices

## Pattern sources (read for patterns, no code copied)

All five are Apache-2.0. Nothing from them is copied into this repository. If a snippet is ever copied, its file, commit and licence are recorded here and the notice is kept.

| Repository | Pinned reference | Used for |
| :--- | :--- | :--- |
| GoogleCloudPlatform/generative-ai | `59e4d9dd72` (`gemini-live-studio`, `wayfinder`, `livekit-adk`) | Live API usage patterns |
| google/adk-recipes | `252a57c445` (`core/python/adk-voice-agent`) | ADK voice agent layout |
| google/adk-python | tag v2.15.1 (also read at `6700fc9cc2`) | ADK `run_live` and `LiveRequestQueue` behaviour |
| googleapis/python-genai | tag v2.34.0 | Live API types and signatures |
| google/adk-docs | `8ea6400b7a7f` (current main when first consulted, 2026-12-01) | `docs/live/` guidance |

## Direct dependencies (versions as resolved on 2026-12-01)

| Package | Version | Licence |
| :--- | :--- | :--- |
| google-adk | 2.15.1 | Apache-2.0 |
| google-genai | 2.34.0 | Apache-2.0 |
| fastapi | 0.165.0 | MIT |
| uvicorn | 0.55.0 | BSD-3-Clause |
| websockets | 15.0.1 | BSD-3-Clause |
| python-dotenv | 1.2.4 | BSD-3-Clause |
| pyyaml | 6.0.4 | MIT |
| jinja2 | 3.1.6 | BSD-3-Clause |
| mcp | 1.30.0 | MIT |

Development only: pytest 9.2.0 (MIT), pytest-asyncio 1.5.0 (Apache-2.0), pytest-cov 7.1.0 (MIT), ruff 0.17.6 (MIT), httpx 0.29.0 (BSD-3-Clause).

Licence names are read from each installed package's metadata. Transitive dependencies are not listed here; `uv.lock` records them.
