# Decisions and probe record

Generated during T1 (2026-12-01). Each line is something that was run, not something that was assumed.

## T1 Step 2: prerequisite probes (2026-12-01)

| Check | Result |
| :--- | :--- |
| `uv --version` | uv 0.10.7 |
| Python 3.12 installed | yes: 3.12.16 (Homebrew) and 3.12.12 (uv-managed); `python3` defaults to 3.15.2 and is not used |
| `node --version` | v26.13.0 |
| Node tap reporter | `node --test --test-reporter=tap` on a one-test file prints `ok 1 - one`, `# pass 1`, `# fail 0` (so the plan's Node checks keep using those lines) |
| `gitleaks version` | 8.30.1; `gitleaks git --help` lists `--staged`, `--redact` and `--no-banner` |
| `gh --version` | gh 2.103.3 |
| ffmpeg filters | `silencedetect`, `anoisesrc`, `amix`, `volumedetect` and `volume` are present |
| `ffprobe -version` | 9.0.2 |
| brown noise | `anoisesrc=color=brown` renders a 1 s WAV |
| `say` voices | Aman (en_IN), Tara (en_IN), Vani (ta_IN) listed once; Lekha (hi_IN) and Rishi (en_IN) are each listed twice (two installed variants); the first listing is used; all five render a one-word AIFF |
| audio input devices (avfoundation) | [0] MacBook Pro Microphone, [1] Microsoft Teams Audio; the terminal needs microphone permission at first recording (T3 Step 5) |
| ports 8765 and 8766 | free (`lsof` shows no listener) |

## T1 Step 4: dependency probe (2026-12-01)

*   Resolved: `google-adk` 2.15.1, `google-genai` 2.34.0.
*   `mcp` is not pulled in by ADK. A plain `uv add mcp` resolved **mcp 2.3.0**, which breaks the three imports this plan uses: `mcp.server.fastmcp.FastMCP` was renamed `MCPServer` (`mcp.server.mcpserver`), `mcp.shared.memory.create_connected_server_and_client_session` no longer exists, and `streamablehttp_client` is now `streamable_http_client`.
*   Decision: pin `mcp<2` (resolved **mcp 1.30.0**). All three plan imports work there: `FastMCP`, `create_connected_server_and_client_session` and `streamablehttp_client`. T14 therefore uses the in-process test path. `pyproject.toml` and `uv.lock` freeze at T12, so this is settled now.
*   `Event.model_fields` names are probed in T4 Step 1.

## T1 Step 7: key probe (2026-12-01)

*   The AI Studio key in `.env` is accepted by the Gemini Developer API: `models.list()` returned 65 models. The key was never printed.
*   `models/gemini-3.8-live` **is listed** on this free-tier key. Other Live names listed: `gemini-3.8-live-extended-thinking`, `gemini-3.1-flash-live-preview`, `gemini-3.5-live-translate-preview`, `gemini-3.5-transcribe-live`. A listed model does not prove a live connection works; S1 and the T4 hello test do that.
*   Flash names seen (first 12 of an alphabetical sort): `gemini-3.5-flash`, `gemini-3.6-flash`, `gemini-3.7-flash`, `gemini-3-flash-preview`, `gemini-3.1-flash-lite`. The text-model choice (`TEXT_MODEL`, rule in T6 Step 4) is made then from the full list.
*   `google/adk-docs` current commit when first consulted: `8ea6400b7a7f`.

## Decisions so far

*   Problem statement: PS01, use case SiteSathi (user, 2026-12-01).
*   Solo entry, team name "Not Humans", repository private, git identity sairam0424 (repo-local).
*   Idea submitted by the user on 2026-12-01; the form closes Thu 3 Dec 2026 23:59 IST.
