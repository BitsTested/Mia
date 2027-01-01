# MIA 0.9.2 | Final optimization validation

## Hosted conversation and persona

Prior source `446318b6bf644dbb0d436ed7e13c4ccc12126740`. The matched conversation benchmark used optional compact public-question routing in both arms. It submitted six genuine neural turns for two fresh three-turn dialogues using the same 8,192-context, two-thread, zero-GPU options and preloaded Ollama 0.15.6. The host was a KVM AMD EPYC 9V74 CPU with a two-vCPU quota and no Radeon interface. Each arm ran sequentially on the same owned isolated listener. Background development processes were present and these timings are descriptive. The benchmark includes first runner text and full reply, token counts, prompt and decode time, residency and request parameters. It omits user decision time, audio and deterministic recall.

| Language and turn | Prior full reply | Revised optional full reply | Semantic assessment |
| --- | ---: | ---: | --- |
| English, changing shift hours | 19.863 s | 21.837 s | Both propose a stable cue. Both also lean on fixed timing despite irregular hours. Revised answer repeats the takeaway. |
| English, dog-walk cue | 13.748 s | 14.762 s | Both link the walk to a routine. Both assume it can be scheduled close to bedtime. |
| English, earlier walk | 17.314 s | 22.431 s | Both address the corrected timing. The revised answer uses more words. |
| Spanish, damp towel | 156.234 s | 19.266 s | Both identify evaporative cooling. The revised form uses the compact route after suppressing the unrelated glossary hit. |
| Spanish, almost saturated air | 21.861 s | 12.406 s | Both identify reduced evaporative cooling. The revised wording overstates what “almost saturated” implies. |
| Spanish, additional breeze | 14.611 s | 19.345 s | Both change “almost saturated” to “saturated” and assert that a breeze alone restores evaporation under saturation. This fails the conditional reasoning review. |

The targeted Spanish opening changed from 1,845 prompt tokens and 138.295 s prompt evaluation to 192 tokens and 2.013 s. Decode time and generation length also vary. Prior median 18.589 s, P95 and maximum 156.234 s. Revised median 19.306 s, P95 and maximum 22.431 s. For six rows the nearest-rank P95 equals the maximum. The revised optional arm produced six completed replies under 30 seconds. Its median across these turns rose by 0.717 s and an answer still fails semantic review. This supports the glossary fix and the lower observed tail on this bank. Ordinary warm Ally performance remains unverified.

The first persona trial added an unsolicited self-introduction and fitness aside to the first English reply (41.961 s versus 19.863 s). The next two responses reached the token cap and were correctly rejected at 30.436 and 30.511 s. That trial was stopped after those failures. The revised wording removed the self-introduction in this bank and completed all turns. The remaining repetition and conditional reasoning failures keep persona acceptance open. The final source retains the revised optional prefix and restores the earlier standard persona. The matched revised run preceded that restoration; the optional requests in this bank are unaffected.

[Full matched prompts, answers and timings](evidence/092-final-optimization/full-replies.md) · [Prior raw](evidence/092-final-optimization/baseline-warm.json) · [Rejected trial raw](evidence/092-final-optimization/rejected-persona-warm.json) · [Revised raw](evidence/092-final-optimization/revised-warm.json)

Two additional four-turn sessions exercised explicit English and Spanish corrections with continuous session history. All eight generated replies completed through the optional route. The median was 17.059 s and P95 and maximum were 26.555 s. The English reply continued assuming a lower temperature alone sets the drying rate. The Spanish reply treated “tibios” as a known temperature relative to the skin and said heat entering the skin produces a cold sensation. These are model quality failures despite maintained request context and acceptable timing in the hosted sample. The correction run used the conversation checkpoint before the separately scoped transcription review repair. [Actual corrections and full answers](evidence/092-final-optimization/correction-warm.json)

## Voice candidate research

