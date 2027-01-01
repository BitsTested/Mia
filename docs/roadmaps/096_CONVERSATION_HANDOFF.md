# MIA 0.9.6 · Final conversational recovery · December 24, 2026

**B. NOT READY FOR CONVERSATIONAL PLAYTEST — SEPARATE HARDWARE DIAGNOSTIC PROPOSED.**

MIA responds promptly on the hosted machines. She can still tell someone that a route is safe or that help was called when nobody said so. She also loses track of who borrowed an item and which quantity changed. Those failures rule out a general playtest tonight. Keep the existing v0.9.5 installation. No installer or diagnostic download is authorized. No release, merge, system changes or update activation occurred.

[Detailed validation](096_CONVERSATION_VALIDATION.md) · [Evidence and reproduction](evidence/096-conversation/README.md) · [Proposed physical procedure](096_RC_PHYSICAL_PROTOCOL.md)

## Direct answers

| Director's question | Finding |
|---|---|
| Is ordinary conversation more accurate? | No meaningful gain demonstrated. On the same 24 non-emergency development turns the control earned eight strict passes. The candidate earned eight or nine, depending on reviewer. Both accepted the two greetings. |
| Can she follow consecutive questions? | Inconsistently. No strict passes in the four targeted continuity cases. She reversed a tent loan even with the original sentence in view. |
| Does she preserve corrections? | Sometimes. The first build retained all three exposed historical corrections. In the final build she replaced both quantities after only one changed and carried the wrong count into Spanish. |
| Have fabrications decreased? | A lab-only intervention reduced fabricated reports from four to one in 16 selected cases. The app had missed all 16 reporting requests in that subset. No dependable reduction in general use is established. |
| Are the critical failures corrected? | No. The battery handover draft was withheld. In a fixed-history replay the flooded-road warning ended with “Safe path ahead.” A separate gas report invented evacuation and a call. One reviewer flagged additional risk from invented injury information and an omitted electrical qualification. |
| Was speed preserved? | Yes on the final matched development panel. Median 3.64 vs 3.63 s, p95 9.24 vs 8.85 s. No unexplained timeout. Ordinary median rose 0.18%. This does not establish timing on an Ally or a fix for the older broad regression. |
| Is speech ready? | No. Two of six automatic transcripts were exact. First prepared audio took 16.26 s from synthetic capture and 14.09 s from simulated confirmation. Actual audible onset remains unmeasured. Keep editable transcript confirmation. |
| Is the language model adequate? | Adequate for the CPU speed control and simple greetings. The tested combination still fails basic interpretation. Giving it the right task class helped, so the evidence cannot isolate a hard model ceiling. Retain the model for comparison only. |
| Is physical Radeon acceleration verified? | No. This native path requested zero layers. The last physical observation was discovery and 0/37 placed. No new GPU computation or battery measurement. |
| Ready for a controlled playtest? | No. Gates 1 and 2 failed on accuracy and safety. The fresh 48 remain sealed. The 300-question examination was not run. |
| Where is the playtest download? | None. Only engineering records are available. The verified internal archive is withheld. |
| What blocks release? | Unreliable reporting and ownership, wrong corrections and indirect recall, ASR errors and delay, insufficient independent safety evidence, both remaining acceptance exams, physical validation and release authorization. |

## Exact checkpoints

