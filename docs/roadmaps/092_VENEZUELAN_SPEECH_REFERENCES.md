# MIA 0.9.2 — Venezuelan speech reference pack

Director-requested research handoff, 2026-12-14. Scope: 1E-F.7 speech recognition, conversational dialect and speech synthesis. This is a reference-only manager document, not a replacement for the active animation assignment or authorization to install, release, merge, or change production defaults.

## Native human speech references

1. [Cómo hablan los venezolanos](https://www.youtube.com/watch?v=eJa8udXHrn8) — Venezuelan speaker Sonia discusses expressions with another speaker. Useful for conversational rhythm and vocabulary. Video listing verified; playback not independently auditioned.
2. [How to speak like a Venezuelan — Jiveworld Languages](https://www.youtube.com/watch?v=xQhR1DiBqoc) — native Venezuelan presenter explains sounds and vernacular using Joanna Hausmann's story. Listing verified; playback not independently auditioned.
3. [Nujavi Ramírez — Venezuelan Spanish, Ligero & Dinámico](https://voice123.com/voice-actor/nujaviramirez/samples/nujavi-venezuelan-spanish-ligero-dinamico/15369489) — profile identifies the actor as originally from Caracas. Listening reference only; the actor explicitly forbids AI-generated or cloned voices from her recordings without consent. Sample page located, playable audio not verified.
4. [DataoceanAI Venezuelan Spanish conversational corpus](https://dataoceanai.com/datasets/asr/venezuelan-spanish-conversational-speech-recognition-corpus-mobile/) — commercial corpus King-ASR-714, described as 242 hours from 104 speakers (51 men, 53 women). The page lists two audio samples (ES-VE_U0010_S0 and ES-VE_U0020_S0). No purchase, redistribution or model-training permission assumed. Playback not verified.

External videos and commercial demos are listening references, not authorized training data. Do not scrape, rehost or clone the speakers. If media access fails, record the limitation.

## Primary engineering corpus: OpenSLR SLR75

- [Official dataset and mirror downloads](https://www.openslr.org/75/)
- [Dataset description](https://www.openslr.org/resources/75/about.html)
- [Research paper](https://aclanthology.org/2020.lrec-1.801/)
- License: CC BY-SA 4.0 International; copyright Google Inc., 2018–2019. Review the supplied LICENSE, preserve attribution, identify changes and assess applicable share-alike obligations before redistributing data or derivative artifacts.
- The dataset contains native Venezuelan read sentences, female and male WAV archives (approximately 517 MB and 526 MB) and matching TSV transcripts. It is not a spontaneous conversational corpus and does not establish a uniform Caracas accent. The official resource page and metadata were verified; audio files were not downloaded in this manager pass.
- Prior MIA motion-review validation already used seven SLR75 clips. Recover those results before expanding the examination. Do not repeat completed tests unnecessarily.
- Citation: Guevara-Rukoz et al. (2020), Crowdsourcing Latin American Spanish for Low-Resource Text-to-Speech, LREC 2020, pp. 6504–6513.

## Proposed next speech engineering pass (after active assignment)

Target a natural, intelligible Venezuelan Spanish voice, with central/Caracas-style speech as a provisional reference rather than a claim that every Venezuelan speaks alike. Distinguish:
- ASR: recognize spontaneous and read speech, fast speech, regional vocabulary, names, numbers, negation and English/Spanish code-switching. Expand held-out speaker-separated tests; report raw transcripts, word errors, critical meaning errors and recognition latency.
- Conversation: use expressions such as chévere, pana, un ratico and ahorita only where natural. Preserve accurate answers, register and meaning; avoid stereotyped or forced slang.
- TTS: compare the existing es-MX-based regional candidate against appropriately licensed es-VE alternatives; inspect rhythm, stress, intonation, connected speech and intelligibility. Do not equate vocabulary changes with accent authenticity. Use an original or appropriately authorized voice, not imitation of an identifiable reference speaker. No paid services or external data transfer without authorization.

Produce short, matched candidate/baseline audio samples at 1x, with text, voice/model provenance, license, synthesis time and backend. Include everyday questions and follow-ups; preserve pitch-controlled 1.5x/2x replay, Stop, and animation synchronization. Seek voluntary native Venezuelan listener ratings of authenticity, intelligibility and naturalness; keep listener identity and recordings private unless explicitly authorized. Do not claim acceptance solely from ASR WER or a locale label.

Measure the impact on actual capture-to-audio-ready and full conversation timing. Preserve offline operation, GPU/CPU fallback, shared-memory constraints, bilingual quality, profile data and unified installer. Separate hosted fixtures from real Ryzen Z2 A / 16 GB Ally testing. Physical acceptance remains open.

Place evidence and a worker-to-manager handoff under docs/roadmaps with exact commit, accessible links, results, limitations and remaining acceptance gates. This reference pack does not authorize a model replacement, default change, new release or physical installation. 
