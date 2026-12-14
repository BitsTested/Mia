# 1E-F.7 examination protocol

This is an engineering protocol for a later separately authorized examination. The current milestone runs remotely. Retain the verified 1E-F.6 installer and rollback protocol. [Baseline protocol](092_1EF6_PHYSICAL_PROTOCOL.md)

## Runtime comparison

Use the exact verified Qwen manifest and Ollama 0.15.6 on the base Ryzen Z2 A Ally. Keep the Director's 15 W handheld preference. Record driver, runtime ownership, actual Radeon backend, observed loaded layers and resident bytes, available RAM, temperatures and power source.

Compare under matched conditions:

| Arm | Initial target |
|---|---|
| 15 W handheld CPU | 8,192 context, zero GPU layers, four CPU threads, original CPU control |
| Adaptive on battery | Candidate asks up to 16 layers and four CPU threads after ownership, residency, headroom and battery admission |
| AC hybrid | Candidate asks 16 layers and four CPU threads when full offload lacks initial headroom |
| AC GPU-first | Candidate asks 37 layers and two CPU threads at higher headroom. Concurrent speech also needs a previously attributed runner and fresh headroom |
| Cache comparison | Match all other settings and compare f16 and q8_0 with verified Flash Attention and cache type. The latter is opt-in |
| Resource recovery | Exercise undock, low battery, RAM pressure, sleep/resume and lost ownership. Verify next-turn CPU or refusal as appropriate, preserved speech cancellation and a single answer request |

Mark a diagnostic window before each arm. Record cold and warm distribution separately and inspect exact output before counting samples. Measure full reply time and first prepared and audible audio separately with normal keyboard work. Read runtime diagnostics for attributed execution, not only the slider or display value. The signal from hosted CPU/ORT does not predict power, stability or speed of this device.

Keep the same profile, speech engine, text and confirmation behavior across arms. Log the processor and available memory throughout. Carry forward the separate updates and rollback checks, keyboard/touch timing, critical-content confirmation, and local memory isolation. Share only synthetic conversations and the bounded numeric diagnostic export.

## Animation and voice

Review the opt-in reconstructed loop and the original at the approved avatar size. Check alternating contact, passing gaps, arm swing, silhouette and alpha around both shoes, then exercise all 44 original cells. Review the actual native screenshots and GIFs at their labelled timing.

Give a native Venezuelan assessor blinded examples with ordinary Spanish, names, numbers, questions and code-switching from the existing voices and any independently licensed future candidate. Separately note whether Windows enumerates a feminine `es-VE` token. Measure selected voice initialization, warm synthesis and actual audible handoff on-device. Regional phoneme rules and a locale token cannot establish accent authenticity alone. [Remote visual and synthetic audio evidence](evidence/092-1ec/1ef7/)


## Follow-up physical sequence

After separate authorization, use the exact source recorded in the [latest validation](092_MOTION_REVIEW_VALIDATION.md). Start with the standard CPU control and finish a short ordinary English and Spanish turn plus follow-ups, each once by text and once from confirmed voice. Compare matched fresh questions in the optional compact and eligible adaptive arms. Include a correction spanning four turns and a longer context transition. Log full committed reply, first prepared audio, first audible sound, memory headroom, temperature, backend attribution and requested versus effective layers. Compare ordinary warm responses against the 60 s playtest gate and retain the under-15 s engineering objective separately. Keep synthetic identities and inspect complete responses before marking timing samples valid.

Before each arm, choose Inference performance → Mark diagnostic window. Collect the allowlisted report via Inference performance → Save diagnostics report. Keep unknown runtime counters marked as unknown. Exercise physical Mic, Stop while preparing and while playing, replay at 1×, 1.5× and 2× and typing during inference. Watch all four walking loops at native size for repeated abrupt contacts, then switch and stop under inference. Use a representative repeated conversation and monitor responsiveness and RSS. The separate official dependency, installer and existing memory verification remain governed by the baseline protocol. [Native comparison and hosted speech evidence](evidence/092-1ec/motion-review/)
