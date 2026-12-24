# Venezuelan Spanish transcript review on 0.9.6

**Keep explicit review.** Both settings produced the same proposed text on every pair. Both changed a requested reservation time of 8:25 to 85 in recording `vef_07508_01662797617` and distorted the term for dairy in `vef_09697_00466269344`. Some other edits were harmless changes from number words to digits. The automatic detector correctly labeled every recording Spanish without a second pass. A correct language label did not guarantee a usable transcript.

| Setting | Word edits | Literal WER | Exact drafts | Rejections | Median / maximum review time |
|---|---:|---:|---:|---:|---:|
| Automatic | 22/111 | 19.82% | 2/10 | 0 | 1.601 / 2.656 s |
| Explicit Spanish | 22/111 | 19.82% | 2/10 | 0 | 1.524 / 1.920 s |

Explicit Spanish was faster in seven pairs, with a median paired difference of 189 ms in its favor. Model loading took 2.290 s separately. Automatic detection ran first on the first recording, which had the longest measured review time. These ten read sentences cannot establish a speed advantage, spontaneous speech accuracy, reliable handling of mixed languages or actual handheld microphone performance. No default changed.

### Scope and reproduction

The ten source IDs were selected from the published female index before recognition, one per distinct speaker prefix. Selection targeted negations, quantities, places, dates and time. None of the ten IDs appeared among 32 prior SLR75 recording IDs found in project QA and documentation. Speaker separation from prior work was not established. A previous seven-clip set scored 6/67 literal edits in both modes in 1E-F.7. The sets differ, so these rates cannot demonstrate a change over time.

The [paired records](review.json) retain archive member IDs, original draft and review text, input hashes, word errors and per-mode review times. The test used the frozen desktop at `43dd5d1c696a02d2c80681761cccc2c82d1e04af`. Each pair shared one immutable 16 kHz mono recording in a temporary empty DesktopSession with review required. Automatic detection and explicit Spanish were first on five clips each. One resident Whisper Base int8 recognizer ran on the hosted two-CPU quota. The timer covers DesktopSession.listen with prerecorded audio through pending review or rejection. It excludes model loading, microphone acquisition, operator review, answer generation and playback. Pending drafts were discarded. No recognition repair or language-model answer ran. Literal word scoring ignores case, accents and punctuation, treats number words and digits differently, and counts every word as deleted on recognition failure.

Run `python qa/rc096/venezuelan_review.py PRIVATE_AUDIO --fetch` in the project with an empty private audio directory. The existing range reader checks the response bounds and Python's ZIP reader checks member CRC. Then set `OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 OMP_WAIT_POLICY=PASSIVE HF_HUB_OFFLINE=1` with the pinned speech packages available. Run `python qa/rc096/venezuelan_review.py PRIVATE_AUDIO --whisper CACHE --output review.json` against the already provisioned offline cache and a new output path. Keep all WAVs outside the public evidence.

### Attribution

[OpenSLR SLR75](https://www.openslr.org/75/) Venezuelan Spanish female read speech, copyright Google Inc., 2018–2019. Guevara-Rukoz et al. (2020), [Crowdsourcing Latin American Spanish for Low-Resource Text-to-Speech](https://aclanthology.org/2020.lrec-1.801/), LREC, pp. 6504–6513. Reference excerpts and derived dataset portions remain under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Selected index excerpts used the existing loader's letter-tag cleanup. Audio was resampled in memory, recognition drafts generated and text normalized for scoring as described above. No human audio is distributed.