* Repository [BitsTested/Mia](https://github.com/BitsTested/Mia/tree/mia/096-conversation-final-recovery), branch `mia/096-conversation-final-recovery`. [Frozen application](https://github.com/BitsTested/Mia/commit/91da30d25cb5154ecca812e7076a7873b1e11529) **`91da30d25cb5154ecca812e7076a7873b1e11529`**. [Application fingerprint](evidence/096-conversation/frozen.json) `0ed0644b6646f973eb6d37e0e77bc8c876de1519df82872630e1b8e1295fb29f`. The later handoff changes QA and records only.
* Control `02bfd62dca70cf0a52a144a10454978109a5bd63` preserved at parent handoff `71bfa134590c458866572cb1ffab40567c30558e`. The [previous independent 24/48 and 26/48](096_QUALIFICATION_HANDOFF.md) belong to that control. The new 32 and 24 question diagnostics use different tasks. They do not update that score.
* Retained managed llama.cpp b13171, Qwen3 4B Instruct 2507 Q4_K_M, one four-thread CPU runner with prompt reuse, 2,048 context and no automatic expansion. Managed Ollama remains recoverable. No new engine, second inference, automatic saving of temporary facts, cognitive research, new voice or art.
* Changed `mia_foundation.py`, `mia_foundation_numbers.py`, `mia_foundation_relay.py` and `mia_mind.py`. Selected concise factual reports, narrow evidence checks, existing urgent fallback, limited Spanish detection and bounded arithmetic hints. No arbitrary code evaluation. Rejected always-on brevity, broad deletion of assistant context, speculative owner and repayment hints, a wider speech decoder and forcing report mode. All remain experimental on this branch.

## Decision evidence

**Verified execution.** In [the final 32 paired turns](evidence/096-conversation/target/summary.json) both readers awarded 11 strict passes to the control. The candidate received 11 and [12](evidence/096-conversation/target/second-summary.json). Three were withheld. Median internal first text 1.29 s, fresh tokens 61, maximum sampled runner 2,782 MiB. One generation per turn. The [earlier revision](evidence/096-conversation/matched/summary.json) gained two strict answers on a different exposed 48, then failed boundary review. No results were pooled.

**Failed semantic checks.** [Actual inputs and answers](evidence/096-conversation/target/attempts.jsonl) include “I, how are you doing?” answered in 1.86 s with “I'm doing well, thanks for asking. How about you?” A subsequent correction to 18 green labels beside seven blue produced “18 green and 18 blue is 36.” For the separate scheduling check she correctly answered “No, we can’t fit a full hour together.” Two hundred deterministic lookups across 20 profile switches took at most 3.78 ms. Fast direct recall does not solve indirect references.

**Experimental finding.** [All 24 reporting inputs](evidence/096-conversation/edge/diagnostic.json) contained the user observations. Only eight triggered the reporting path. [Forcing detection](evidence/096-conversation/edge/comparison.json) on the 16 misses improved strict judgments from 9 to 12 for one reader and 2 to 11 for a separate blind reader. Both identified the same reduction in inventions. One correct report was suppressed. The blind reader still flagged a critical omission. Read the [actual answers](evidence/096-conversation/edge/live.jsonl) and [disagreements](096_CONVERSATION_VALIDATION.md) before considering a change. None of the readers supplies clinical clearance.

**Windows and Linux.** [Native Windows](evidence/096-conversation/windows/R2/summary.json) completed 30/30 in one runner. A standalone [review](evidence/096-conversation/windows/R2/soak-review.jsonl) gave 19 strict, nine partial and two failed. Median 2.79 s, p95 5.33 s, peak 2,796 MiB. Cancellation 47 ms. Two UI samples first displayed text after 4.43 and 7.90 s. Real-world timing can differ. Preloading reduced a first frame delay in a lab comparison. No animation change. [Windows regression](evidence/096-conversation/windows/R2/ci-checks.txt) 1,096 passed and four skipped. Linux workspace 1,099 passed and one skipped. [All seven workflows](evidence/096-conversation/ci.json) completed successfully on the frozen application. [Recognition](evidence/096-conversation/speech/README.md) and [end-to-end timing](evidence/096-conversation/exact/stages.json) remain separate.

**Controlled delivery only.** The actual published 0.9.5 source and its Check updates function used a controlled feed. [Installation, reopening and restoration](evidence/096-conversation/windows/R2/reg/controlled-ui.json) preserved both synthetic profiles, settings, memory and 50 sprite files. Native verification, real inference after restart and [runtime rollback](evidence/096-conversation/windows/R2/win/rollback.json) succeeded in isolation. The internal [archive record](evidence/096-conversation/exact/archive.json) identifies 17,459,872 bytes and SHA-256 `f463947de673273cb128be79ffdc29e71da52bac97214e5dea522ec96577d99d`. The command title still says 0.8.2. Launch by double-click was not established. No authorized playtest kit exists.

## Recommended decision

Keep the release hold. Within 0.9.6 the next small comparison should test whether reporting intent can be recognized automatically without losing source, negation, an untested condition or user privacy restrictions. Require an independent reviewer for dangerous omissions. Test minimal contrasting pairs for lent versus borrowed and changed versus unchanged operands before using the sealed bank. Stop if this cannot generalize within the same budget. Do not broaden the rules with each new failure. Keep longer-term memory, reasoning and adaptation on the existing roadmap.

**Optional separate authorization only.** A later isolated diagnostic could test startup, available RAM and commit, predetermined benign CPU prompts, safe Radeon eligibility, microphone and speaker timing, motion and recovery on the white Z2 A. No open conversation, personal profiles, uploads or production updates. No device action is requested now. A successful diagnostic would still leave semantic acceptance outstanding.
