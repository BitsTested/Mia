# MIA 0.9.8 · Personal alpha

[Check the GitHub release](https://github.com/BitsTested/Mia/releases/tag/v0.9.8) · [Application ZIP](https://github.com/BitsTested/Mia/releases/download/v0.9.8/application.zip) · [0.9.7](https://github.com/BitsTested/Mia/releases/tag/v0.9.7)

This experimental owner release is publicly downloadable. It can mishear, conflate people or invent details. Avoid consequential use. Physical validation of 0.9.8 on the standard ROG Xbox Ally remains with the owner.

## Using the update

1. In the installed 0.9.7 desktop, finish the current turn and choose **Check updates**. Approve **v0.9.8** and let setup restart MIA. Keep the existing profile, installation folder and caches. Avoid unpacking an archive over a running copy.
2. Choose your profile. Use **☰ → Auto microphone (English / Spanish)**. New profiles start in Auto. Older saved **en** or **es** choices stay intact because there is no reliable record distinguishing an inherited setting from an explicit choice. You can also pick **auto**, **en** or **es** under Settings. Check the editable transcript before sending.
3. While idle, **☰ → Restore previous version** returns the upgraded application to 0.9.7. It retains current profile records, including edits made since the update. Keep the local rollback files. This does not undo memory deletions.

## What changed

- **Memory.** A missed intent could send a command to Qwen or store a fragment such as “for next time.” The local command handler now binds an explicit save to eligible user testimony, checks the actual database operation and rejects unsupported model claims of persistence. Vague replacement or deletion requests require a clear record and confirmation. A new private instruction cancels a pending general-memory request. A short form is tentative unless the profile supports it. Repeated choices stay temporary. Older incorrect entries cannot be reconstructed from absent evidence. Review them with `/memory` before changing them.
- **Bilingual input.** The multilingual recognizer could choose one language for a whole passage and omit the rest. A clear pause plus competing language evidence can now trigger a bounded second check of the clauses. It adds no Qwen call. A fixed bilingual prompt and forced Spanish both worsened errors on difficult excerpts and were rejected. The response voice, pronunciation, persona, origin and animation assets are retained.
- **Device.** The worker uses local date, day, clock, UTC offset and supported US holidays. It has no access to personal appointments. **Set reported city** remains manual. **Location source** offers Windows on request, a single approximate IP lookup after separate confirmation, or offline use of a saved reading. Windows reports coordinates and an accuracy radius when available. Each IP request exposes the public IP to ipwho.is. The profile stores a source and time. If the service fails, check the historical label. **Clear reported city** clears stored device location and the Windows mode. Service tests use fixtures. No owner IP lookup was made.
- **Files.** Select the owner, then **Browse & search files…**. Grant a folder or temporarily allow fixed-drive browsing. Searches read names on demand and stop at bounded limits. Close the browser to revoke browsing. Confirm one file for local summarization or questions. TXT, Markdown, CSV, JSON and logs are limited to 6,000 UTF-8 bytes. DOCX supports only simple main-body text within that limit, up to 2 MiB compressed. Choose a shorter excerpt if the model context is insufficient. Protected paths, obvious secrets, links and cloud placeholders are rejected. No content indexing, file modification tool or automatic upload. File answers can still be wrong. Select only non-sensitive material.
- **Startup and touch.** A second update could lose an inherited native selection when the previous rollback journal was replaced. 0.9.8 verifies the compatible selection and preserves the rollback choice. Startup stays on the worker, shows verification and loading, and retries a transient local connection on the same child before dispatch. No replay of a submitted request, larger context or weaker RAM checks. The owner's first-message failure has no diagnostic trace, so its cause remains unconfirmed. Low memory can still prevent startup. Close unused apps and choose **Retry local AI engine**. Swipe release tolerates narrow gaps between letters. Windows touch keyboard launch is optional and depends on Windows policy.

## Reproducible checks

All personal examples below use disposable profiles. No owner database or microphone was accessed. The candidate keeps one native CPU runner, llama.cpp b13171, Qwen3 4B Instruct 2507 Q4_K_M, four threads, 2,048 context and F16 caches. Ollama remains available for recovery. [Voice dependencies, revisions and verified asset hashes](https://github.com/BitsTested/Mia/blob/fab52cee18ac96adcc41f28c540f0e7f09e33d1b/mia_neural_voice.py#L45-L57).

[Memory replay](evidence/098-public/memory.jsonl) used SQLite and real desktop routing with a stub for free conversation. Three alternating runs per version saved 3/7 → 7/7 exact prior statements after restarts. Both returned 900/900 known direct lookups without neural calls. Median retrieval across the three runs ranged from 1.25–1.97 ms → 1.07–1.39 ms. Varying CPU load precludes a speedup claim. Tests also exercised invalidated confirmations, preference corrections, deletion, two profiles and failed writes.

[Isolated replay](evidence/098-public/asr-summary.txt) used the same PCM and Whisper base on a two-CPU Linux quota. Medians span the prepared recording to editable review. [Methods, licenses and rejected variants](../../qa/voice098/README.md). The earlier exploratory timing run overlapped other work and is excluded here.

| Speech group | Exact 0.9.7 → 0.9.8 | Word errors | Median seconds |
|---|---|---|---|
| Human English | 5/6 → 5/6 | 1 → 1 of 41 | 1.241 → 1.235 |
| Human Venezuelan Spanish | 6/9 → 6/9 | 6 → 6 of 73 | 1.422 → 1.382 |
| Human continuous code switching | 0/10 → 0/10 | 52 → 52 of 86 | 1.374 → 1.511 |
| Human clauses joined with a pause | 0/6 → 3/6 | 45 → 23 of 78 | 1.685 → 3.010 |

Both arms rejected one continuous mixed clip. “No entiendo nada” and “Está muy cansado” survived. On a joined example, 0.9.7 stopped at “What was that?” and 0.9.8 also retained “¿Cuánto tiempo hago de aquí a Santiago de Chile en tren?” Separated clauses take longer when both are decoded. Continuous code switching remains a clear weakness.

[Three local Qwen sessions](evidence/098-public/native-recall.jsonl) used the extracted package and the real four-thread engine with external sockets blocked in the Python harness. With a two-CPU Linux quota, the first neural turns after each deliberate restart took 19.04, 13.42 and 11.99 seconds including launch. These are slow cold turns. Each neural question used one request. No Qwen request was needed to save the canoe or to recall it on restart. The second session's model request included the synthetic name and Spanish color. Qwen replied “¡Leona! Bienvenida a este lugar, donde el azul siempre brilla más fuerte.” After explicit confirmation of a correction to green, a third session answered “La preferencia guardada es: verde.” The nickname prompt included “My nickname is Leo” and Qwen generated “Hey Leo, how’s it going?” The selected-file prompt contained the sample inventory and no profile record. The answer was “3 green mugs were confirmed in the shipment.” These examples establish the path to Qwen on these inputs only.

## Verification and delivery

- [Source 7c1ae15](https://github.com/BitsTested/Mia/commit/7c1ae15e71e2265c21828e26cc05035854b79ad5) · [Tagged application fab52ce](https://github.com/BitsTested/Mia/commit/fab52cee18ac96adcc41f28c540f0e7f09e33d1b) · [Build manifest](evidence/098-public/package.json)
- Git tree `69a49a03a2b85e15a6dee6cfafb4263994fe9973`. The updater uses GitHub's ZIP of the pinned commit and verifies the extracted tree. The [separately reproduced](https://github.com/BitsTested/Mia/actions/runs/53192262358) attachment has 134 files and 17,494,189 bytes. SHA-256 `ca6fffcac52c5de55ebda6000f5ba87e2c4d397c2788d6ede5ef66b98fe46fab`. GitHub can regenerate its own archive with different container bytes.
- [Offline Linux transaction](evidence/098-public/linux-offline.json) rejected a false tree, verified owner, guest and shared backups, and restored the original files. All 54 assets matched the previous release. [Windows preflight](evidence/098-public/windows-preflight.json) used the actual 0.9.7 ZIP, hosted setup and a controlled update offer. [Windows regression and actual desktop](https://github.com/BitsTested/Mia/actions/runs/53191890668) included the packaged app, synthetic profiles, real native inference, interruption, recovery and offline restart. Windows Python 3.12 reported 1,189 passes and five skips. Local Linux Python 3.12 reported 1,193 passes and one skip. Both passed 11 Node checks.
- Early checks found a Spanish personal-calendar boundary wording regression. We restored the distinction. A local Tk run under concurrent load skipped a walking frame. The serial rerun completed the animation, microphone review, rollback and both scaling checks. A headless Linux job lacked Tk for synthetic events. Its test fixture supplies only the missing exception type and the [rerun passed](https://github.com/BitsTested/Mia/actions/runs/53192082286). The legacy Windows job put readable test documents under protected AppData. The positive fixtures now use the runner's accessible scratch directory. Production filtering stays in place. Superseded and unrelated legacy experiment jobs were stopped. No old cognitive score is used as an owner-alpha result.

## Windows timings

The matched comparison ran the released 0.9.7 app modules and the installed 0.9.8 modules sequentially on **the same hosted machine**, each with fresh synthetic profiles, identical verified weights and one new runner. These are short samples. [Baseline](evidence/098-public/windows/matched-097.json) · [Candidate](evidence/098-public/windows/matched-098.json)

| Measure, in seconds | 0.9.7 | 0.9.8 |
|---|---:|---:|
| Runner initialization alone, one launch | 1.730 | 1.782 |
| First question after initialization | 3.493 | 3.889 |
| Warm median to complete text, five prompts | 3.399 | 4.027 |
| Warm maximum | 6.008 | 6.651 |
| First internal text, warm median | 1.521 | 1.689 |
| Four synthesized test phrases to editable review, median | 1.189 | 1.108 |
| Same four phrase texts to prepared regional Dora WAV, median | 0.742 | 0.494 |

All six matched responses were identical, one call apiece. Every Windows 0.9.8 response in that short run was slower. The warm median difference was +0.628 seconds (+18.5%). The runs used a fixed order, so this is a regression signal, with no basis to promise a speedup. Dora rendered fresh recordings per version for those four recognition timings. Use the identical human PCM comparisons above for recognition accuracy. No physical speaker was used.

The [installed Windows worker](evidence/098-public/windows/worker.json) took 5.047 seconds to be ready including verification. The first worker question took 10.609 seconds afterward. Cancellation took 46 ms. Deliberate loss of the owned runner was followed by recovery. [Offline restart](evidence/098-public/windows/restart.json) also reached readiness in 5.047 seconds. All 22 targeted checks before and after restart were local reads. [Thirty consecutive real model turns](evidence/098-public/windows/soak.json) used one runner and 30 requests. Median completion was 5.320 seconds, p95 9.672 and maximum 10.172. Median internal first text was 0.819 seconds. Peak working set of the runner was 2,789.5 MiB. There were zero request failures. This measures stability and timing, without scoring the 30 answers for intelligence.

The [actual visible window](evidence/098-public/windows/window.json) displayed the star question's answer after 7.633 seconds. The maximum timer gap was 47 ms. [Regional Dora replay](evidence/098-public/windows/lab-preload.json) of a longer answer needed 6.084 seconds to prepare its first waveform. The sink simulated playback. There is no measured speaker onset, handheld battery, live geolocation or Radeon offload result.

[Reverse-order Linux control](evidence/098-public/paired_text.jsonl) used the same six questions with the extracted 0.9.8 package first and released 0.9.7 second. Each pair had byte-identical native completion payloads and answers. Each arm processed 532 fresh prompt tokens and 99 generated tokens. The warm medians were 10.072 seconds on 0.9.7 and 7.226 on 0.9.8. Median time outside the completion request was 12.5 ms and 11.7 ms respectively. The direction of the timing difference reversed. The earlier Windows difference therefore warrants tracking, but these comparisons do not demonstrate added prompt work or a consistent slowdown.

## Live delivery

The numeric [release](evidence/098-public/release.json) went live at 20:14 UTC on 1 January 2027. The public download and the unpublished draft both matched the local ZIP byte for byte. The [original 0.9.7 updater](evidence/098-public/linux-live.json) found the numeric version using the [live GitHub requests](evidence/098-public/linux-live.txt), rejected a deliberately incorrect tree, verified and applied the right one, then rolled back. The first isolated Linux test subprocess lacked the host's outbound proxy settings. Restoring its network settings for the public phase fixed the connection without changing the application. The [additional desktop workflow](https://github.com/BitsTested/Mia/actions/runs/53192645512) passed the accessible document fixtures, native layouts, legacy updater checks and real Windows shortcut launch.

[Live hosted Windows verification](https://github.com/BitsTested/Mia/actions/runs/53193488612) passed through the installed desktop's Check updates control using the public release list, tag resolution and codeload endpoint. [Recorded evidence](evidence/098-public/windows-live.json) identifies both versions, the verified tree, the observed GitHub ZIP SHA-256 and the successful restore. The application reopened with the existing native engine, answered a Spanish question with one CPU request, and showed its answer at 9.582 seconds. Owner and guest settings, shared memory, previously saved information and a new 0.9.8 test memory survived rollback. The hosted machine had about 10.55 GiB available, considerably more than the handheld’s historical headroom. This validates the installation path, without measuring the owner's device.

## Owner checklist

1. Use **Check updates**, confirm **0.9.8** opens, choose the right profile and confirm a known old fact. Check an existing voice preference and try a typed greeting on a cold start.
2. Tell MIA a harmless test fact, say “Commit this to memory,” close and reopen, then ask about it in the other language. Verify a correction, confirm deletion of the test entry only and check again.
3. Choose Auto. Try “Hi, how are you doing?”, “¿Cómo estás?” and one switch with a pause. Correct drafts before sending. Compare time to text with time until you actually hear the first sound.
4. Check the local day, zone and next holiday. Try a manual city and cached mode offline. Only try Windows location or IP lookup if comfortable with the permission prompt.
5. Browse a disposable folder and ask about one short test file. Try a swipe and the optional Windows keyboard. Close and reopen offline. Report the exact startup message, battery or plugged-in state and approximate delay if a failure returns. Keep private files and memory text out of diagnostic exports.

Scripts and results are preserved in [qa/recovery098](../../qa/recovery098), [qa/voice098](../../qa/voice098), and [the evidence directory](evidence/098-public). Use disposable profiles for these tests.
