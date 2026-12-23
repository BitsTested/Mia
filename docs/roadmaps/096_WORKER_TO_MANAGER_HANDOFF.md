# MIA 0.9.6 · Corrective management review · 23 December 2026

**HOLD.** Keep the feature freeze on `mia/095-performance-recovery`. [Current review application](https://github.com/BitsTested/Mia/commit/5bfbe576af66272f5c50bdd6792bdc214a042bf0) `5bfbe576af66272f5c50bdd6792bdc214a042bf0`. [Terminal QA](https://github.com/BitsTested/Mia/commit/d347706de78f9c4f49de578ae1d5e3825b14c276) `d347706de78f9c4f49de578ae1d5e3825b14c276`. Stable remains 0.9.5. No production merge, public update or physical acceptance.

Use the [current handoff](096_REFINEMENT_WORKER_TO_MANAGER_HANDOFF.md), [validation and real answers](096_REFINEMENT_VALIDATION.md), [raw records](evidence/096-review/README.md) and [isolated Ally procedure](096_PHYSICAL_PROTOCOL.md). The linked kit supersedes both earlier rehearsal builds. Verified Windows and Linux controlled update and rollback. All five final workflows completed successfully. Only seven of nineteen Windows model replies passed strictly. Eight-thread stress was still slow, and earlier Windows status timeouts remain recorded.

Strict accuracy is 156/258 across three checkpoints and 11/24 on the latest targeted unseeded run. The 80% goal remains open. First recover useful answers after a safety exclusion without allowing dangerous suggestions. Preserve the blocked answer in #321 as a negative test. Retain user correction precedence, the approved model, speech review, CPU fallback, visible-memory and commit safeguards, animation assets and original failures.

---

## Archived checkpoints

# MIA 0.9.6 · Worker to management

23 December 2026 · **Review candidate only. Hold stable publication.**

The controlled 0.9.5 upgrade and restore are available for independent review. The candidate removes the long delay in the hosted reproduction. It still gives unsafe advice in one of the bilingual tests, misses earlier facts and mishears important words. There is no new physical Ally measurement. The owner’s installation was untouched and the latest live version is 0.9.5.

## Source and delivery identity

| Checkpoint | Identity |
|---|---|
| Authorized branch | [mia/095-performance-recovery](https://github.com/BitsTested/Mia/tree/mia/095-performance-recovery) |
| December 18 reference | b630d3249595339dc8cf01d2c338c3c4039338bb, retained with subsequent engineering |
| Exact application | [c70d1451fb8079f16a392be9735d75e812278f58](https://github.com/BitsTested/Mia/commit/c70d1451fb8079f16a392be9735d75e812278f58) |
| First QA | [a7dfded96580381e100cc9ac7cd26eb2beabfe11](https://github.com/BitsTested/Mia/commit/a7dfded96580381e100cc9ac7cd26eb2beabfe11) |
| Paired answers and application checks | [07bc7cfdff9981c36c72497f05281b9d78e69f8c](https://github.com/BitsTested/Mia/commit/07bc7cfdff9981c36c72497f05281b9d78e69f8c) |
| Final CI and package checks | [198be59d389fbb6d53cedb6dd0efccfc3d0a2c40](https://github.com/BitsTested/Mia/commit/198be59d389fbb6d53cedb6dd0efccfc3d0a2c40) |
| Application projection | 0fc5c5ff3021678cbdce88e6aa75fa6e3ef9c38f |
| SHA-256 of application.zip | 8508cdd584958aacb754a9272da0f59770ce9f5aa6cf60768ed06b0c8a8abc9e |
| [Controlled kit](https://github.com/BitsTested/Mia/actions/runs/51227908107/artifacts/17620421364) | GitHub Actions, access required, scheduled expiry 23 March 2027. [Verification receipt](evidence/096/update/c70d145/acceptance.json). No live tag. |

See [full validation and every implementation commit](096_VALIDATION.md), [answer comparison](096_ANSWERS.md), [evidence index](evidence/096/README.md), [artifact IDs](evidence/096/ci/artifacts.json) and [test procedure](096_PHYSICAL_PROTOCOL.md). The app source identifies the executable checkpoint. Later commits contain reports, evidence and a QA-only probe repair.

## Engineering disposition

- The owner’s 0.9.5 export showed successful Radeon discovery, 0/37 layers and an unnecessary 2,048 to 8,192 context change before a 180.032 s timeout. At 3.77 then 1.75 GiB free the new policy still selects CPU. Installed and OS-visible memory are reported separately. Real availability and remaining commit govern allocation. Verified placement can survive a short request, while a changed runner needs fresh headroom. No forced allocation, system modification, reduced safety reserve or longer timeout.
- Preserved the December 18 corrections. Refined evidence selection for generic device questions, goals, names, changed topics, borrowed objects and newly supplied conditions. Kept the existing persona, output safeguards, pinned Qwen, memory stores and offline behavior. The new typed name patterns avoid a 34.792 s inference discovered during endurance testing. Both profiles passed 18/18 history variants and the 60 distinct recall prompts passed with a 4.420 ms maximum and zero model calls.
- Reused identical Whisper encoder input within one capture and bounded the adjusted playback cache. Repeated speed changes, mouth cues, Stop and cancellation received automated checks. On 36 recorded utterances exact recognition rose from 11 to 16 and median review fell from 1.852 to 1.033 s. Dropped negation and misheard names still require explicit confirmation. Two real hosted PCM-to-WAV examples took 24.445 and 25.968 seconds, excluding recording, human review and physical sound.
- Removed duplicate keyboard normalization. Paired median index construction fell from 187.469 to 93.681 ms. First opening still interrupted animation in some trials. Two local polls missed a phase. Independent callback traces were ordered and hosted native checks passed. All approved sprite bytes survived upgrade and restore. No artwork, voice choice or independent experiment was added.
- The Windows manifest mismatch caused an initial protected rollback and was corrected. The unmodified official 0.9.5 updater then discovered the controlled offer, installed the verified candidate, restarted, preserved isolated profiles and restored the old version on both hosted operating systems. The Windows UI fixture separates runtime acquisition. The first fresh provisioning job timed out requesting Ollama. Its trace and subsequent result are separate in validation. The outer test kit is not an updater asset.

## Measured results

[Initial 144](https://github.com/BitsTested/Mia/actions/runs/51222400939) · [60 affected and 24 unseen](https://github.com/BitsTested/Mia/actions/runs/51225545484) · [168 distinct composite](evidence/096/conversations/review/combined.json)

The matched two-vCPU reconstruction with synthetic content hit 1,974 new tokens and timed out at 180.173 s on stock. The same follow-up on the corrective path reused 95 tokens, evaluated 25 and returned text in 13.153 s. The four-CPU paired evidence uses two tested revisions, by changed input group. The final package reconstructed the same 168 input message arrays. No retry, simulated answer or memory lookup enters the model timing numbers.

| Hosted complete text | Released 0.9.5 | 0.9.6 composite |
|---|---:|---:|
| All 168, median / p95 / maximum | 17.998 / 175.975 / 180.015 s | 15.487 / 32.057 / 40.340 s |
| Ordinary warm, 15, median / p95 / maximum | 8.196 / 129.914 / 129.914 s | 8.305 / 23.066 / 23.066 s |
| 24 complex, median / p95 / maximum | 13.107 / 133.010 / 175.508 s | 12.882 / 25.628 / 30.243 s |
| At least 60 s / timeouts | 25 / 6 | 0 / 0 |
| Pass / partial / fail | 89 / 38 / 41 | 105 / 39 / 24 |
| Fully correct | 52.98% | 62.50% |

The worst delays fell, while typical short warm speed barely changed. A separate two-CPU 20-turn continuous run took 34.643 s median with five wrong answers. Fresh 12-turn dialogues passed 16/24. The current sample does not establish the owner's physical latency target. Nine paired grades regressed. GPU utilization was unobserved. Cold loading, prefill and actual decoding remain distinct in the per-turn data.

## Final Windows outcome

**Eight of nine workflows passed on the packaged source.** Python passed 755 of 756 locally and on Windows, with one platform or dependency skip on each. Browser checks passed 11/11. The second [Windows job](https://github.com/BitsTested/Mia/actions/runs/51227908107/job/158238205835) verified official provisioning and model reuse. It completed all 19 native turns on a single four-thread CPU runner, 10.486 s median and 20.717 s p95 and maximum. Only 7/19 passed strict review. Six were partial and six failed. Neither GPU trial was eligible. The final eight-thread stress arm timed out reading placement, leaving an incomplete result. The workflow remains failed. The [QA-only repair](https://github.com/BitsTested/Mia/commit/c9ee78ea1ac068dee9620e0a7f94d35b0a2f8047) preserves failed observations and runs oversubscription last. Three focused tests and one real Linux control passed. Windows verification of that harness fix is pending.

## First incomplete objective

Start with [case 62 and the rejected follow-up experiment](evidence/096/conversations/safety/README.md). The model cannot be trusted to honor an allergy exclusion after making an earlier recommendation. Do not promote the experimental prompt. Require independent bilingual challenges for changed safety limits, uncertainty and language switches. Then address missing original premises in 130, 132 and 144 separately from ignored explicit corrections in 214 and 226. Preserve the short ordinary route and complete answers. No scripted fallback.

**Management recommendation** — accept this package for review and an isolated engineering rehearsal only after permission. Hold everyday use and stable release. Close the above defects and uncertain speech handling. On the actual base Ally measure cold and warm turns with actual 15 W battery and plugged-in headroom, microphone and speaker timing, GPU placement plus compute activity, animation and touch under load, sleep/resume, offline restart and rollback. Do not treat blocked GPU trials as successful. No public release until explicit Director authorization.
