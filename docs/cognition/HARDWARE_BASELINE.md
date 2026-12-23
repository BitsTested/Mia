# Hardware baseline and bounded profile trials

**Status** — Experimental, offline, outside the installed app. Release and Director playtesting remain on hold. No new physical measurement or system setting change.

## What actually ran

The [prior physical export](../roadmaps/evidence/095-ally-correction/physical-counters.json) is the only owner-device evidence used here. The reference is the white RC73YA with Ryzen Z2 A, four cores and eight threads, nominal 16 GB shared RAM, Windows 11 x64 and a preferred 15 W operating point. Reported OS-visible memory was 10,413,916,160 bytes. The difference from installed capacity has no confirmed explanation. Vulkan discovery succeeded and the CPU handled the work with 0 of 37 layers offloaded.

| 0.9.5 on battery | Available RAM / commit bytes | Context | Fresh tokens | Outcome |
|---|---|---:|---:|---|
| First request | 4,047,654,912 / 15,128,346,624 | 2,048 | 63 | First text 6.42 s, complete text 7.917 s, playback ready from input 25.750 s |
| Matched evidence | 1,875,775,488 / 11,078,361,088 | 8,192 | 1,974 | Changed runner, retained zero tokens, timeout at 180.032 s |

The second prompt included 3,218 environment bytes. This instrument deliberately keeps raw hardware inventory out of dialogue. Diagnostics should inform only the narrow operational fact that an authorized request needs.

The [new hosted inventory](evidence/device-hosted.json) ran on Debian 13 x86-64, AMD EPYC 9V74. The environment reported three logical CPUs, an affinity count of three, two CPU equivalents of cgroup quota and an 8 GiB cgroup memory ceiling. Linux OS-visible and available counters differ from the cgroup limit. Neither the model name nor host RAM predicts this process's allocation. Windows commit, power state and model backend were unknown in this standalone probe. No benchmark on this host establishes physical 15 W performance.

## Local probe

From the repository root in the isolated research checkout, run the following for a read-only report on stdout.

```sh
python -m cognitive_lab.device --detailed --profile balanced
```

The [implementation](../../cognitive_lab/device.py) reuses the existing firmware, graphics, battery, memory, commit and app-volume probes. Detailed mode adds Windows processor topology, build, power scheme category, CPU clock limits, driver package hints, DXGI adapter capacities and system Vulkan loader file presence. On Linux it reads bounded topology and cgroup v2 counters. A small open/read measures the cost of reading the module itself. Its cache state is uncontrolled. No sustained disk benchmark is implied. No model launch, port scan, network call, microphone access, file writes, profile read, serials or paths are requested by the probe.

Unobserved measurements stay null. A driver package can outlive a device. A loader file cannot establish a working Vulkan driver. Shared DXGI capacity is a limit that overlaps physical memory. It cannot fund an allocation. Windows adapter budget requires a separate trusted, fresh observer for the actual runner. Neither a CPU frequency cap nor the Windows scheme identifies thermal throttling, TDP or handheld power mode. NPU operator support, thermals, GPU activity and electrical power remain unmeasured.

Pass an owned runtime sample to `snapshot(runtime=report)` for selected discovery, allocation and layer counters. It excludes logs and personal context. Positive placement still leaves GPU activity unknown. Claiming acceleration requires matched, stable local model runs with positive placement, time-aligned compute on the owned runner, preserved answer quality and better latency. The prior [paired evaluator](../../qa/architecture/layer_trial.py) defines the separate evidence gate.

## Profile behavior

`plan(name, report)` emits hints for optional workspace bytes, retention, CPU threads and a **ceiling**. Never send a ceiling directly as a model option. The preferred compact context is 2,048 tokens. Preserve mandatory input and output allowances. Background work and overlapping speech remain off. Profile values are experimental choices without measured target-device benefits.

| Request | Optional workspace bytes | Retention hint | Maximum trial layers when eligible |
|---|---:|---|---:|
| battery | 512 | 5m | 4 |
| balanced | 768 | 5m | 16 on AC, falls to battery profile off AC |
| plugged | 896 | 20m with ≥6 GiB headroom on AC, otherwise 5m | 37 on AC, falls to battery off AC |
| reduced | 384 | 1m | 0 |
| diagnostic | 768 | 5m | 0, explicit CPU control |

Unknown or inconsistent Windows RAM or commit, headroom below 3 GiB, uncertain power or battery below 35% select reduced mode. The base CPU target remains four threads. A restricted process can request fewer. The advisory and the managed trial serve separate roles. The CLI never dispatches inference. The hosted neural harness is independently CPU-bound.

For an authorized controlled trial only, attach `make_policy(name, host, observe, notify)` to the local adapter's request policy. Supply trusted host identity and an observer returning the live owned report and pinned inventory. Select another profile with `policy.select(name)` under the engine gate between turns. A switch cannot reset failure quarantine. The policy preserves a matching CPU runner's batch as available RAM falls after load. Explicit unload and output budgets are unchanged. The adapter can use the plan's separate retention hint before constructing a request.

The existing bounded trial still enforces owned model and listener checks, one eligible integrated device, fresh adapter headroom, full prompt budgeting, placement checks and power-sensitive reserves. Even two layers require at least 5.625 GiB available RAM on AC or 6.625 GiB on battery plus 6 or 7 GiB available commit respectively, and 704 MiB verified free on the adapter. No installed RAM, GPU allowance or resident model size is added back to free RAM.

[Thirty synthetic decisions](evidence/device-profile-fixtures.json) used five profiles, two power states and three memory pairs. With either historical memory pair and optimistic remaining cold-start conditions, all **20 of 20** decisions stayed on CPU. The 8 GiB free synthetic control allowed at most four layers on battery, and up to 37 on AC in plugged mode. These are requested options in fixtures. No GPU job ran and no speed or safety benefit was measured.

## Reproduction and remaining verification

```sh
python -m unittest discover -s tests -p 'test_lab_device.py'
python -m unittest discover -s tests -p 'test_bounded_layer_trial.py'
PYTHONPATH=. python tests/test_lab_device.py
```

Hosted result — nine new tests and six existing bounded-layer tests passed. The last command emits the synthetic grid on POSIX. Verification used the real adapter with a simulated response, synthetic runtime transitions and a Linux inventory. Windows native probes, usable NPU capabilities, storage under workload, accurate thermal and power telemetry, authoritative per-runner adapter budget, compute activity, battery transitions under load, and actual safe acceleration remain open. Keep CPU fallback and the release hold. No firmware, driver, power plan, user installation or stable-channel action is required.
