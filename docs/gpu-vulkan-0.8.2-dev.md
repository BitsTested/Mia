# MIA 0.8.2-dev handheld inference acceptance

The development branch is `mia/gpu-vulkan-0.8.2-dev`. The reconciliation commit `64e2978428c2264096a431c600864b8b9491646a` combines cognitive head `d717f05e09026dbb4e0c5844cf0f048650928b05` and 0.8.2 sprite integration head `78e95107839693845af4f6fb12f3cf141d47c2ae`. It retains the approved arm, squat and road-bike atlases and the registered walks. Jogging, stationary cycling and wardrobe changes remain quarantined. The acceleration implementation is `dd6726ce2613cb85d8ae5ae6709a15398a768b8e`.

The retained model is Qwen3-4B-Instruct-2507 Q4_K_M. Ollama reports the model digest `0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0`, architecture `qwen3` and 36 transformer blocks. The tested runner reports a 37-layer offload ceiling including the output layer. The normal model, 8,192-token context and voice defaults remain in place. Profiles in this document are experimental. A physical Ally or Deck must pass before a new default is selected.

## Existing baseline

These results came from separate GitHub CPU proxy jobs at `a5c823ab3bc61e69cbcab64a6d5d47b7fbab3689` using Ollama 0.12.11. Both OS proxy jobs passed. All four real Qwen jobs failed their quality gates. [Actions baseline](https://github.com/BitsTested/Mia/actions/runs/47432697416)

| Prompt and context | First response | Subsequent median | Prompt tokens/s | Decode tokens/s | Pass / fail / review |
| --- | ---: | ---: | ---: | ---: | ---: |
| Full, 8,192 | 119.880 s | 48.132 s | 33.31 | 7.08 | 6 / 4 / 3 |
| Compact, 8,192 | 51.526 s | 25.215 s | 54.98 | 11.28 | 7 / 3 / 3 |
| Compact, 4,096 | 51.603 s | 26.030 s | 53.00 | 11.19 | 7 / 3 / 3 |
| Lean, 8,192 | 57.212 s | 30.977 s | 27.39 | 9.32 | 7 / 3 / 3 |

The three repeat failures were required number-only answers in English and Spanish and casual Venezuelan Spanish phrasing. The full prompt also failed the Spanglish prohibition. The baseline accepted some verbose answers that the current exact-format grader rejects. The current comparisons preserve the stricter grader and include an additional long-context corrected-recall probe. A change in pass counts requires inspecting the actual answers as well as the latency.

## Measured batch and prefix comparison

The live two-CPU-quota Linux proxy used the same Qwen digest at 8,192 context, Ollama 0.12.11, two threads, CPU-only, FP16 KV and Flash Attention disabled. Each batch setting ran three alternating trials. All 18 exact-output and bilingual probes passed. The engine reported 4.58 GB total resident model allocation and zero GPU allocation. Median and range are in seconds. Local software tests overlapped parts of the run. The ranges describe this shared CPU proxy and cannot be combined with the four-CPU Actions results above. [Raw local JSONL](benchmark-evidence/gpu-0.8.2-cpu-batch.jsonl)

| Workload | Batch 512 median (range) | Batch 256 median (range) |
| --- | ---: | ---: |
| Cold code reply | 107.147 (90.238–140.420) | 106.135 (102.985–108.670) |
| Warm identical reply | 2.032 (1.886–3.057) | 1.886 (1.711–1.991) |
| Warm changed bilingual reply | 26.659 (17.956–33.717) | 30.074 (25.483–35.909) |
| First HTTP text, changed bilingual reply | 23.041 (14.259–25.439) | 25.545 (22.548–27.921) |

Identical cached prompts dropped median prompt evaluation from 99.624 s to 0.337 s for batch 512 and from 97.562 s to 0.228 s for batch 256. Ordinary changed requests could not reuse that entire prompt. The CPU trial ranges overlap and the settings trade places across cases. These results leave the current batch default in place and point to cold prompt processing and time to first meaningful token as the remaining bottlenecks.

A live fallback smoke test requested Vulkan on the CPU proxy. Ollama ran all three probes successfully with zero GPU bytes and zero offloaded layers. MIA recorded the CPU fallback and the benchmark rejected the Vulkan configuration. The cold trial took 229.150 s. The monitor recorded CPU-only inference across all three answers. In a separate 4,096-context CPU preload smoke test, the model moved from unloaded to resident in 9.271 s without generating an answer. Neither measurement estimates a Radeon speedup. [Fallback JSONL](benchmark-evidence/gpu-0.8.2-cpu-vulkan-fallback.jsonl) · [Preload timing](benchmark-evidence/gpu-0.8.2-cpu-preload.json)

## Reconciled four-core proxy rerun

Both reruns used the legacy layout for baseline comparison, explicit CPU-only allocation, streamed timing and the stricter graders. All four configurations failed the quality gate in both runs. The earlier lean run reached a 17.151 s warm median. The pinned build measured 24.679 s with the same quality outcome. The variation is another reason to use repeated, same-device trials. [Initial Qwen rerun](https://github.com/BitsTested/Mia/actions/runs/47437172477) · [Pinned Qwen rerun](https://github.com/BitsTested/Mia/actions/runs/47438285505)

| Prompt and context on pinned build | First completion | Subsequent median | Subsequent median HTTP first text | Pass / fail / review |
| --- | ---: | ---: | ---: | ---: |
| Full, 8,192 | 66.148 s | 25.322 s | 23.203 s | 5 / 5 / 3 |
| Compact, 8,192 | 92.013 s | 46.353 s | 40.440 s | 4 / 6 / 3 |
| Compact, 4,096 | 52.238 s | 26.033 s | 22.629 s | 4 / 6 / 3 |
| Lean, 8,192 | 47.248 s | 24.679 s | 22.084 s | 6 / 4 / 3 |

The lean failures were both number-only answers, the exact session acknowledgement and Venezuelan Spanish phrasing. The compact failures also included the code-only recall response and the strict prohibition translation. Do not select a profile from latency alone when the output contract fails.

## Development QA

The testable download is pinned to `d913b8e2e56a4cfde119c0f5dc83318718ce878b`. Its public ZIP matched GitHub's Git tree and file modes. The original 0.7.2 application migrated to this exact source using its unmodified updater and reopened both synthetic profile databases. Rollback restored 0.7.2 while preserving the profile databases, language and voice settings, and markers in the Ollama, recognition and synthesis caches. Stable-channel discovery and install were tested with a simulated publication. [Pinned development ZIP](https://github.com/BitsTested/Mia/archive/d913b8e2e56a4cfde119c0f5dc83318718ce878b.zip)

- Local regression passed 276 Python tests with the Windows-only process-tree test skipped on Linux. Browser cognition passed 11 checks and the deterministic assessment passed 33 cases. Native Linux smoke verified progressive reply display, keyboard, approved animations, updates and rollback. The desktop worker test used synthetic stream and audio events to verify early speech ordering and preservation of the written reply after Stop.
- The first implementation commit passed hosted Windows and Linux desktop, both OS proxies, memory stress, Windows Ollama import and real neural voice synthesis. The exact download passed hosted Windows and Linux desktop and both OS proxy jobs, including the Windows process-tree regression. Physical speech onset, thermal behavior and GPU acceleration remain acceptance items. [Implementation desktop](https://github.com/BitsTested/Mia/actions/runs/47437172438) · [Managed runtime](https://github.com/BitsTested/Mia/actions/runs/47437172466) · [Neural synthesis](https://github.com/BitsTested/Mia/actions/runs/47437172449) · [Pinned desktop](https://github.com/BitsTested/Mia/actions/runs/47438285518) · [Pinned handheld](https://github.com/BitsTested/Mia/actions/runs/47438285505)
- Live Whisper failed the mandatory short and noisy Spanish cases. It also missed the exploratory code-switching cases. The live recognition workflow already failed on both parent branches. The native Qwen language baseline scored 7 pass, 3 fail and 3 review. Its bundled extended step reached the workflow’s 20-minute limit. The separate live recall jobs ran that assessment to completion and scored 15/16 with the compact prompt and 10/16 with the lean prompt. The compact case missed an exact session acknowledgement. The lean case also missed bilingual recall, corrected memory and Spanish origin questions. Strict live Qwen quality remains a release gate. [Recognition](https://github.com/BitsTested/Mia/actions/runs/47437172904) · [Live language](https://github.com/BitsTested/Mia/actions/runs/47437172637) · [Live recall](https://github.com/BitsTested/Mia/actions/runs/47437172587)

## Runtime evidence and control

- **GPU and RAM diagnostics** in the **Inference performance** menu reads Ollama's model allocation separately from its runner backend. A backend claim requires a recognized loaded-runner GPU weight placement, matching backend discovery and positive resident GPU allocation. A Vulkan request with a CPU-resident model is flagged as a CPU fallback. With an external engine, backend identification remains unknown unless the model is observed to be CPU-only.
- The diagnostic collector retains only recognized events, numeric fields and fixed labels in RAM. The collector discards raw engine text, which can contain filesystem paths and environment variables. Engine-reported allocation cannot substitute for a utilization trace. The benchmark reports device-wide AMD Linux GPU busy, temperature and power sensors where the kernel exposes them. On Windows use the Task Manager GPU engine graph, or the handheld's existing OS telemetry, alongside the JSONL report. Unsupported sensor values are absent.
- **Request Vulkan** and **Disable Vulkan** restart only MIA's existing child. If startup fails, MIA tries its prior launch configuration. If an inference has already started, MIA does not resend it. Use **Recover with CPU only** to set the next request to CPU and disable Vulkan for a MIA-owned child. An external Ollama remains under its existing manager.
- Runner-selected Flash Attention or KV options remain distinct from verified effective settings. A recognized context log can supply effective values. Accepted runner options alone leave effective values unknown. A benchmark with an unknown required attention or cache feature does not pass its automatic check. Compare each explicit layer request to its reported offloaded count before treating the setting as achieved.
- The experimental progressive text control updates one chat message. The optional early neural speech control plays at most one sentence group during inference, then sends the final remainder through the same configured neural voice. It preserves full written answers, interruption and visemes. A missing neural voice before playback can use the normal fallback for the full reply. An uncertain or interrupted playback cannot trigger a replay of that prefix. Windows fallback behavior and ordinary whole-reply speech retain their existing path.
- Opt-in launch settings are available under `MIA_PERFORMANCE=1`: `MIA_NUM_BATCH`, `MIA_KEEP_ALIVE` (1m, 5m, 20m or 30m), `MIA_STREAM_TEXT`, `MIA_STREAM_SPEECH` and `MIA_PRELOAD`. Preload is asynchronous, uses the same runner settings, runs once for a recognized MIA-owned service and requires at least 6 GiB of reported available RAM. It serializes neural I/O while deterministic turns remain available. Settings are enabled individually.
- The ordinary prompt prefix stays ahead of volatile conversation and memory evidence. The identical-prompt probe demonstrates runner reuse under a controlled cache hit. It does not predict the latency of a different prompt. There is no client-side answer reuse.

## Run the Ally comparison

Use the base white Xbox Ally with Python 3.12, the installed Qwen cache and an extracted copy of this exact development source. Close MIA during the isolated engine comparison to reduce memory pressure from a separate model. An externally managed Ollama can remain running. If it already has a resident model, wait for its normal retention period before measuring. Record the actual power mode and charger status. Keep the same context, room conditions and background workload for a comparison.

Run the one-trial smoke check first, then the controlled matrix from the source folder. If MIA normally uses an alternate model directory, supply it with `-Models`. If its installed executable differs from the one MIA detects, pass its full path with `-Ollama`.

```powershell
.\tools\benchmark_ally.ps1 -Suite offload -Configuration cpu,vulkan-auto -Trials 1 -Power '15W handheld'
.\tools\benchmark_ally.ps1 -Suite offload -Trials 3 -Power '15W handheld'
```

If your PowerShell policy blocks downloaded scripts, run the same smoke check directly without changing the policy.

```powershell
py -3.12 .\evaluate_gpu.py --target ally-z2a --suite offload --config cpu --config vulkan-auto --trials 1 --power '15W handheld' --output ally-smoke-15w.jsonl
```

The matrix covers CPU-only, automatic GPU, 8, 16, 24 and the detected model ceiling. It launches a private Ollama on a fresh loopback port per configuration and trial, reuses the existing model cache with pruning disabled and shuts down only its own engine process tree. The Windows benchmark uses a Job Object to prevent orphaned runners. JSONL is appended after each turn, including errors. Exit status 1 means at least one configuration failed a quality or backend check. Status 2 means the benchmark could not start. A cold trial means a fresh engine and unloaded runner. Windows file caching is left intact. Alternate trial order reduces drift. The repeated code and the changed bilingual prompt are different workloads and should be compared by case.

After choosing an offload candidate, use its measured layer count for the isolation sweeps. This example uses 16 layers. Use the same battery or charger condition for all commands.

```powershell
.\tools\benchmark_ally.ps1 -Suite cpu-threads -Trials 3 -Power '15W handheld'
.\tools\benchmark_ally.ps1 -Suite threads -Layers 16 -Trials 3 -Power '15W handheld'
.\tools\benchmark_ally.ps1 -Suite batch -Layers 16 -Trials 3 -Power '15W handheld'
.\tools\benchmark_ally.ps1 -Suite cache -Layers 16 -Trials 3 -Power '15W handheld'
.\tools\benchmark_ally.ps1 -Suite retention -Layers 16 -Trials 3 -IdleSeconds 330 -Power '15W handheld'
.\tools\benchmark_ally.ps1 -Suite offload -Configuration cpu,vulkan-16 -Trials 3 -Quality -Power '15W handheld'
```

The cache sweep isolates Flash Attention with FP16 first, followed by Q8_0 and experimental Q4_0 using Flash Attention. The thread sweep uses 2, 4 and 8 threads. Batch sizes are 128, 256, 512 and 1,024. Retention compares 5 minutes, 30 minutes, RAM/AC-aware retention and an explicit preload. An idle window over 300 seconds distinguishes short retention from the extended option. Run the strict quality battery against the candidate and its CPU control before selecting a winner. Repeat the controlled comparison at 4,096 context to test whether the memory savings are worth the recall trade-off.

The `profiles` suite defines battery 10W, balanced 15W and plugged-in candidates. Use one `-Configuration` at a time after setting the device to the matching existing manual mode. Supply the plugged-in limit you see in the handheld interface with `-Power`. The suite never changes the OS power mode, firmware, driver or GPU memory reservation.

### Steam Deck

In Desktop Mode, use the same benchmark with the installed Ollama and model cache. For the same candidate, repeat the Deck LCD and OLED trials at the same configured power mode. The Linux benchmark reads supported local sensors without requiring driver changes.

```sh
python3 evaluate_gpu.py --target steam-deck --suite offload --trials 3 --power '15W handheld' --output deck-offload-15w.jsonl
python3 evaluate_gpu.py --target steam-deck --suite cache --layers 16 --trials 3 --quality --power '15W handheld' --output deck-kv-15w.jsonl
```

### Candidate Ollama alongside 0.12.11

Use the managed 0.12.11 installation as the control. Ollama upstream added mmap for integrated Vulkan GPUs after the pinned build to avoid excessive shared-memory buffering, including a Windows AMD failure mode. Later versions also added AMD GTT usage for Linux iGPUs. The candidate is 0.40.21. Its Vulkan, Flash Attention and KV controls are present in the tagged source. Performance and feature activation on the two handhelds require measurement. [Windows iGPU change](https://github.com/ollama/ollama/pull/19640) · [Linux iGPU change](https://github.com/ollama/ollama/pull/13196) · [Ollama 0.40.21](https://github.com/ollama/ollama/releases/tag/v0.40.21)

Download the official Windows x64 ZIP only if you are testing the candidate runtime. Its published SHA-256 is `fa72024c5efea1161a595d09838e045f2a100feb8ab0c01f4d5b3c9d92c64130`. Check it with `Get-FileHash`. Extract to a separate folder and pass its `ollama.exe` using `-Ollama`. Use a new JSONL filename and repeat the same command with the same model cache and power mode. Keep the pinned engine installed so rollback is just selecting its path for the next benchmark. The installer and normal MIA launches still use the existing runtime.

## Desktop and physical acceptance

1. After a full computer shutdown and restart, open MIA with the existing shortcut. Run a clock query and recall a synthetic saved fact. Run an ordinary English request, a Venezuelan Spanish request and a Spanglish request with negation and a number. Repeat for at least three cold/start cycles and compare a sustained conversation at 15W.
2. Use **Inference performance → GPU and RAM diagnostics** after a neural response. Record backend, allocation, memory, Windows GPU engine activity and actual displayed power mode. For the Deck, use the sensor records if available. Compare the same configuration on battery and charger before changing production settings.
3. Enable progressive text and, separately, early neural speech. Repeat each sample with Dora and Claude. Confirm readable ordering, early speech boundaries, normal pronunciation, unduplicated playback, lip sync, throughput and touch keyboard responsiveness. Speak a second reply and use **Stop talking** during the first sentence and during the rest. Check that the written reply stays complete and the next prompt works. Verify Windows fallback independently.
4. Use a local screen recording with system audio for the same synthetic prompt across configurations. Mark Send, first meaningful displayed text, first audible spoken word and end of speech. The difference in timestamps is device evidence. **Performance timings** gives HTTP first text, first Tk render and first playback-ready when available. Desktop render and playback-ready estimates do not establish screen paint or audible onset. The isolated JSONL harness records HTTP first text and leaves display and audible time empty.
5. Save the synthetic JSONL, test notes and test timestamps. During review, check strict format and bilingual intent, saved-fact retrieval, profile isolation and excessive heat or noise. Compare warm **changed** prompts against the under-30, under-20 and under-10 second engineering goals. Avoid choosing a configuration based on the best individual trial.

## Rollback

Restore startup runner and prompt settings from **Inference performance**, turn off the two streaming trials and disable Vulkan for a MIA-owned process if desired. Remove opt-in environment settings before restarting. To stop using a side-by-side candidate, omit its explicit executable and retain the existing packaged runtime. Exit the isolated benchmark with Ctrl+C if needed. Completed JSONL records remain in the output file.

The development branch is an exact source download and does not enter the stable in-app update channel. Keep the production installation and its model/profile directories in place. Use **Restore previous Project Mia version** for an in-place update that has an application backup. Do not uninstall the current app for this engineering test. Use a synthetic profile for acceptance to avoid exposing personal memory in reports.