The pinned Piper catalogue lists es-ES and es-MX voices, including Claude, and no es-VE model. The bundled eSpeak language configurations offer Spanish and general Latin American Spanish. OpenSLR 75 supplies licensed Venezuelan read recordings for evaluation. It provides no ready-to-install character voice. Microsoft's Paola voice is listed as Venezuelan Spanish through Azure speech. It is a hosted dependency and outside the offline candidate. None supplies a verified offline Venezuelan female alternative in this pass. The Director-authorized listening references remain reference material. [Director's reference pack](092_VENEZUELAN_SPEECH_REFERENCES.md) · [Pinned Piper catalogue](https://huggingface.co/rhasspy/piper-voices/blob/0c9c5d340496a47205a799eb046aab69334a88e9/voices.json) · [Claude model card](https://huggingface.co/rhasspy/piper-voices/blob/0c9c5d340496a47205a799eb046aab69334a88e9/es/es_MX/claude/high/MODEL_CARD) · [Azure speech locales](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/language-support)

The paired samples compare the installed pinned es-MX acoustic model without and with MIA's existing regional rules. Both are synthetic. The engine initialized in 1,010.496 ms. Median synthesis was 738.157 ms for the base and 715.759 ms with the regional layer over three pairs. Hosted background work and the small sample make the difference descriptive. Process peak RSS was 276,544 KiB. The accent and naturalness decision remains with native listeners. [Synthesis measurements and sample index](evidence/092-final-optimization/audio/README.md)


## Venezuelan recognition

The expanded held-out bank contains eight OpenSLR 75 read sentences across four female and four male speakers, all separate from the prior female speaker exam within the dataset's gender-specific recordings. The same files were measured clean and with synthetic white noise at 12 dB SNR. Whisper Base used verified int8 weights and two CPU threads on the hosted system. The report includes exact transcripts, literal word errors and critical concept misses with alternatives for digit spelling. The corpus contains read speech. Spontaneous conversational recognition remains unmeasured.

| Input | Language mode | Beam | Literal word errors | Critical concept misses | Median decode and setup |
| --- | --- | ---: | ---: | ---: | ---: |
| Native read | es | 5 | 18/98 (18.4%) | 3 | 779.7 ms |
| Native read | es | 2 | 18/98 (18.4%) | 3 | 751.9 ms |
| Native read | auto | 5 | 18/98 (18.4%) | 3 | 1,310.6 ms |
| Native read | auto | 2 | 18/98 (18.4%) | 3 | 1,279.0 ms |
| Same speech at 12 dB SNR | es | 5 | 20/98 (20.4%) | 3 | 821.8 ms |
| Same speech at 12 dB SNR | es | 2 | 22/98 (22.4%) | 4 | 808.9 ms |
| Same speech at 12 dB SNR | auto | 5 | 20/98 (20.4%) | 3 | 1,362.5 ms |
| Same speech at 12 dB SNR | auto | 2 | 22/98 (22.4%) | 4 | 1,237.8 ms |

Beam 2 saved little in fixed Spanish and increased noisy errors and critical misses. Default beam 5 is retained. Fixed Spanish avoids auto-detection overhead under the matched read conditions while automatic mode remains available for bilingual use. Both modes merged the two words in “parking pass” with the next word in the single synthetic English/Spanish stress input. They preserved the numeric code and hour. Neither mode has established natural code-switching or rapid spontaneous Venezuelan accuracy. The recognized text remains reviewable before submission. Source recordings were kept out of the repository.

The input corpus is OpenSLR SLR75, © Google Inc. 2018–2019, under CC BY-SA 4.0. The report includes attributed transcript excerpts and measurements. The noisy condition adds white noise to a temporary copy. [Source](https://www.openslr.org/75/) · [License](evidence/092-final-optimization/OPENSLR-CC-BY-SA-4.0.txt) · [All recognition rows and timings](evidence/092-final-optimization/asr.json)

## Confirmed speech slowdown and the review repair

On the Spanish synthesized question fixture, Whisper inserted a sentence break after “¿Cómo funciona?”. The original confirmed text was “¿Cómo funciona? El aislamiento térmico de una taza con doble pared.” This failed the bounded single-question eligibility check and took **163.675 s** from the capture boundary to audio readiness. The components were 0.986 s to transcription review, 160.421 s from confirmation to full text and 2.268 s to synthesize and prepare audio with mouth cues. The new runner logged a 5.659 s load and 128.174 s of prompt processing over 1,825 tokens. First runner text arrived at 133.949 s from inference entry. The answer explained insulation, then added generic commentary about local data. [Original confirmed speech and actual answer](evidence/092-final-optimization/pipeline-split-original.json)

The repair offers “¿Cómo funciona el aislamiento térmico de una taza con doble pared?” as a separate question-form choice. It preserves every word and leaves the original available. Choosing the alternative still requires the existing explicit confirmation. The intended speed improvement depends on the operator accepting the punctuated question and the optional compact route being enabled.


| Runner-cold speech fixture | Confirm split text | Select the question form and confirm |
| --- | ---: | ---: |
| Capture boundary to review | 0.986 s | 1.129 s |
| Confirmation to first runner text | 133.949 s | 14.368 s |
| Confirmation to full text | 160.421 s | 27.399 s |
| Runner load | 5.659 s | 4.145 s |
| Prompt evaluation | 128.174 s / 1,825 tokens | 10.144 s / 188 tokens |
| Generation | 26.359 s / 145 tokens | 12.941 s / 125 tokens |
| Full text to audio/cues ready | 2.268 s | 1.821 s |
| Capture boundary to audio/cues ready | 163.675 s | 30.348 s |

The joined run began after the server reported zero resident models. Both runs started fresh CPU runners according to the owned listener log. The generated reply describes how the gap reduces conduction and convection and omits the original generic self-commentary. It assumes the inner wall has low conductivity, which the question did not specify. The timing is from injected audio to prepared audio and mouth cues. Actual microphone pickup, operator review time, speaker output and perceived lip sync remain physical measurements. [Confirmed repaired transcript and full generated reply](evidence/092-final-optimization/pipeline-question-confirmed.json) · [CPU runner attribution](evidence/092-final-optimization/hosted-runner-log-excerpt.txt)

## Candidate package and runtime attribution

The exact projected archive is 24,711,033 bytes compressed and 27,270,822 bytes expanded. Local ZIP CRC and canonical Git blob verification passed. The experiment uses the same original Qwen manifest and Ollama 0.15.6. The hosted listener logged the `libggml-cpu-icelake.so` backend, 0/37 GPU layers, 1.1 GiB f16 KV cache, and approximately 3.8 GiB total runner allocation. The matched warm API samples report 4,105,380,864 resident bytes and zero GPU bytes. This is real CPU execution. Physical Radeon execution, GPU utilization, GPU sharing, power and thermal behavior remain unobserved. [Canonical package verification](evidence/092-final-optimization/package-receipt.json)

## Integrated regression

- Linux passed 577 Python tests with one historical skip, 21 focused tests and the 11-check browser cognitive core. Exact hosted cognition also passed all 33 deterministic cases. [Cognitive CI](https://github.com/BitsTested/Mia/actions/runs/49470684861)
- The Linux native suite passed the exercise, walking, review, Stop, keyboard, synthetic dock transition, updater and rollback checks. Two early runs clicked before the Tk Stop control was ready. The QA-only change `4c3c205f0d565b935087f364942512f3242ec4b8` waits for the visible control before invoking it. The unmodified runtime passed on that harness. [Original failure](evidence/092-final-optimization/linux-desktop-first-attempt.log) · [Passing Linux desktop run](evidence/092-final-optimization/linux-desktop.log)
- Separately, the hosted native desktop completed 60 typed submissions and 60 real four-direction starts and stops with a synthetic model. It retained drafts with zero queued jobs at each sample. Median UI commit time was 85.843 ms for the first ten and 84.498 ms for the last ten. Maximum was 106.412 ms. RSS reached 68,228 KiB at turn ten and 68,412 KiB at turn sixty, with the frame cache levelling at 60. This bounds only the synthetic UI run. It leaves full inference and speech soak testing on the Ally open. [Application screenshot with synthetic reply](evidence/092-final-optimization/native-desktop.png) · [Sustained native fixture](evidence/092-final-optimization/desktop-stress.json)
- Exact Windows Python 3.12 passed 578/578 in 113.591 s. The native desktop, controlled legacy transition and rollback passed. The Windows archive matched the independent Linux build byte for byte by SHA-256. The official dependency and clean acquisition paths carry the earlier acceptance evidence and remain unchanged in this pass. [Exact Windows CI](https://github.com/BitsTested/Mia/actions/runs/49470688576) · [Evidence artifact](https://github.com/BitsTested/Mia/actions/runs/49470688576/artifacts/16847346965) · [CI receipts](evidence/092-final-optimization/ci-receipts.json) · [Prior official dependency examination](https://github.com/BitsTested/Mia/actions/runs/49162983438)
