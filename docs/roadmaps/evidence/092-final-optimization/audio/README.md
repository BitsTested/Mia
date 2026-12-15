# Matched local Spanish synthesis auditions

Hosted CPU, pinned Piper Claude es-MX high model and two ONNX CPU threads. These are original synthetic utterances. Each pair uses the same text and the same Mexican Spanish acoustic model. The regional version applies MIA's previously integrated pronunciation rules. No native speaker recordings are used for synthesis. Play the pairs blindly where practical and score accent, pronunciation, connected speech, rhythm, naturalness and intelligibility separately.

| Sentence | Base | Regional |
| --- | --- | --- |
| ¿Te provoca un café? Tenemos un ratico antes de salir. | [Base](ordinary-original.flac) | [Regional](ordinary-regional.flac) |
| Mariela Márquez llega el jueves 26 de marzo a las ocho y media. ¿La esperamos? | [Base](names_dates-original.flac) | [Regional](names_dates-regional.flac) |
| El código es 407. La cuenta fue de 12 bolívares con 50 céntimos. | [Base](numbers-original.flac) | [Regional](numbers-regional.flac) |

[ONNX initialization, memory and synthesis timings](tts.json) · [Pinned model card and dataset license](https://huggingface.co/rhasspy/piper-voices/blob/0c9c5d340496a47205a799eb046aab69334a88e9/es/es_MX/claude/high/MODEL_CARD)
