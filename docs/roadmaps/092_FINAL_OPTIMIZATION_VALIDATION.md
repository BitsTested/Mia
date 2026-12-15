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

The targeted Spanish opening changed from 1,845 prompt tokens and 138.295 s prompt evaluation to 192 tokens and 2.013 s. Decode time and generation length also vary. Prior median 18.589 s, P95 and maximum 156.234 s. Revised median 19.306 s, P95 and maximum 22.431 s. For six rows the nearest-rank P95 equals the maximum. The revised optional arm produced six completed replies under 30 seconds. Its median across these turns rose by 0.717 s and an answer still fails semantic review. This supports the glossary fix and the lower observed tail on this bank. It does not establish a general warm Ally gate.

The first persona trial added an unsolicited self-introduction and fitness aside to the first English reply (41.961 s versus 19.863 s). The next two responses reached the token cap and were correctly rejected at 30.436 and 30.511 s. That trial was stopped after those failures. The revised wording removed the self-introduction in this bank and completed all turns. The remaining repetition and conditional reasoning failures keep persona acceptance open. The final source retains the revised optional prefix and restores the earlier standard persona. The matched revised run preceded that restoration; the optional requests in this bank are unaffected.

[Full matched prompts, answers and timings](evidence/092-final-optimization/full-replies.md) · [Prior raw](evidence/092-final-optimization/baseline-warm.json) · [Rejected trial raw](evidence/092-final-optimization/rejected-persona-warm.json) · [Revised raw](evidence/092-final-optimization/revised-warm.json)

## Voice candidate research

The pinned Piper catalogue lists es-ES and es-MX voices, including Claude, and no es-VE model. The bundled eSpeak language configurations offer Spanish and general Latin American Spanish. OpenSLR 75 supplies licensed Venezuelan read recordings for evaluation. It provides no ready-to-install character voice. Microsoft's Paola voice is listed as Venezuelan Spanish through Azure speech. It is a hosted dependency and outside the offline candidate. None supplies a verified offline Venezuelan female alternative in this pass. The Director-authorized listening references remain reference material. [Director's reference pack](092_VENEZUELAN_SPEECH_REFERENCES.md) · [Pinned Piper catalogue](https://huggingface.co/rhasspy/piper-voices/blob/0c9c5d340496a47205a799eb046aab69334a88e9/voices.json) · [Claude model card](https://huggingface.co/rhasspy/piper-voices/blob/0c9c5d340496a47205a799eb046aab69334a88e9/es/es_MX/claude/high/MODEL_CARD) · [Azure speech locales](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/language-support)

The paired samples compare the installed pinned es-MX acoustic model without and with MIA's existing regional rules. Both are synthetic. The accent and naturalness decision remains with native listeners. [Synthesis measurements and sample index](evidence/092-final-optimization/audio/README.md)


## Venezuelan recognition

The expanded held-out bank contains eight OpenSLR 75 read sentences across four female and four male speakers, all separate from the prior female speaker exam within the dataset's gender-specific recordings. The same files were measured clean and with synthetic white noise at 12 dB SNR. Whisper Base used verified int8 weights and two CPU threads on the hosted system. The report includes exact transcripts, literal word errors and critical concept misses with alternatives for digit spelling. The corpus contains read, rather than spontaneous, speech.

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
