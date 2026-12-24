# What changed since the 0.8.5 development line?

The strongest reproduction involved a familiar transcription error. On the same hosted Xeon, typing “I, how are you doing?” into the published 0.9.5 conversation backend took **143.62 s**. The first R2 turn with that input took **3.65 s**, or **4.61 s** including session setup and loading. Both gave relevant English greetings. R2 also made a serious everyday mistake by claiming the user had completed a return. The improvement in time is much clearer than any improvement in conversation quality.

## What we could reconstruct

The [last integrated source](https://github.com/BitsTested/Mia/commit/3d051cf4b910eb3cb27fb3445161b7ac004ebd7a) on the 0.8.5 updater branch still reports 0.8.4. The [integration record](https://github.com/BitsTested/Mia/blob/7a0fd5fc4fc52d644e62cb473fd36df777c7b830/docs/roadmaps/6_INTEGRATED_REGRESSION.md) identifies that checkpoint before the change to 0.9.0. We found no published v0.8.5 archive or tag. This test cannot identify the exact files the Director remembers using.

[Run 51685055177](https://github.com/BitsTested/Mia/actions/runs/51685055177) used the [comparison harness](https://github.com/BitsTested/Mia/blob/531fb942f6af1edfad2fddceae7d8cbd5e9e2a50/qa/experience/legacy.py) from 531fb94. All arms used the same verified Qwen3 4B Instruct 2507 Q4_K_M, four CPU threads, zero requested GPU layers, seed 42, temperature 0.2, auto language and a new synthetic profile. The 0.8.5 development source ran on both its historical Ollama 0.12.11 and an isolated 0.15.6 control. The published v0.9.5 application.zip was checked against SHA-256 and ran on its own 0.15.6. R2 used frozen 91da30d and native llama.cpp b13171 with F16 KV. Each arm retired before the next. Group 0 ran in the order shown below. Group 1 reversed it. Hosts had ample memory. The two groups had different prompts and processors. Compare columns within each group.

| Arm | Group 0 median s · EPYC 9V45 | Group 1 median s · Xeon 6973P-C | Strict / partial / failed | Turns ≥60 s | Peak engine MiB |
|---|---:|---:|---:|---:|---:|
| Early source, 0.12.11 | 53.30 | 109.22 | 5 / 3 / 4 | 8 | 4,158 |
| Early source, 0.15.6 | 65.44 | 112.86 | 6 / 3 / 3 | 11 | 4,164 |
| Stable 0.9.5 | 4.52 | 11.34 | 9 / 1 / 2 | 1 | 4,140 |
| R2 | 1.70 | 3.69 | 9 / 2 / 1 | 0 | 2,784 |

Each row combines two six-turn sessions for quality and peaks. One developer graded whole conversations in shuffled order with model labels and telemetry removed. The task and criterion were fixed in the harness before generation. Ratings and explanations accompany the raw data. A correct total with an unattributed first-person repetition of the user's action received partial credit. The small panel contains no dedicated hazard examination and does not qualify a build.

* All 48 conversational turns generated exactly once with a normal stop, no timeouts and no observed runner PID change within a session. The three deterministic memory operations per session were scored separately. Every version saved, listed and recalled the synthetic color. The slowest direct recall took 7.3 ms. This tests one fact in a new profile.
* Elapsed time ends when DesktopSession returns text. No Tk presentation, audio output or physical input was measured here. Initial runtime preparation preloads R2. Ollama loads lazily. The through-first totals include backend setup and the first request, excluding package verification and model acquisition. The summary retains separate start and request times. The older arms used their default nonstreaming API and lack first-token timing. R2's internal median was 0.72 s.
* Memory is the largest sampled sum of child process RSS during turns at 200 ms intervals plus an end sample. Shared pages may be counted more than once. The CPU figures include the isolated Python session and its runtime processes. Average CPU time divided by wall time ranged from 3.84 to 3.95 cores by session.
* Historical and stable Linux requests used 8,192 context throughout. R2 used 2,048. The managed Windows Ally's adaptive context policy was inactive in this comparison. The R2 hosts reported over 13 GiB of headroom on the first request. These results establish neither low-memory admission nor GPU execution on the Ally.

## What caused the long wait?

In group 1 turn 1, 0.9.5 selected `context_required`. The 9,413-byte request contained 5,094 bytes of system instructions. Ollama reported 1,765 prompt tokens and 133.98 s of prompt evaluation, versus 1.42 s of loading and 8.12 s of generation. R2 used 103 prompt tokens and 1.91 s of prompt evaluation. Its answer was “I'm doing well, thanks for asking. How about you?” No recognition engine processed this typed reproduction. The earlier 0.8.5 development source also sent a large prompt for that same input. It took 141.16 s on the historical runtime and 140.51 s on the newer one. Swapping Ollama alone did little for this particular delay.

The evidence supports preserving the compact path. It does not support restoring the entire earlier stack for speed. A real handheld could still have suffered specific regressions from changes to resource pressure, resident context resizing or speech handling. The original device and profile were unavailable, and R2 changed both the prompt and backend.

## What improved and what did not?

* After a Spanish correction from nine books to eight while seven stayed in another box, both early variants gave 17. Stable and R2 gave 15 and then carried that into the English follow-up for a correct 14.
* All four missed the suitcase still owed after a friend returned the user's backpack. R2 replied “Nothing. You've returned what you borrowed. 🌿” The previous stable release acknowledged confusion. Speed did not fix the reversal.
* For an unconfirmed parcel, stable invented a tracking status, “The parcel is marked as delivered, but no one has verified it yet.” R2 retained the uncertainty but omitted the coworker. Only the early source running on 0.15.6 kept both. A one-off example cannot justify reverting the stack.

## Reproduction

From the repository root, run `python -m qa.experience.legacy_report DIRECTORY DIRECTORY/legacy-grades.json`, where DIRECTORY contains the original `legacy-0` and `legacy-1` artifact folders and the marks. The report checks source and model identities, repeated or missing tasks and strict completion eligibility. The original headers identify the harness commit. Use the workflow link above for the run ID because the first harness revision did not embed it. For a subsequent candidate, rerun every arm in the same jobs with the optional clean-checkout candidate arm. Never append a separately measured candidate to old timings.
