# MIA 0.9.5 · Worker to management · Automatic Radeon startup · 17 December 2026

**Disposition.** Retain automatic Vulkan discovery and guarded offload in the managed base Xbox Ally candidate. The Director wants no manual enable step. The Director authorized early publication of [MIA 0.9.5](https://github.com/BitsTested/Mia/releases/tag/v0.9.5) on the regular update channel for physical testing. Actual Radeon execution, available shared memory at cold launch, sustained bilingual quality and latency on the owner's hardware remain open.

## Checkpoints for review

- [BitsTested/Mia · mia/095-performance-recovery](https://github.com/BitsTested/Mia/tree/mia/095-performance-recovery)
- [Radeon controls and compact hybrid policy · d348d2252ded4711c2700eaa118f32933609cea8](https://github.com/BitsTested/Mia/commit/d348d2252ded4711c2700eaa118f32933609cea8)
- [Headless worker test · 5b33e2081c9109419b937fc143475351d2c3d4a1](https://github.com/BitsTested/Mia/commit/5b33e2081c9109419b937fc143475351d2c3d4a1)
- [Packaged application · d53717296b456734664fc4b4b40e536d349d085f](https://github.com/BitsTested/Mia/commit/d53717296b456734664fc4b4b40e536d349d085f)
- [Startup proof and failed stress test · 7fc51d0320ef2fc89088acd27e25e171b11bbb2b](https://github.com/BitsTested/Mia/commit/7fc51d0320ef2fc89088acd27e25e171b11bbb2b)
- [Final QA · e985a958125d032b5f679fd4c16537c9363bfa10](https://github.com/BitsTested/Mia/commit/e985a958125d032b5f679fd4c16537c9363bfa10)

[Technical validation and physical procedure](095_VULKAN_VALIDATION.md) · [Seven packaged starts](evidence/095-vulkan/default-launch.json) · [CI](evidence/095-vulkan/release-ci.json) · [Prior efficiency handoff](095_EFFICIENCY_WORKER_TO_MANAGER_HANDOFF.md)

## What changed

1. The managed RC73YA path already requested Vulkan at launch. After CPU recovery, controls could leave `num_gpu=0` even when the engine restarted with Vulkan enabled. The controls now restore the per-turn checks. A verified fresh process can recover from a CPU-only failure without clearing a previous GPU fault. No user turn is replayed.
2. The default uses one pinned Qwen3 4B Q4_K_M model on the MIA-owned 0.15.6 runtime. In seven clean worker launches from the Windows review archive the real child had `OLLAMA_VULKAN=1` before the first chat. No external enable flag, performance preset or menu action was needed. Under simulated readings the first requests included 37 layers on roomy AC, 16 on compact AC or eligible battery, and zero under pressure. The real Linux control found no GPU and answered on CPU. Never present these tests as a physical Ally result.
3. A 2,048-context hybrid path preserves the full response allowance when it fits and checks both physical and commit headroom. A verified unchanged compact runner can stay resident without claiming CPU model bytes as free. The diagnostic now distinguishes disabled discovery, missing or ambiguous adapters, CPU fallback and positive placement after a completed request. A crashed software runner still reported graphics bytes, which demonstrates why that distinction matters.
4. CPU fallback honors restricted process affinity. The unrestricted base Ally still uses four CPU threads for CPU and hybrid requests and two for the automatic 37-layer profile. The code changes no power settings, drivers, artwork, model weights, profile schema or updater behavior.

## Results and limits

- [Windows tests](https://github.com/BitsTested/Mia/actions/runs/49998837079/job/154119919679) passed 714/714. Linux passed 713 with one Windows-specific skip. Browser core passed 11/11. The targeted 0.9.5 suite passed 108/108, including 17 new checks. The original missing-Tk failure and subsequent repair are recorded.
- [Software Vulkan](evidence/095-vulkan/software.json) loaded 0, 16 and 37 layers with Flash Attention disabled. Two automatic Flash probes returned HTTP 500. All detections remained excluded from hardware attribution. The 2,048 hybrid allocation was 423.26 MiB smaller than the 4,096 allocation in that lab control. Physical peak memory, thermal behavior and latency benefit remain unknown.
- On a two-vCPU Linux quota, a four-thread CPU request timed out after 180.045 s. With three logical CPUs in the child's affinity, the final build automatically selected two threads. English completed in 22.625 s cold and Spanish in 24.605 s warm. The English advice was incomplete and the Spanish answer made an incorrect claim about condensation. [Actual answers and timings](evidence/095-vulkan/desktop-fallback.json).
- The first final Windows run stopped on an allocation status read during its eight-thread stress case. The same job completed on a different host on retry. The eight-thread case still took 80.554 s cold for one token. All four final workflows concluded successfully. In the retry, Windows requested Vulkan on 19 of 19 native turns, discovered no Radeon and ran 0/37 layers on GPU. CPU full text took 4.941 s cold and 5.571 s warm median, with p95 and maximum of 10.652 s over 18 warm turns. The 19 questions and answers matched the earlier reviewed record exactly, with 7 full passes, 6 partial and 6 failures.
- Controlled stock 0.9.4 desktop update, restart, two test profiles, settings, local model fixture, restoration and relaunch passed on Windows and Linux. All 50 sprite files matched. [Delivery evidence](evidence/095-vulkan/delivery/verified-kit-audit.json). The application SHA-256 is `44d67a87a81d4390614567e491d750c8c5bdf68ab9e02b742dc2b6bf14e54ae6`. Use projection `63d6689026f9d22a801f4577c9eb5434d526970f` with bridge `47ff99d6713865fe7d0257fecca2f65323efad5c` for review. Release 485504045 targets the verified bridge and contains exactly the tested application asset 894715589.

## Public release checkpoint

At 08:18:01 UTC on 17 December 2026, GitHub published [MIA 0.9.5](https://github.com/BitsTested/Mia/releases/tag/v0.9.5) as the latest release following explicit Director confirmation. The [staging record](evidence/095-vulkan/delivery/github-staging.json) and [live update and rollback verification](evidence/095-vulkan/delivery/github-live.json) identify the same application. The numeric tag resolves to compatibility bridge `47ff99d6713865fe7d0257fecca2f65323efad5c`. The application and source projections remain separate.

An isolated hosted Linux 0.9.4 desktop found the real update through **Check updates**, fetched both components from GitHub and reopened 0.9.5. **Settings → Restore previous version** returned to 0.9.4. Two synthetic profiles, preferences, model marker, local file and sprite checks passed. No branch was merged and no owner installation took place. The Director authorized early delivery without declaring physical or semantic acceptance.

## Exact recovery point

The first missing acceleration result is an actual Radeon-backed completed reply on the base Ally. Under separate authorization, check for a matching runner, positive offloaded layers and GPU allocation immediately after a normal first launch. If discovery or admission fails, preserve that specific diagnostic before changing anything. Independent of the hardware gate, retain the bilingual correction and physical reasoning defects for review.

Keep the performance-only freeze and the prior bilingual failures. Use a single Director-led hardware examination on the white Z2 A with 16 GB shared RAM. Compare plugged-in and stock 15 W battery operation. Capture the pre-load free memory and commit limit, observed Radeon runner identity, actual offloaded layers and GPU bytes, compute activity and cold/warm completion. Preserve CPU fallback. Test speech, cancellation and data-preserving rollback. Require credible answers and reliable ordinary replies under 60 seconds before marking hardware acceptance complete.
