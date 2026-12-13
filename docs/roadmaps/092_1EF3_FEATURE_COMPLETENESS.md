# MIA 0.9.2 feature completeness after 1E-F.3

The integration branch is an engineering checkpoint. All three mandatory acceptance objectives remain open until the listed gates pass. The integrated application version file reports `0.9.0`. This work targets 0.9.2.

| Requirement | Disposition | Evidence and remaining gate |
|---|---|---|
| Performance and conversational intelligence | Release-blocking | Ordinary warm conversation below 15 seconds remains unverified. Preserve the complete model response and grade bilingual results before adopting an acceleration profile. |
| Four-direction walking | Release-blocking | The existing four-direction walking loops render. The required artist-quality additions remain open. Rejected V1 and V2 stay isolated. |
| Functional in-app GitHub updates | Physical validation required, release-blocking | Controlled fixtures cover installed version, approved newer release discovery, notice and consent, verification, installation, restart, interrupted or failed recovery and rollback. Director acceptance requires the full lifecycle on the physical Ally with an authorized candidate and controlled delivery. |
| Pinned conversational model and identity privacy | Remotely accepted | The verified Qwen GGUF and installed configuration remain in use. Public examination data uses synthetic profiles. |
| Direct identity and persistent memory | Remotely accepted | Exact offline regressions cover name and full birth date, English and Spanish recall, correction, conflict attribution, restart and isolated profiles. Physical latency remains a target. |
| Calendar and holiday awareness | Remotely accepted | OS date and project holiday rule regressions remain in the suite. |
| Natural bilingual explanatory answers | Remotely correctable | Prior accepted standard behavior retained. The guarded correction scored one complete, one partial and two failures. The stray prefix was reproduced in pinned Ollama and traced to an upstream slot race. Keep the experimental reasoning mode gated and validate the remaining semantic defects. |
| Stream isolation after a capped reply | Remotely verified safeguard, pending independent review | The application withholds the next provisional stream and rejected premature text in the scoped hosted bilingual run. That arm remains 43/44. Upstream runtime replacement needs separate acceptance. |
| Legitimate structured output and contamination protections | Remotely accepted | Regression checks cover requested structure, unsolicited/internal output, memory writes, identity boundaries, and truncation. |
| Standard CPU and automatic fallback | Remotely accepted | Existing defaults retained. GPU eligibility, power/headroom loss, stale state, and automatic CPU recovery remain covered by regression tests. |
| Native CPU and docked Vulkan/hybrid | Experimental | The native CPU comparison is isolated QA. Radeon backend binding, actual offload, relative latency and shared memory need physical observation. |
| Wider CPU batch and refined prefix | Rejected | Keep the standard batch and accepted prompt configuration. Lean remains experimental. |
| Short ASR and bilingual audible voice | Physical validation required | Capture actual microphone, noise, accents and critical-name/numeric error, first audible and completion timings. Prior CPU proxy median did not establish tail latency or accuracy on the device. |
| Coordinated text and audio, cancellation, draft and stale-turn protection | Remotely accepted | Desktop controls and software traces verify the tested paths. Real audio, thermals, touch responsiveness and duplicate-free overlap require physical validation. |
| Touch, swipe, X/B, docking and keyboard | Remotely accepted | Accepted integrated paths retained. Native touch latency, bilingual swipe accuracy and hotplug still require physical testing. |
| Exercises, dimensions and original artwork | Remotely accepted | Existing selection/next/stop and 44 approved exercise cells remain. All 40 approved walking cells retain 112 × 176 geometry, original pixels and original positioning. |
| V1 and V2 walking art | Rejected | V1 limb deformation. V2 blurred limbs and ghost shoes. Require independent review of reconstructed planes of motion and foot contacts. |
| Packaging and managed rollback | Remotely accepted | Canonical blob/mode/archive verification and exact Windows lifecycle evidence. Complete physical state preservation and approved delivery acceptance remain separate. |

See [validation](092_1EF3_VALIDATION.md), [worker handoff](092_1EF3_WORKER_TO_MANAGER_HANDOFF.md), and [physical acceptance protocol](092_1EF_PHYSICAL_ACCEPTANCE_PROTOCOL.md).
