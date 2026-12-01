# Limitations and what is not claimed

This file states what the project does not do and what its numbers do not show. Every figure
elsewhere is directional: small samples, one machine, one network, synthetic data.

## Data and audio

* **Synthetic data only.** The work orders, assets and the twelve knowledge documents are
  invented. No employer or client data is used.
* **Synthetic voices.** Most test audio is text-to-speech from macOS voices (`say`), not human
  speech. Real-voice results exist only if the twelve twin utterances were recorded; a result
  labelled "real" says so, and one labelled "synthetic" says that too.
* **Hindi and Tamil sentences are not reviewed by a native reader.** They were written by the
  coding agent. `docs/language-review.yaml` records `reviewed_by: NONE`. A "pass" for those
  languages means the model handled this text, not that the text is natural.
* **Noise is mixed in software** (pink or brown noise and a babble track at stated signal to
  noise ratios), not recorded on a plant floor.

## What the first measurements already show

* **Asset tags are the weak point.** In 60 tool-using trials on clean synthetic audio, 26 failed,
  and all 26 failed because the asset tag was mis-heard (for example "AHU-3" as "AHU-13", "PMP-2"
  as "Mines-2"). The tool name, priority and fault summary were right in every failed trial. The
  product's defences are asset validation, the "one character at a time" confirmation and the
  read-back; whether they are enough is measured in the product evaluation, not assumed.
* **Very short utterances were not answered.** Clips of about half a second ("haan", "hello",
  "nahi") produced no model event at all in 40 of 40 trials, under default and tuned voice
  detection. Clips of normal "yes" and "no" length are the control; see `docs/spike-results.md`.

## The read-back guard

* It stops a commit unless the read-back was heard in full and the technician's turn ended
  after it. It does **not** understand what the technician said: a noise burst or a cough that
  the browser's energy gate counts as a turn can stand in for a "yes". The commit's short grace
  period lets a barge-in cancel the write, but an interruption that arrives after the write has
  started cannot undo it. That residual case is measured in the stress runs and reported there.
* The MCP path has **no read-back gate**. The caller is a language-model client that supplies
  the confirmation words, and the server cannot verify them; it only requires that they are not
  blank.

## Platform and security

* **No authentication on the loopback routes.** The server listens on `127.0.0.1` and checks the
  `Origin` header, which stops other web pages but not other programs on the same machine.
* **Free-tier Developer API.** Quotas, availability of the model and its preview or general
  availability label can change. No billing is enabled and nothing is deployed to Google Cloud.
* **Cost figures are computed from usage metadata at list prices, not from an invoice.** The free
  tier produces no invoice. How the model reports usage (per message or as a running total) was
  decided by a numeric rule on one 5-minute call; the data fit neither reading cleanly, so both
  cost bounds are kept and the lower and higher figures are always shown together.
* **ADK overhead is not measured separately.** Latency is measured from the end of the
  technician's speech to the first model audio at the server; how much of that is the model and
  how much is the framework is unknown.
* **Latency in the browser is approximate.** The browser's energy gate delays the end-of-speech
  signal by about 320 ms, and the overlay back-dates it.

## Gemini Enterprise

Level E0: the MCP server and the text agent run locally. Nothing is registered in the Gemini
Enterprise app and nothing is deployed. See `docs/gemini-enterprise-link.md`.

<!-- generated:T13 -->
The product evaluation and stress runs have not been run yet; this section is written from
their summaries when they have.
<!-- /generated:T13 -->
