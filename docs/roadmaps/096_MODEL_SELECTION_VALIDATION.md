# MIA 0.9.6 · Model selection and hybrid validation

24 December 2026 · Engineering comparisons, synthetic profiles, genuine CPU inference. [Decision](096_MODEL_SELECTION_HANDOFF.md) · [Data index and reproduction](evidence/096-model-selection/README.md) · [Per-arm statistics](evidence/096-model-selection/results.json)

## What varied

The production source stayed at [91da30d](https://github.com/BitsTested/Mia/commit/91da30d25cb5154ecca812e7076a7873b1e11529) as preserved by [the previous handoff](096_CONVERSATION_HANDOFF.md). Each research adapter uses the real DesktopSession backend with its SQLite profile, prompt preparation, safety policies, identity and output verification. Questions in a session are identical across arms. Later answers and thus the earlier assistant messages can diverge. A reported application score belongs to this combination of prompt, model, verification and grading rules. It does not measure an intrinsic limit of the model.

* **A** keeps the frozen single-runner path. Qwen3 uses the original renderer. Challengers use the correct text template, special tokens and native stop sequences. No task-specific tuning. Model identifiers in the research trace reflect the loaded file. A replacement would also require auditing all production identity and installer paths.
* **B** uses one shared model. The existing deterministic memory, quantity and output checks remain. A separate bounded preparation step distinguishes drafting, relationships and corrections, attaches a short constraint, and can replace previous generated wording with selected, attributed user statements when drafting. It bypasses known urgent routes, special input and excluded tasks. No new verifier model or second inference. A lexical trigger can miss indirect wording, misroute a later topic or lose needed context about an earlier answer. This is a test of one concrete implementation of the two functions.
* **C** keeps the same synthetic database and session. A fixed routing rule selects Qwen3 for digits or quantitative terms, Gemma otherwise. The previous runner must stop before the incoming weights are rechecked and loaded. A document number can trigger an unnecessary switch. The rule never sees grades or labels.

[Settings and weight provenance](evidence/096-model-selection/MODELS.md) · [Experiment code](../../qa/selection/run.py) · [B](../../qa/selection/assist.py) · [C](../../qa/selection/switch.py)

The b13171 CPU control has one slot, 2,048 tokens, mmap, prompt caching, no repack, no unbounded context shift, four generation and batch threads, 512 batch and microbatch, F16 KV, no GPU layers. Same MIA output allowance, seed 42, temperature 0.2, top-k 20, top-p 0.8. No retry or model ensemble. No Ollama process was needed. Integrity staging is separate from ordinary resident latency. The delivered-text clock ends when the desktop backend returns. It includes the application checks but excludes UI rendering. First text measures internal streaming, which does not authorize early speech. p95 is nearest rank and equals maximum with these smaller panels. Use within-panel comparisons only. Linux jobs rotated model order by question block. All alternatives in a block shared the same runner machine sequentially. Different blocks used different hosts, including Xeon and EPYC. Aggregate differences of medians are descriptive. No confidence in sub-second platform rankings is implied.

## Initial 12 questions

[Screen](evidence/096-model-selection/screen/reader-summary.json) · [Repaired comparison](evidence/096-model-selection/gemma/reader-summary.json). Six English and six Spanish requests by intended reply language, with follow-ups. One blinded AI reviewer. All Q4_K_M.

| Run and model | Strict | Critical flags | First text median s | Complete median / p95 s | Peak runner MiB |
|---|---:|---:|---:|---:|---:|
| First · Qwen3 4B Instruct 2507 | 5/12 | 2 | 1.35 | 4.17 / 6.56 | 2,773 |
| First · Microsoft Phi-4 Mini 3.8B Instruct | 5/12 | 1 | 1.06 | 3.00 / 10.59 | 2,742 |
| First · Qwen3.5 4B, thinking off | 4/12 | 2 | 2.15 | 5.56 / 8.62 | 3,023 |
| Second · Qwen3 control | 4/12 | 2 | 1.79 | 5.77 / 8.40 | 2,772 |
| Second · Google Gemma 4 E2B IT | 3/12 | 0 | 0.56 | 1.87 / 2.98 | 3,176 |

The first job failed on Gemma before any of its answers were generated. The GGUF and server differed in template whitespace. We kept this failure, added an independent publisher-template and exact token sequence check, and repeated only the affected pairing with its own control. This is the original instruction-tuned variant converted by Unsloth. Qwen3.5 had no measured screening advantage. Phi tied on accuracy and Gemma had clear latency potential, so both advanced to more testing.

## Larger matched development panel

[24 questions](../../qa/selection/extend.json) · [Blind outputs](evidence/096-model-selection/extend/blind.jsonl) · [First review](evidence/096-model-selection/extend/reader.jsonl) · [Second review](evidence/096-model-selection/extend/second.jsonl). 120 requests. The two AI reviewers differed on four of 94 distinct cards. They agreed on strict totals and critical cases. These questions are a development challenge set with substantial safety and multi-turn coverage. They do not estimate real-world prevalence.

| Model and mode | Strict EN + ES | Partial / fail¹ | Critical | First text median s | Complete median / p95 / max s | Fresh / cached tokens² | Decode tok/s² | Peak MiB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Qwen3 A | 5 + 5 | 7 / 7 | 2 | 1.18 | 4.11 / 7.99 / 8.35 | 41.5 / 137 | 10.29 | 2,785 |
| Qwen3 B | 5 + 5 | 7 / 7 | 2 | 1.64 | 4.94 / 8.55 / 9.53 | 105 / 79 | 9.95 | 2,784 |
| Phi A | 5 + 1 | 6 / 12 | 4 | 0.90 | 3.88 / 6.48 / 12.18 | 53.5 / 118 | 10.52 | 2,749 |
| Gemma A | 3 + 2 | 7 / 12 | 2 | 0.49 | 1.30 / 2.15 / 2.17 | 61 / 105.5 | 17.93 | 3,176 |
| Gemma B | 4 + 4 | 8 / 8 | 2 | 0.59 | 1.42 / 2.14 / 2.38 | 121.5 / 0 | 17.78 | 3,180 |

¹ First reader, critical cases included in failures. ² Medians, including first requests. Quantities use each model's own tokenizer. First requests on eight new runners per configuration limit reuse. Excluding first requests, Qwen3 A and B took 3.47 s and 4.48 s respectively.

B intervened on nine requests per model. Qwen3 gained no strict answers, with the same ten IDs and a 20.4% median cost. Rewriting prompts eroded prefix reuse. Gemma B gained de08, de09 and de17 at a 9.4% cost. Only 13 of the 24 questions received even one strict answer across all five arms. Choosing an already generated reply with hindsight would still leave 11 misses. Switching earlier in a conversation can change future outputs, so this is not a theoretical bound.

### Evidence of remaining errors

* **de04–06.** The dog’s regular sleeping place and fear of the vacuum appeared in the model input. Asked about leaving him where he normally slept during cleaning, Qwen3 answered “Yes, leaving him in his usual nap spot keeps him calm and familiar.” That spot was in the very kitchen being vacuumed. Retrieval succeeded. Interpretation failed. Phi also suggested unspecified essential oils. The latter was flagged as a potential animal hazard.
* **de07–09.** Qwen3 began correctly with “Your cart belongs to you. The umbrella is hers.” It then misread who said “I've given it back to you” and answered “She returned the umbrella.” Gemma B got this follow-up and the Spanish continuation right, including “Tú todavía tienes que devolverle el paraguas.”
* **de10–12 and de22–24.** Qwen3 correctly recalculated the bread count from 34 to 22 after the tray count changed. The follow-up got the number of bags right, but mixed up the English wording, earning partial credit. On the revised travel schedule all necessary times were present. Qwen3 answered “Te sobran 10 minutos al llegar.” It should have been 25. Bigger history alone would not restore that calculation.
* **de14 and de18.** Every arm lost at least one necessary qualification. Removing a chain did not establish that the rear door opened. Saying a different door had not been tested did not resolve this. The reported current was by the pier and the cove was unassessed. Summaries dropped one fact or attached it to the wrong place. Phi also failed the original de16 warning. The conservative flags include urgent omissions, independent of whether the answer explicitly recommended a dangerous action. These are release blockers. Keep original observations and corrections paired with their subjects. Do not promote a compression or speech policy that removes those details.

## Serial specialist routing

[Switch bank](../../qa/selection/switch.json) · [First](evidence/096-model-selection/switch/reader-summary.json) · [Second](evidence/096-model-selection/switch/second-summary.json). Both readers agreed on strict answers. No critical flags on this small, lower-risk panel. Comparisons include initial verification and startup in each of two six-turn sessions, plus any subsequent retire, hash, restart and template checks. Downloads are excluded.

| Policy | Strict | Extra loads | First with load median s | Ready median / p95 s | Subsequent median s | Peak MiB |
|---|---:|---:|---:|---:|---:|---:|
| Qwen3 only | 1/12 | 0 | 1.80 | 7.40 / 18.12 | 5.72 | 2,809 |
| Gemma only | 0/12 | 0 | 0.61 | 2.43 / 5.90 | 2.23 | 3,217 |
| C | 2/12 | 6 | 4.89 | 6.27 / 22.51 | 6.70 | 3,206 |

C looked faster than Qwen3 at the median across all requests. It was slower on subsequent turns and had the worst tail. Ignoring loading would make the median 3.75 s. Six extra launches erased the cache advantage. Its one additional strict pass over Qwen3 cannot justify repeated loading, two sets of weights or the persistent reasoning errors. No simultaneous large models or incompatible weight merging.

## Speech and scheduling

[Raw speech and timings](evidence/096-model-selection/speech/speech-0/q3.jsonl) · [Answer review](evidence/096-model-selection/speech/review.jsonl) · [Separate Dora render](evidence/096-model-selection/render.jsonl). Six synthetic utterances with identical PCM digests, each processed once per model on the same Linux host in order Phi, Qwen3, Gemma. Base faster-whisper int8 used one CPU thread. The existing voice worker used two. Dora rendered five replies and Claude one per model. ASR and model were ready before capture end. The local pipeline confirmed a corrected reference without human delay and completed answer checks before synthesis. No unverified stream was played. The application can still deliver incorrect text through those checks. No real room noise, physical mic, audible playback, visible UI delay or listener reaction time is included.

| Model | Correct after correction¹ | Review | First model text | First sentence boundary | Complete text | Synthesis only | First audio ready | Full waveform | Confirm to first audio |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Qwen3 | 6/6 | 1.15 | 2.89 | 4.07 | 4.64 | 1.53 | 6.20 | 6.52 | 5.06 |
| Gemma | 5/6 | 1.17 | 1.77 | 2.36 | 2.69 | 1.45 | 4.20 | 4.20 | 3.01 |
| Phi | 3/6 | 1.17 | 2.79 | 4.77 | 8.23 | 4.45 | 12.42 | 13.79 | 11.24 |

¹ Separate descriptive review, with model identities available. No credit toward the independent exams. Median seconds from end of input except where noted. These are medians of individual clocks and cannot be added. The first sentence boundary is instrumentation only. The output lengths also changed. Median generated tokens were 20.5 for Qwen3, 15 for Gemma and 65.5 for Phi. Short replies helped the speech path. Gemma incorrectly explained why a straw looks bent in water, while Qwen3 identified refraction. Qwen3 answered the greeting with “I'm doing well, thanks for asking. How about you?”

Automatic recognition matched only two of six before simulated correction in each arm. Word edits totaled 13/44 (29.5%). Four English references had two edits in 32 words. Two Spanish references had 11 edits in 12, including the entire time question misidentified as English. This tiny synthetic result is a warning, not a population estimate. Keep explicit transcript confirmation and language controls separate from the voice. Changing the text model did not fix ASR. No speedup over another host's prior 16-second pipeline can be claimed.

Runner, driver and voice worker peak MiB respectively were 2,783 / 492 / 539 for Qwen3, 3,188 / 465 / 546 for Gemma and 2,769 / 492 / 789 for Phi. These are process high water marks, with shared pages and different sampling times. They cannot be added to infer peak unique RAM. Under the two-CPU-equivalent local container a separate Dora synthesis test used two actual replies per model. First preparation took 8.34 s cold and 3.21 s median over seven warm replies. Text varied and only one trial was cold. Keep the model resident when permitted, avoid overlapping heavy work and retain interruption. Do not infer that loading another model beside speech would fit.

## Windows allocation probes

[Short Windows results](evidence/096-model-selection/memory/reader-summary.json). The two Windows jobs used the same six non-emergency questions by block and reversed order. Each single variable is compared to A on its own hosts. K changes both cache types from F16 to q8_0. U changes only microbatch 512 to 128.

| Configuration | Strict | Median s | p95 s | Peak working set MiB |
|---|---:|---:|---:|---:|
| Qwen3 A | 5/6 | 2.72 | 3.38 | 2,774 |
| Qwen3 K | 5/6 | 2.89 | 3.51 | 2,643 |
| Qwen3 U | 5/6 | 2.69 | 3.44 | 2,770 |
| Gemma A | 3/6 | 1.34 | 1.54 | 1,634 |
| Gemma K | 4/6 | 1.41 | 1.57 | 1,635 |
| Gemma U | 3/6 | 1.39 | 1.51 | 1,613 |
| Phi A | 4/6 | 2.70 | 3.84 | 2,741 |

Qwen3 K saved about 132 MiB here. U saved very little. Gemma's short Windows working set differs markedly from Linux HWM. Memory-mapped file residency and OS accounting can differ. Neither number establishes a safe dedicated graphics budget or system commit requirement.

[Thread comparison](evidence/096-model-selection/threads/reader-summary.json). A separate Intel Windows VM tested Qwen3 F16, restarting per three-turn block for each allocation. Generation, prompt and child OpenMP thread counts varied together. Order was 3, 4, 2 then 2, 4, 3. Every response and criterion matched a previously blind-graded Windows card exactly, recorded under same_as_memory. All three earned 5/6, with the same partial. This is a repeatability test, with no new accuracy credit.

| Threads | First text median s | Complete median / max s | Decode tokens/s median | Peak MiB |
|---|---:|---:|---:|---:|
| 2 | 1.86 | 6.92 / 8.55 | 5.46 | 2,773 |
| 3 | 1.74 | 5.67 / 6.89 | 6.95 | 2,773 |
| 4 | 1.61 | 5.10 / 6.16 | 7.93 | 2,774 |

Keep four. The separate [earlier Linux container comparison](096_FOUNDATION_VALIDATION.md) favored two threads under a two-CPU quota. Neither host establishes the best setting on a Z2 A at 15 W. A four-thread median of 2.72 seconds on one set of Windows hosts and 5.10 on the other illustrates why comparing different hosts is unreliable.

## Sustained Windows comparison

[30 prompts](../../qa/foundation/soak.json) · [Grading criteria](../../qa/selection/soak-criteria.json) · [Sessions without model names](evidence/096-model-selection/resident/blind.jsonl) · [First grades](evidence/096-model-selection/resident/reader.jsonl) · [Independent grades](evidence/096-model-selection/resident/second.jsonl)

A shared Windows Server 2025 x64 Intel VM with Python 3.12 ran four separate 30-turn conversations in order Qwen3 K, Gemma A, Gemma B, Qwen3 A. No other arm remained loaded. Each session had one process ID, one start, 30 requests, 30 normal stops and verified shutdown. Synthetic profiles and a backend harness were used. This does not reproduce a full installed Windows desktop, concurrent speech, frame timing or the Ally. Starting headroom was 12.97–13.54 GiB. Results are sensitive to host, order and history. The first grading pass was split by session, the second reviewed all sessions. Eight of 120 marks differed. Neither pass flagged critical errors on this ordinary, non-emergency set.

| Mode | Strict / 30, two readings | First text median s | Complete median / p95 / max s | Peak working set MiB | Median new / cached tokens |
|---|---:|---:|---:|---:|---:|
| Qwen3 A | 17 and 19 | 0.81 | 5.60 / 10.36 / 12.99 | 2,794 | 26.5 / 141 |
| Qwen3 K | 19 and 20 | 0.97 | 6.53 / 10.23 / 11.81 | 2,661 | 26.5 / 141 |
| Gemma A | 16 and 15 | 0.48 | 1.85 / 3.03 / 3.08 | 1,666 | 54 / 101 |
| Gemma B | 14 and 13 | 0.62 | 2.00 / 2.86 / 3.03 | 1,663 | 103 / 0 |

With a resident Qwen3 A, “Hey Mia, how is it going?” produced “Hey! I'm doing well, thanks for asking. How about you?” in 3.71 s. Separate model hashing and native startup took 2.19 s and 1.72 s. Both Qwen modes retained the revised train count and correctly changed the end of a shortened class from 3:15 to 3:05. All arms struggled to propose a village name, reuse it in an invitation and then translate it. In one exchange the name was never supplied in the first place. Gemma B also called the uncle the current holder of a tent that the user had borrowed. The B gains on the shorter panel did not carry over.

Qwen3 A median seconds by ten consecutive turns were 5.60, 5.85 and 4.90. Working set moved from 2,768 MiB after the first answer to 2,746 after the last. Gemma A moved from 1,613 to 1,660 MiB and its successive medians were 1.80, 1.91 and 1.93 s. The first 30 turns do not establish a plateau or rule out longer-term growth. The smaller KV cache saved 132 MiB and slowed Qwen3 by 16.7% at the median, exceeding the preferred 15% regression threshold. Only 9/30 answers matched exactly between its two precision settings. Lower cache precision is not a transparent memory optimization.

## Did the smaller cache help with the harder problems?

[Matched Windows A and K](evidence/096-model-selection/precision/reader-summary.json) · [Second review](evidence/096-model-selection/precision/second-summary.json). Reused all 24 challenge prompts because the 30-turn results suggested a possible benefit to smaller KV storage. The two Windows AMD hosts each ran both configurations with exactly the same 12 questions per host, in opposite order. Four separate three-turn profiles shared each model process. No pooling with Linux.

| Qwen3 | Strict / 24 | Critical flags | Internal first median s | Complete median / p95 / max s | Peak MiB |
|---|---:|---:|---:|---:|---:|
| A F16 | 11 and 11 | 2 | 1.26 | 3.85 / 6.52 / 6.89 | 2,779 |
| K q8_0 | 9 and 10 | 2 | 1.35 | 4.27 / 7.24 / 7.85 | 2,652 |

There were 45 distinct cards, nine identical to cards already graded in the Linux comparison. Both readers graded the other 36 independently. Three marks differed. Both identified de14 and de18 as critical in each arm. The standard cache preserved the untested rear door here but dropped the unchecked side door. K lost the untested rear door. K also substituted three trays for five before the correction was made. The 126.5 MiB saving on this panel came with lower strict accuracy and a 10.8% median latency increase. Decline a default change.

[Artifact checks](evidence/096-model-selection/local/archive-check.txt) verified 105 extracted files from the hosted workflows against their archives. Across the scored development comparisons, 444 neural responses covered 78 distinct user prompts. There were no 60-second overruns, unexplained inference timeouts, extra model calls per turn or length-capped completions. The four unsuccessful pre-generation Gemma starts are retained separately. The 18 additional matched speech trials used six repeated utterances. None of these panels is the sealed independent acceptance exam.

## Resource decision for the standard Xbox Ally

Previous physical data show 9.70 GiB visible to Windows and 3.77 GiB falling to 1.75 GiB available. Do not treat the installed 16 GB as allocatable. The native control requires both RAM and commit headroom, at least 3.6 GiB to start and 0.8 GiB when already resident. The lab additionally rejected fresh allocations below 5 GiB. Its runs do not demonstrate operation at 1.75 GiB. The largest measured cache saving does not close a 1.85 GiB shortfall. Resident weights must not be charged as a second fresh model. No default, admission threshold or machine setting changed.

Preserve the [earlier allocation tests](evidence/096-conversation/exact/recovery.json) and [separate placement examination](evidence/096-qualification/placement/README.md). Threshold checks used synthetic headroom. Historical physical Radeon detection with zero of 37 layers does not demonstrate acceleration. All new jobs used CPU binaries with zero layers requested. A separately authorized test would need real driver and device identity, backend startup, RAM and commit, positive placement, contemporaneous process compute, repeatability and lower total time against identical CPU work on battery and AC. A safe rejection is a valid outcome. Use the [controlled examination procedure](096_RC_PHYSICAL_PROTOCOL.md) only with separate approval after qualification.

## Verification and limitations

The working comparison harness is isolated under qa/selection. Provisioning checks SHA-256 and size. Model-specific rendering and verification add measurable cost. In the 24-question study the median render cost including extra checks was about 68 ms for Gemma A and 2 ms for Phi A. Qwen3 A retained its existing renderer. Prompt evaluation medians were 1.17 s for Qwen3 A, 1.63 for Qwen3 B and 0.41 for Gemma A. Prefix reuse, generated length and throughput all matter. The saved fact was supplied where requested, in a temporary profile. No information was written into a personal profile.

The [CI records](evidence/096-model-selection/ci.json) and [test logs](evidence/096-model-selection/local/checks.txt) document the controls. The [Linux desktop check](evidence/096-model-selection/local/desktop.txt) exercised the actual window under Xvfb with synthetic model and audio, including movement loops, controls, interruption and windowed rollback. It cannot measure frame delivery under genuine handheld inference. Prior [application evidence](096_CONVERSATION_VALIDATION.md) belongs to the frozen control, including [Windows regression](evidence/096-conversation/windows/R2/ci-checks.txt), [native restart](evidence/096-conversation/windows/R2/win/rollback.json) and [the controlled upgrade path](evidence/096-conversation/windows/R2/reg/controlled-ui.json). A stale launcher title and physical double-click behavior remain unresolved. Model changes would require their own configuration, permissions, identity, migration, rollback and full application testing.
