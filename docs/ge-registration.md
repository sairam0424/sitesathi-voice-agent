# Gemini Enterprise registration: commands that are NOT run

This project is at level E0 (see `docs/gemini-enterprise-link.md`). The steps below describe
what registration would involve. None of them has been run. They are listed in this file and
nowhere else, and each needs a decision from the owner because it needs billing, a deployed
endpoint, or an account action.

## Rules

* Never run `agents-cli setup` or `agents-cli update` in this environment.
* Do not enable billing, deploy, or register anything without the owner's explicit go.
* After any step that is actually taken, record it with `tools/ge_status.py --claim <level>
  --artefact <path to the evidence>`; a level without evidence is not claimed.

## Outline (unverified until someone runs it)

1. Deploy the local server (or the MCP server) as a private Cloud Run service behind
   authentication. This needs a billing account and a spend cap.
2. Design the browser-to-private-service path for the voice WebSocket. The plan has no design
   for this yet.
3. Publish or register the text agent with the Gemini Enterprise app using the current
   `agents-cli publish` flow (read its docs first; do not run `setup`).
4. Capture the evidence (service URL, registration record) as artefact files and record the
   level.
