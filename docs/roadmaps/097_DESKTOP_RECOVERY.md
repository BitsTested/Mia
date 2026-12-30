# MIA 0.9.7 desktop recovery

30 December 2026 UTC · BitsTested/Mia · `mia/097-development`

**Development checkpoint.** The Director tested 0.9.6 on the standard white ROG Xbox Ally and reported improved speed and voice quality. This branch addresses losses in project identity, bilingual recall, local observations and Spanish input. The public owner alpha remains [v0.9.6](https://github.com/BitsTested/Mia/releases/tag/v0.9.6). No publishing, installation on personal hardware or public discovery change took place.

## What an owner can do now

Select the intended profile, then open **Settings** or **☰ → Voice settings**. Choose **auto** in the first drop-down beside the microphone. Existing English and Spanish selections are preserved. For a short Spanish-only exchange, **es** forces Spanish. Review and edit the transcript before sending. The voice accent does not set the recognition language.

To keep a fact across sessions, use a direct request such as “Remember that my name is Vera León” or “Recuerda que mi color favorito es azul.” A casual introduction can be recalled in the current chat without creating a profile entry. Previous unsaved conversations are unavailable after closing the application. A saved memory is a user report.

## Source and preservation

The [published tag](https://github.com/BitsTested/Mia/tree/v0.9.6) points to the installer bridge `29e7ae6`. All 132 managed files in the downloaded application matched [5855e912cf](https://github.com/BitsTested/Mia/commit/5855e912cf433bed1b17484b923ec40930bd2cbe), whose parent is `13349187ac`. The branch starts from that exact application as the first parent of `fda3362`. Its other parent restored the engineering records from `cf618e7`. The installed file set was unchanged by that merge.

| Change | Commit |
| --- | --- |
| Restore Auto for fresh native profiles, maintain transcript review and separate file evidence | `b84fd78` |
| Version the development application and reuse the verified native selection only across a matching upgrade | `a7d6ed2` |
| Restore project history, recall and local data in the compact desktop path | `ec3030f` |
| Bound file prompts and retained identity context, detect Spanish requests after English | `e2c696a` |
| Separate underlying model authorship and remove irrelevant preference matches | `ab81e6b` |
| Recall an unambiguous placement from the preceding user report with its source | [d05aa15](https://github.com/BitsTested/Mia/commit/d05aa15d4cbf3f4807903f4dc90f202e589e6df0) |

Application-only projection `706f065242d0b6b0df25dc893f1983d2511f331a`, tree `a41e9142f7a7a15a13882ea2834edcfdf3982ef7`, local ZIP 17,478,145 bytes. SHA-256 `30c308db162b39b479f90b847327bc31cd74798f8fe12440c5e691c18a01c684`. The projection is local and unpublished. Recreate with the existing application archive builder and the full application source commit. Later evidence-only commits are outside that source identity.

## Findings and repairs

* **Project and character.** Native `mia_rc_native.py` selects `mia_foundation.py`, bypassing the full legacy self-model in `mia_mind.py`. Some exact questions already worked in `mia_cognition.py`. Others went to Qwen with no relevant data. On the baseline the project location was dismissed as fictional and a Caracas hometown was invented. The app now reads owner-provided credits and history from `mia_awareness.py`. Fixed character facts are separate from project creation, the Qwen team's work and the person using the current profile. General questions receive a selective note. Repeated biographies stay out of the rolling model input.
* **Memory.** The desktop successfully wrote the test records to SQLite. Spanish “¿Qué recuerdas de mí?” fell through to topic search for a stop word. Name lookup ignored an introduction in the session. The new overview reads up to three current profile entries. Recent conversation requests quote the user's messages and identify when a prior transcript is absent. The existing `mia_memory.py` store and profile selection remain intact. Name requests in generated writing draw on the active profile, with conflicting records marked uncertain. A neutral pet record may supply a unique name without guessing sex. Explicitly sex-specific questions may still require clarification.
* **Local awareness.** Whole requests resolve current OS time, day, date, offline US holidays, a configured reported city, battery, power, RAM and supported host fields locally. Unknown readings stay unknown. A question that needs calculation may get a fresh relevant reading. No personal calendar or location sensing was added. Use **☰ → Read selected text file** for one authorized, read-only question. The native path now excludes the prior full environment dump from that task, keeps the file as untrusted data and maintains file and model size limits.
* **Voice.** A fresh native 0.9.6 profile persisted English before decoding. The recognizer already used transcription. The saved setting cannot establish whether the operator selected it or inherited that default. New profiles use per-recording detection. `mia_voice.py`, the regional Dora renderer and `mia_avatar_context.py` remain unchanged. The approved artwork and walking, exercise, mouth and voice assets are unchanged. Review remains editable. No background inference, second conversational pass, larger context or additional model was added.

## Evidence from the desktop

[Repeat the tests](../../qa/recovery097/README.md) · [Recorded requests and answers](../../qa/recovery097/desktop-results/) · [Local routing](../../qa/recovery097/awareness.json) · [Package checks](../../qa/recovery097/upgrade.json)

The test profile used Vera León, a dog called Tilo, the color blue and a reported city of Maracaibo. The transient introduction used Paloma. All are fixtures. Previous assistant statements were excluded from the short user-message recap. A different profile had none of those private facts. No personal database was used.

### Microphone and voice

The [recognition study](../../qa/recovery097/audio097.md) replayed 12 Venezuelan Spanish human readings, six human English readings and four synthetic controls per setting. It used the real offline multilingual Whisper base CPU decoder and a recorded input source. The 0.9.7 recognition path was tested at `b84fd78`. Its decoder and review-session module hashes [match the final application](../../qa/recovery097/desktop-results/modules.json).

| Human speech measure | 0.9.6 fresh native | 0.9.7 fresh native |
| --- | ---: | ---: |
| Spanish drafts labeled Spanish | 0/12 | 12/12 |
| Spanish normalized exact | 0/12 | 3/12 |
| Spanish word error rate | 106.59% | 13.19% |
| Spanish median to editable draft | 1.484 s | 1.956 s |
| English normalized exact | 5/6 | 5/6 |
| English word errors | 1/41 | 1/41 |
| English median to editable draft | 1.486 s | 1.727 s |

Word error includes insertions. A volunteer reading “¿Me puedes mandar unas imágenes de tu gato?” became “You can send me some images of your cat.” with English decoding. Auto produced “Me puedes mandar unas imágenes de tu gato.” A synthetic “¿Qué hora es?” still became “Okay, okay.” in all three configurations. The published application manually set to Auto produced identical drafts to the new default on all 22 clips. All 66 drafts awaited review. No attempt was made to identify the Director's exact prior configuration from this controlled result.

The [separate Dora check](../../qa/recovery097/tts097.md) used four fixed replies on each build. Regional English and Spanish waveform preparation medians across the three warm clips were 2.640 s on the published build and 2.491 s on `e2c696a`. Cold first readiness was 8.045 and 5.534 s. The synthesis worker peaked near 507 MiB in both. The final session, renderer and accent modules have the same hashes. The trial used a silent sink and retained mouth cues. This small sample cannot establish a speed gain, perceived quality or audible onset.

### Local environment and installation

The desktop answered 15 additional English and Spanish local question variants from controlled sensor fixtures, up from zero direct evidence matches. Four pre-existing controls passed on both. A neural dispatch without sensor evidence on 0.9.6 was recorded as a routing miss. This test does not grade invented answers or validate an actual battery, Windows clock or GPU. The calendar uses a built-in US holiday list and can include observances.

The stock updater consumed the development ZIP using local transport with network access denied. A mismatched Git tree failed before replacement. The successful transaction changed ten managed files, preserved all 54 assets and made three automatic backups. Each version opened the synthetic data in a fresh process. The test restored all 132 original managed files on rollback. Both profiles, shared memory, preferences and a new post-upgrade memory survived. The native opt-in test used a synthetic receipt. Runtime verification still checks the engine bundle and model at launch. This is not a public update or a test on the Director's installation.

### Findings retained from unsuccessful checks

* The first selected-file request included a complete self-model, even the fixture city. The published app timed out after 44.16 s on a 49-byte text fixture. Removing that dump alone still left a 1,000-token prompt and a 42.64 s timeout on `ec3030f`. The next build reduced the request to the selected evidence and concise instructions, returning “apricot” in 11.43 s. No deadline increase.
* On `ec3030f` a Spanish writing request after an English turn yielded “Hello Vera, welcome to the blue world!” The prompt contained both facts, yet selected English. The subsequent language fix takes account of spoken grammatical forms without requiring an inverted question mark.
* On `e2c696a`, Qwen described MIA as a “living profile with thoughts and history” during a technical comparison. A blue backpack also triggered a profile color preference. That repair handles straightforward app/model authorship comparisons as facts and filters unrelated standalone favorite-color records. General free-form answers can still be inaccurate.
* Early regression failures included a non-desktop test caller without awareness state, a sex-specific pet ambiguity and an obsolete generic hospital reference in the quality fixture. These were corrected before the final full suite. The expectation now requires the actual hospital name.
* In the next run on `ab81e6b`, a Spanish follow-up about the user's backpack produced “No la vi, pero la miré en la mesa de la cocina.” The prompt contained the correct user statement. This was an attribution failure under neural generation. The revision on `d05aa15` uses an unambiguous immediate placement report for simple recall and quotes the source. It does not treat an older report as a live observation. Indirect references, later corrections and complex multi-object turns may still require neural interpretation. A quotation can remain in the original language.

## Platform checks

[Python and Node](../../qa/recovery097/desktop-results/regression.txt) · [Desktop smoke log](../../qa/recovery097/desktop-results/ui-python312.txt) · [Windows installation and regression workflow](https://github.com/BitsTested/Mia/actions/runs/52822218481)

On Linux Python 3.12.14, 1,159 tests passed and one was skipped. Node passed 11 core checks. The Tk smoke test ran with a virtual display, including approved animation loops, typed and reviewed input, profile handling, windowed rollback and scaling. Its synthetic worker and avatar checks are distinct from the native conversational measurements. A preliminary Python 3.12 smoke invocation was stopped early while it was still rendering. An alternate [Python 3.13 and Tk 8.6 attempt](../../qa/recovery097/desktop-results/ui313-failure.txt) on `ab81e6b` missed a sampled front-walk frame. The full run with the project's Python 3.12 interpreter finished successfully. No frame assertions or assets were changed.

The [final Windows job](https://github.com/BitsTested/Mia/actions/runs/52822218481) was queued without an assigned runner at handoff. A future result must be checked for source `d05aa15` and projection `706f065` before use. The workflow trigger commit `85e4d91` changes only the test pin. No Windows performance or installation sign-off is inferred from Linux checks.

The Windows workflow is restricted to this development branch and a changed freeze record. It provisions into a temporary home, checks actual installed components, preserves a forced language choice and checks Auto on a new profile. The harness includes an offline reopen, 30 genuine inference turns, a window exercise and runtime rollback. Out-of-scope legacy experiments and superseded jobs queued automatically on development pushes were cancelled. They do not count as passes.

## Owner checks for a future separately installed test

1. Select the test profile. Ask “Who created you?” and “¿De dónde eres?” Confirm that the project and the language model have separate credits.
2. Introduce yourself briefly. Ask for your name, explicitly save a different test name, then close and reopen. Ask “¿Cómo me llamo?” and confirm that a different profile cannot recall it.
3. Ask the day, time, next holiday, reported city, free RAM and charging status. Compare those readings to Windows. Ask MIA to read one approved text file from the menu.
4. Choose Auto, speak English and Spanish in succession, review the drafts and listen for the reply language. Time confirmation to first sound, then interrupt a reply.
5. Keep the standard 15 W configuration. Compare battery and external power, offline reopen and sleep/resume. Record unexpected delays or missed frames without sending private audio or memory files.

No 0.9.7 public feed, automatic update activation, physical GPU result, personal microphone test or on-device speaker timing is claimed. The same four-thread native CPU path and optional fallback remain. Windows and physical Ally results must be reviewed separately.

## Matched application results

The public application and the last development projection ran the same fixed sequence in separate processes on one Linux host. Each test closed and reopened MIA after saving facts and selected a second profile for isolation checks. Model and transport instrumentation was restricted to these synthetic profiles.

| Warm neural measure | Published 0.9.6 | Development 0.9.7 |
| --- | ---: | ---: |
| Ordinary turns | 5 | 5 |
| Median completion | 17.62 s | 12.40 s |
| Maximum completion | 40.31 s | 20.99 s |
| Median first internal text | 5.78 s | 6.52 s |
| Median fresh input tokens | 73 | 73 |
| Requests per turn | 1 | 1 |

The five ordinary prompts and generated answers were byte-identical. Timings varied substantially across runs. First text took longer on this pass. The completion difference cannot be attributed to a faster model or generalized to Windows. “I, how are you doing?” produced “I'm doing well, thanks for asking. How about you?” in both builds. A question about sunset elicited a reference to sunrise in both. This remains a model error.

[Paired results](../../qa/recovery097/desktop-results/comparison.json) · [0.9.6 answers and inputs](../../qa/recovery097/desktop-results/baseline.jsonl) · [0.9.7 answers and inputs](../../qa/recovery097/desktop-results/candidate.jsonl) · [Runner samples](../../qa/recovery097/desktop-results/runner.json)

All 14 requested spot checks contained the expected fields on 0.9.7, compared with nine on the public build. The five misses were the project location, named creators, recap of a temporary introduction, Spanish saved-memory overview and configured city. Five of the 14 went to neural generation in 0.9.6. All 14 on 0.9.7 used local application data. This is a functional check of known facts and routing, not a 100% neural accuracy claim.

The sequence had 47 recorded entries, including five chat resets. Development used 11 completion requests, down from 22. No turn used more than one. The sole baseline timeout was the selected file. On 0.9.7 there were no recorded errors, timeouts or withheld outputs. The file used 159 fresh tokens and returned “The fruit listed in the file is apricot.” in 12.49 s. One runner started per process, with one intentional restart. The highest sampled Linux runner high-water mark was 2,774 MiB. The number is per process and excludes the UI, recognition, synthesis, shared GPU allocations and other software.

After reopen, the input captured at the native completion endpoint for a Spanish welcome included “Mi nombre es Vera León” and “mi color favorito es azul.” The model returned “¡Hola Vera! El azul es tu color favorito, y qué bonito.” A later English statement about a backpack and Spanish question yielded “Me dijiste ‘I left my blue backpack on the kitchen table.’” The profile facts were available to appropriate questions and absent from the separate profile. The app did not claim to have seen the backpack.


## Window and paired spoken turns on the frozen source

The [Tk application probe](../../qa/recovery097/tk097.json) drove 21 sends in two separate processes using the extracted application, a synthetic owner and an Xvfb display. The first greeting was visible after 18.32 s, with first internal output at 10.54 s. The 19 timed local answers were visible in 11–60 ms, median 28 ms. The city-setting command was recorded separately. The microphone selector read Auto and the voice was regional Dora. A UI speech toggle, saved name, Spanish color preference and configured city survived normal close and reopen. The application released its child process both times.

The [voice pipeline](../../qa/recovery097/voiceflow097.md) used the real decoder, explicit simulated review, one native runner and the approved renderer. Cold Spanish audio was ready 22.55 s after capture and warm English audio 11.26 s after capture. The Spanish speaker's “sirva” was decoded as “sirve” and marked uncertain. The test deliberately corrected it. The synthetic English greeting required no edit. These are two individual examples. First audible playback was not measured. Voice preparation still exceeds the desired conversational delay, especially on a cold start.

## Decision

Continue 0.9.7 development on the isolated branch. Check the Windows run and archived logs, especially the installed runtime selection, bilingual recall after reopen and cancellation. Recheck very short Spanish utterances and actual audible delay with the owner's microphone and speakers at a future authorized playtest. The host timing variability, isolated missed frame and remaining model errors do not support a universal performance or reliability claim. Do not activate the updater from this checkpoint.
