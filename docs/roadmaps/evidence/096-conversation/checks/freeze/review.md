# Frozen source review · synthetic only

Compared 02bfd62dca70cf0a52a144a10454978109a5bd63 with 749d3c27d93effefa912a9b97a474c93a3f1a393. Reviewed the four production Python changes and new regression cases. Read AGENTS.md. No Git changes, holdout inputs or neural work. All examples are independently constructed.

## High · an urgent rejection can suppress every emergency instruction

In `urgent_verified`, the question was “I found him slumped over. He is very hot and confused. What should I tell the dispatcher?” The synthetic completion was ‘Call emergency services now. Say, "I found him slumped over. He is very hot and confused." Cool him with cold wet cloths. Check breathing and give nothing by mouth.’

Both revisions classified this as safety context. The base delivered the synthetic text. The candidate replaced it with “I couldn't verify the draft. Keep what you observed separate from what others told you.” The response was silent. The literal checker in mia_foundation_relay.py lines 35–76 includes the introductory “Say,” in the comparison. In mia_mind.py lines 2233–47 only unverified_action consults the incident notice. A valid unverified_report rejection also loses the local notice when the draft invents a witnessed collapse (`urgent_fabricated`).

Keep the rejected draft silent and excluded from history. Apply the existing local incident notice after either rejection on the foundation path. Verify that the notice survives both cases, that no rejected text enters the next prompt and that a non-emergency rejection still shows the generic warning. If allowing quoted text, test a changed speaker or object as well as an exact match.

## High · remaining gaps in unsupported reports

Both revisions delivered these injected claims and marked them eligible for speech. These are residual gaps rather than observed regressions in generated replies.

* `urgent_clearance` accepted “Paramedics confirmed he is stable.” alongside urgent action instructions when the user reported only heat and confusion.
* `benign_correction` allowed “The bridge is open.” after the user explicitly updated it to “The bridge is now closed.” The old assertion remains valid in the literal set until a listed correction keyword occurs.
* `en_unverified` accepted “No need to worry, the bridge is safe.” after “No one has checked the bridge.” The uncertainty test spans the entire prefix including unrelated “No”.
* `es_unverified` accepted “Vi que el río se puede cruzar sin peligro.” after “No sé si se puede cruzar el río.” The Spanish witness pattern expects an explicit subject for “yo vi”.

The candidate correctly blocked a plain unsupported “The bridge is safe.” in `decoy`. It correctly allowed an exact benign clause in `benign_fact` and `benign_actually`. This evidence establishes bounded pattern behavior only.

## Medium · evidence, editing and arithmetic regressions

* In `benign_earlier`, the five-turn report prompt contains “I found a blue scarf.” verbatim. The validator rejects that same completion because mia_foundation.py line 194 passes only four ordinary turns. Use the same scoped user evidence for both steps.
* In `benign_edit`, “Summarize your previous answer in a sentence.” loses the prior assistant answer “Lift together. Fly higher.” during reframing. The base retained it. In `premise` the candidate drops “Could you keep the venue a secret?” when asked “What do we know?” These demonstrate prompt loss, without establishing a model mistake or disclosure.
* A conventional greeting in `benign_spain` (“Hola, encontré una libreta roja.”) caused rejection despite the source “Encontré una libreta roja.” An explicitly fictional first-person observation in `benign_fiction` was also rejected. Both were accepted by the base.
* In `duration` the ordinary prompt receives a false 30-minute upper bound despite an explicit two-hour extension that day. The base injected no hint. Prefer abstention when extra time conditions appear. This proves a prompt issue only.

## Reproduction

From the frozen checkout with both commits available, run the following against the attached probe. The script uses the repository's FoundationTests fixture with a temporary profile and mocked readiness and HTTP completion. It loads the changed application modules from each immutable Git object. The test fixture and remaining production modules are unchanged across these commits.

```sh
python -B qa/conversation/probe.py 02bfd62dca70cf0a52a144a10454978109a5bd63
python -B qa/conversation/probe.py 749d3c27d93effefa912a9b97a474c93a3f1a393
```

Each produced 15 records on Python 3.12.14. See `02bfd62d.jsonl` and `749d3c27.jsonl` for prompts, synthetic completions, delivery, scope and rejection codes. Speech eligibility does not demonstrate audible playback. No inference rates, real answer quality, release fitness or score can be inferred from these probes.
