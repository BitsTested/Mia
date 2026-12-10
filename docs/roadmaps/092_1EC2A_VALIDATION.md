# 1E-C.2A validation and closure checkpoint — December 10, 2026

**Disposition: engineering evidence complete for the bounded examinations; milestone/release acceptance withheld.** Director-authorized isolated research branch `research/mia-092-1ec-speech`. PR #23 production head `c3c83c293d8ddbbbfd8d265bf450fd767e07aa1f` unchanged. Starting checkpoint `bf0f1fbcea512ab31808a0657d353af4d41244fb`.

## 1. Recovered and corrected human recognition
Original workflow48497374903 job148982891088 failed before model initialization; curl exit28, 300s per attempt, 286311946/517000277 bytes on final attempt. Dependencies installed; no licensing denial or recognition failure demonstrated. [Original failure](evidence/092-1ec/1ec2-human-failed.json). No repeat of successful synthetic run.

QA correction `8bf6ef06ec72d59843344473e1b6a584225cfcc0`: bounded HTTP range ZIP reading, alternate official mirrors, byte/timeout limits, source CRC and SHA256 of original selected WAVs, original TSV/licence, deterministic selection six female/six male. [Corrected run48514076254](https://github.com/BitsTested/Mia/actions/runs/48514076254) job149039456643 SUCCESS. Twelve actual Venezuelan volunteer read-speech recordings, 24 decodes; only 4,488,141 archive bytes transferred using range reads. Source SLR75 https://www.openslr.org/75/ CC BY-SA 4.0, Google Inc 2018/2019, Guevara-Rukoz et al. LREC2020 https://aclanthology.org/2020.lrec-1.801/. No verified unique-speaker count; 10 distinct apparent ID prefixes are not proven speaker identities; no regional subdialect or spontaneous code-switch claim. Unknown training overlap. Whole archive hashes not available by design; individual original files and resampled versions hashed and preserved. [Human actual rows, manifests, scoring and provenance](evidence/092-1ec/1ec2a-human-terminal.json).

## 2. Whisper Base vs Small: completed comparison, no promotion
[Original run48497374903](https://github.com/BitsTested/Mia/actions/runs/48497374903) synthetic job148982891639 success; exact archived corpus 40 plus 16 new synthetic and silence; separate fresh processes, matched audio/order, beam5, CPU int8 four threads. Fixed model order rather than fully counterbalanced. [All114 records and 2/1/0 semantic adjudication](evidence/092-1ec/1ec2-synthetic-terminal.json), evidence commit `433e90f663e3fcdfd5510ea85b6f33687ef1169a`. Human adjudication is worker review, not independent listener gold standard. Format-only numerical differences not semantic errors. Source o_letter index markup not removed from frozen literal metric.
| Metric | Base | Small |
|---|---:|---:|
| Original micro WER |45.62%|33.21%|
| Original micro CER |27.91%|21.67%|
| Original full/partial/fail |14/10/16|20/8/12|
| Original weighted semantic |47.5%|60%|
| EN weighted |80%|80%|
| ES weighted |20%|55%|
| Mixed weighted |40%|45%|
| Personal/numeric weighted |50%|60%|
| Original language-ID |26/30|29/30|
| Median/p95/max original wall s |1.401/4.481/10.194|4.468/4.949/34.778|
| Model load ms |331.95|919.10|
| RSS after load high-water MiB |425.0|709.0|
| Peak process RSS MiB |565.0|1186.8|
| Model file bytes |145217532|483546902|
| Heldout WER/CER |59.65/36.51%|45.61/29.61%|
| Heldout complete/partial/fail |5/2/9|10/1/5|
| Heldout weighted |37.5%|65.625%|
| Heldout median/p95/max s |1.418/6.782/6.782|4.475/14.511/14.511|
| Human WER/CER |15.08/7.62%|8.73/5.40%|
| Human complete/partial/fail |7/2/3|9/2/1|
| Human weighted |66.67%|83.33%|
| Human language-ID |12/12|12/12|
| Human median/p95/max s |0.991/1.078/1.078|2.485/2.762/2.762|
| Human peak RSS MiB |482.25|875.96|
| Human load ms |293.36|820.62|

Small materially improves Spanish and several numeric/negation cases (46 files, 0729, 3.5 L, Valderrama, $40.50 not $14). But previously correct Lucía Rivas becomes Lucy Arribas, Mateo becomes Matero. Both fail N13 2.75m (Small >75m), N15 Inés not Isabel, and S1, among others. Mixed literal WER worsens 46.38→47.83%, despite modest weighted semantic improvement; both silence controls pass. **Small is research candidate only.** Base default unchanged, neither approved for autonomous sensitive action. Earlier beam1 and bounded retry rejections unchanged. Human speech improvement does not erase synthetic errors or establish spontaneous use accuracy.
RSS high-water after load not resident-at-idle or isolated model RAM; separate host runs cannot be compared as a controlled speed change across corpora. No device-specific energy, GPU occupancy or actual UMA measurement.

## 3. Repair eligibility
Recovered integrated workflow48492518622 job148966660481, raw evidence previously preserved: 24/24 core after confirmation, 0/12 exact raw and 12 explicit simulated edits; nine repair attempts zero accepted, median ASR1.043s, invoked repair9.792s, typed all48.979s voice102.767s. Candidate `06f2318ac0b4338e8a6d3bdaedca37915e26758e` adds explicit constructor-only review_first=False. When opted in, neural repair is deferred; deterministic suggestion, uncertain spans, explicit confirmation and profile clearing preserved. Existing default and sensitive guards unchanged. Four tests pass; historical repair overhead is counterfactual opportunity, not measured live improvement. No automatic acceptance, no new interface/default change; actual human correction burden/accuracy still to validate. No universal claim that repair never helps.

## 4. Coordinated synthesis and cognitive validation
Same candidate strengthens profile+turn-token binding; duplicate/stale plan rejected, cancellation checked during synthesis, no new automatic segmentation producer. Previous 9 tests adapted only to explicit token argument, not weakened; 3 additional turn tests, 4 repair tests. Exact cognitive run48514394230 job149040554721 success: 498/499, one historical skip; browser11/11; later evidence checkpoint run48515049777 also passed.
QA commit `ad5af5c7c5fb720c4d366f952983279dea4a54fe` [run48515050376](https://github.com/BitsTested/Mia/actions/runs/48515050376) job149042863187 success: 12/12 actual production Worker.play_reply + DesktopSession with real local synthesized WAVs and instrumented playback sink. English, Spanish, mixed trusted phrases, failed second segment, cancellation and stale turn for both Dora and Claude. Playback readiness occurs once before one waveform; cancelled/stale no playback. Failed-segment whole-reply fallback before playback, may lose bilingual pronunciation (no duplicate prefix). [Actual rows](evidence/092-1ec/1ec2a-bridge-terminal.json). Dora EN/ES/mixed/fallback 2563/1379/1689/2571ms; Claude1114/187/258/388ms. Audio content/perceived identity not independently listener-scored; actual speaker output and Windows synchronous fallback not established. No live producer enabled; full response text and audio barrier tested, not automatic mixed segmentation. CPU voice render/fallback path exercised; GPU/CPU neural fallback existing tests preserved, no actual hardware backend proof.
Prior 1E-C.2 desktop48497608371 both jobs pass, managed-runtime skip; handheld48497608254 all 7 pass. Current candidate desktop48514394387 Linux success, Windows pending, managed runtime skip; handheld48514393964 both OS proxies success, five live tiers pending at snapshot. Actual existing neural voice validation48514393818 passed; unchanged live speech baseline48514394129 failed core5/7, exploratory0/4, [all rows](evidence/092-1ec/1ec2a-live-speech-failed.json), including wrong three flowers despite mechanical pass. Historical strict speech and attribution failed gates retained. No physical tests.

## 5. Further candidate research
NVIDIA Canary-180m-flash 182M, EN/ES/DE/FR, CC BY4.0 https://huggingface.co/nvidia/canary-180m-flash ; upstream speed is not Ally CPU result, NeMo/backend complexity and code-switch behavior unverified. Potential quantized transcribe.cpp conversion requires provenance and output validation. Moonshine streaming Spanish Tiny34M, MIT streaming models https://github.com/moonshine-ai/moonshine/blob/main/docs/models/available-models.md ; language-specific architecture may not handle mixed speech, legacy non-English models different noncommercial license https://github.com/moonshine-ai/moonshine/blob/main/docs/license.md . whisper.cpp Vulkan backend remains plausible https://github.com/ggml-org/whisper.cpp ; no new backend installed or actual acceleration measured. No other model benchmarked. Consider only separately authorized bounded comparison.
Voice: existing Claude es_MX and Dora approximations not authentic Venezuelan. RHVoice Mateo is documented neutral Latin American, Unlicense voice https://github.com/RHVoice/mateo-spa ; not Venezuelan or bilingual identity verified. F5-Spanish and vdaular/f5-tts-es include SLR75 among mixed regional datasets; metadata CC BY-NC4.0, license/provenance conflict unresolved https://huggingface.co/vdaular/f5-tts-es ; no model download/redistribution. Piper license guidance https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/LICENSING.md ; per-voice rights separate. Microsoft es-VE voices cloud service, no verified local redistributable weights https://learn.microsoft.com/en-us/azure/ai-services/speech-service/language-support . No new voice satisfies all local, genuine, bilingual, consent and licensing gates. No voice cloning.
Hardware: target Ryzen Z2 A 4c/8t 16GB UMA Windows. Four-thread ASR CPU measurements, Windows earlier voice process tree Dora506MiB/Claude220MiB (sum may double-count); do not sum disparate hosts and call total resident RAM. Maintain one ASR model resident, bounded TTS residency, sequential final preparation unless existing admission proves safe overlap. No GPU/UMA contention or physical concurrency measurement; verify exact backend/placement, committed memory/headroom, OOM, thermals and single wait with real mic/speaker before adoption.

## 6. Exact checkpoints and evidence
Production unchanged c3c83c293d8ddbbbfd8d265bf450fd767e07aa1f; original compare69f570d888ce3512d57da3b8804351d70f86be8e; human QA8bf6ef06ec72d59843344473e1b6a584225cfcc0; candidate06f2318ac0b4338e8a6d3bdaedca37915e26758e; synthetic evidence433e90f663e3fcdfd5510ea85b6f33687ef1169a; human evidence + real bridge QAad5af5c7c5fb720c4d366f952983279dea4a54fe; archive/Word64479a66f3f30c820f839e4d291dd8a79ffddcd8; current docs SHA via branch head. Original integrated archive fc28e9ebe72112cc656be926308b9b133d78639c preserved. [Artifact provenance](evidence/092-1ec/1ec2a-artifact-provenance.json). Word existing495 body nodes preserved, eight appended, CRC and all other package members unchanged; rendered 83 pages, inspected new p83, historical pages not individually re-audited. [Word master](../MIA_Development_Handoff_0.8.5.docx) records prior snapshot; this report supersedes its pending bridge status.
**Management gate: do not advance to 1E-D.** No Codex, paid compute requested, merge, publication, cognitive model replacement, default promotion, animation change or physical installation. Standard hosted CI used; actual billing not independently accessible. Recover remaining terminal CI; independent management acceptance of bounded results, human review-first A/B, listener pronunciation and segmentation, real resource/power and physical validation still required. No repeat of successful model comparison.
