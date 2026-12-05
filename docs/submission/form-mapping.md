# Prototype form: paste-ready fields

The Prototype Development Phase form (Hack2skill dashboard, closes **Sun 6 Dec 2026, 11:59 PM IST**) has the fields below. Each text field takes at most 1,024 characters
(`docs/form-limits.yaml`, checked by `tests/test_prototype_form.py`). Text in the fences is what to paste.
Anything in angle brackets is for the owner to fill in once the thing exists.

**Challenge (dropdown):** Voice-Powered Enterprise Knowledge & Decision Agent (problem statement 01).

### Prototype Brief

```
SiteSathi: a voice co-pilot for maintenance technicians. Speak a fault or a question; it answers from a small knowledge base and says the document id (7 of 9 English questions), or drafts a work order and reads it back. It saves only after the read-back, your reply and a 294 ms wait; speech in the wait cancels the save. On the Gemini Live API (gemini-3.8-live) with ADK 2.15.1; an MCP server and a text agent also exist (one loopback run; one 3.6-flash probe; 3.8-flash gave 503). Frozen code, replayed synthetic voices: 46 of 130 attempts saved the expected order (17 of 30 clean); 3 of the 49 saved orders were wrong (all Hinglish); 0 of 5 saved after a no; median first audio at the server 1.0 s with no tool call (mostly noisy), 1.5 s with one; est. cost $0.014 to $0.019 per successful 23 s call, $0.027 to $0.035 per success with failures counted. English met our clean-audio bar (5 of 6); Hinglish missed it (5 of 8). Local only: nothing deployed or registered in Gemini Enterprise. All data synthetic.
```

### Working prototype link

```
No hosted URL: SiteSathi runs locally (uv sync, put a free Gemini API key in .env, seed the demo database, start the server, open it with a headset). Steps: https://github.com/sairam0424/sitesathi-voice-agent#try-it. The page ran end to end in headless Chromium with a fake microphone playing text-to-speech (one saved run, evals/results/browser-smoke); it was also run by hand with a real microphone and headset on 2026-12-05 (five short tests: English and Hinglish fault reports saved, a spoken question, an owner-reported interruption); speakers, noise and other voices are untested. A replayed 6.6-minute test call (synthetic voices) cost $0.52 to $0.80, computed from usage at list prices, not an invoice.
```

### GitHub public repository link

```
https://github.com/sairam0424/sitesathi-voice-agent
```

### Demo video link

```
<YouTube or Drive link to the 1 to 2 minute demo video>
```

### Share your build journey

```
LinkedIn post 1 (what I am building and the first measurements): <post 1 URL>
LinkedIn post 2 (final results, what failed and what is not claimed): <post 2 URL>
```

### Prototype deck (PDF upload, at most 5 MB)

`docs/submission/SiteSathi-prototype-deck.pdf` (13 slides, about 0.2 MB). Source and per-slide specs are kept
outside the repository. Re-export if any figure changes.

## Where each claim comes from

| text | source |
| :--- | :--- |
| accuracy, wrong saves, decline, barge-in, latency, cost of a successful call | `docs/submission/prototype.md`, rendered from `evals/results/final*`; the cost counting failed attempts is in `docs/limitations.md` |
| cited answers (9 of 9 searched, 7 of 9 spoke an id) | `evals/results/cited-answers` |
| what is not claimed | `docs/limitations.md` |
| MCP server over HTTP; text agent probe on 3.6-flash and the 503 on 3.8-flash | `evals/results/mcp-http`, `evals/results/text-agent-probe`, `evals/results/text-agent-live-503` |
| level reached (E0: local only) | `docs/gemini-enterprise-link.md` |
| cost of the replayed 6.6-minute call | `evals/results/final-stress` (the metered row), `docs/limitations.md` |
| wrong saves by language (3 of 16 Hinglish, 0 of 20 English, 0 of 13 others) | `evals/results/final/events.jsonl`, `docs/limitations.md` |

## Status

This file keeps angle-bracket placeholders for the demo video and LinkedIn post URLs; the real URLs are entered only in the Hack2skill form.
