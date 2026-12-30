# MIA 0.9.2 | 1E-F.5 physical acceleration protocol

Use this procedure only after independent review and separate Director authorization for a coherent physical candidate. Target the white ASUS ROG Xbox Ally, AMD Ryzen Z2 A, four cores/eight threads, integrated Radeon graphics, 16 GB shared RAM, Windows. Keep the Director’s 15 W battery preference and the existing system power configuration. [Integrated acceptance protocol](092_1EF_PHYSICAL_ACCEPTANCE_PROTOCOL.md)

## Candidate delivery and runtime rollback

1. Verify the source checkpoint, projected Git tree and canonical ZIP digest against the review report. Use the existing authorized application update or a recoverable separate validation account. Keep current user data, input and speech settings and the existing local Qwen model cache. Make the ordinary application backup before any eventually authorized installation.
2. Obtain the official Ollama 0.15.6 Windows x64 ZIP as a separate dependency. The pinned size is 2,058,847,382 bytes and SHA-256 is `f19fc8fab537746f96c38cbc6ee989980ce6dbd6c2d731563c496d0b899cbabb`. The importer verifies the full archive, selects the 11 Windows x64 CPU/Vulkan files, saves per-file hashes and stages the finished set beside the standard engine. The ZIP and its files are outside the application archive. [Official release](https://github.com/ollama/ollama/releases/tag/v0.15.6)
3. In MIA use **Stage Ollama 0.15.6 from ZIP** to import the ZIP from a local drive or USB. This stages only. Use **Try Ollama 0.15.6 for this session** to request evaluation. It verifies the stored files, ownership, live version and exact Qwen manifest. It never pulls the model. Both runtimes use the same Ollama cache.
4. The binaries are installed side by side. Trials switch one listener at a time. When an external Ollama owns the application port, keep that service running and record that MIA could not acquire the trial listener. Test MIA-owned operation in the authorized isolated configuration.
5. Use **Restore standard Ollama runtime** to switch back to normal runtime discovery and startup options. Restarting MIA also returns to its standard selection. The trial directory, shared model cache, users, preferences and current conversations survive the runtime switch. A failed candidate launch restores the previous selection and reports whether it is ready. Application rollback continues through the existing updater.

## Matched examinations

| Arm | Setting | Admission and measurements |
|---|---|---|
| Battery control | Standard runtime 0.12.11 with **CPU only · 4 threads**, 8192 context, standard instructions, standard batch | Use 15 W. Record model load, RAM headroom, thermal state, and CPU throughput, as well as ordinary chat, short ASR, keyboard and coordinated reply timing. |
| Candidate CPU | 0.15.6 session trial, four CPU threads and zero GPU layers, same power and inputs | Confirm owned listener and exact model. Keep standard prompt, context, sampler and answer quality. Run cap, successive bilingual replies, cancellation and immediate recovery controls. |
| Plugged in/docked GPU-first | Candidate runtime and **Docked Z2 A acceleration**, 37 layers requested, two CPU threads | Match plugged-in CPU control first. Require AMD Vulkan discovery, model and runtime identity, current external power and at least 6 GiB available RAM. Verify actual driver, runner generation, layers and GPU allocation. |
| Plugged in/docked hybrid | Candidate runtime and **Hybrid request · 16 layers**, four CPU threads | Keep the same eligibility rules. Record actual CPU and GPU placement, model residency, context pressure, ASR/TTS overlap and thermals. |
| Resource fallback | Drop external power or exercise the existing headroom guard with CPU data held separately | Confirm that the next turn uses the CPU fallback without replaying a prior answer. Record fallback event, actual placement and stable return to the keyboard. |

Run independently selected ordinary English and Spanish cases both cold and warm. Record prompt and decode tokens and time, lookup warm residency, time to first text and eventual complete reply, keyboard input, microphone review, speech readiness, audible start, total wait, cancellation outcome and correct language. Keep answer completeness and quality criteria identical. For physical results use at least five cold and ten independent warm samples per qualifying arm. Report sample size, median, P95 and worst observed response. The existing <1 s recall, <5 s short ASR and <15 s warm conversation targets apply. Capture shared memory/UMA, adapter and driver, thermal and power state separately from MIA's export.

## Exporting evidence

Choose **Inference performance → Save diagnostics report…** after each arm. This saves one local JSON file with application version/checkpoint, an export-time runtime and placement snapshot, and the most recent 24 measured worker events. Trial selection and rollback are recorded. An installed verified source manifest or a Git checkout provides the checkpoint. A raw extracted source directory can report a null checkpoint, in which case attach its verified projection report. The report excludes prompts, answers, transcript text, profile names, device identifiers and private paths.

Use the reported model phase timings and runner-generation changes when classifying cold/warm. The cache reuse count is recorded only when one cache-slot event is observed during the response. Static-prefix opportunity remains a separate field. Requested options and sampled placement do not by themselves demonstrate a GPU execution backend. The physical protocol still requires actual Radeon evidence, audible playback and input observations.

## Release gates

Artist-quality in-betweens require separately reconstructed near and far limb silhouettes, clean foot contact/passing poses, face and clothing continuity, alpha and registration, and independent four-direction native-scale review. All 40 original walking and 44 exercise frames remain the comparison baseline at the original size. V1 and V2 remain rejected. The full physical in-app updater lifecycle, performance and speech/input acceptance remain mandatory. No runtime binary, model weight or physical installation is included in this submission.
