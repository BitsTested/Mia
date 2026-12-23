# Controlled retrieval experiments · 0.9.6 lab

**Verified in temporary local storage only.** The first run isolated a real FTS5 shortlist defect. Sorting equal-rank candidates by modification time and row ID before truncation recovered the intended newest record on all twelve dense probes. The repaired index matched the exhaustive scan's ordered first five on all 588 lookups. There are still correctness failures with ambiguous labels, aging and cross-language paraphrases. This experiment scores record selection, never assistant answers, factual truth or consciousness.

## Design

[Reproduction script](../../qa/cognitive/retrieval.py) · [Synthetic cases](evidence/retrieval-original-cases.json) · [Original observations](evidence/retrieval-original-raw.json) · [Original aggregates](evidence/retrieval-original-summary.json) · [Repaired observations](evidence/retrieval-raw.json) · [Repaired aggregates](evidence/retrieval-summary.json) · [Offline intervention](evidence/retrieval-oracle.json)

Four seeded profiles, each with 226 synthetic events and 49 queries. Timestamps, item values, colors, animals, query order and tie order vary. English and Spanish labels have near-neighbors sharing only the color or animal. Target IDs are assigned by the generator before search. Each database is reopened under **simulated** ages of 1 hour, 7 days and 30 days. Each of the 196 tasks therefore contributes three correlated measurements. Repetitions do not represent additional independent evidence or actual month-long retention. Dense stress is one structural fixture repeated across profiles and ages. The records here are intentionally much more ambiguous than the unique identifiers in the [ledger benchmark](MEMORY_SYSTEM.md).

Both implementations used identical input banks verified byte for byte. Each revision alternated the order of indexed and exhaustive arms on the same profile database. All lookup modes exclude expired records. Controls use the ledger tokenizer and break score ties with latest modification time, then insertion order. The first three arms estimate rankings in Python and do not supply timing comparisons.

* **Overlap** counts distinct query terms in the text and key.
* **Aliases** adds operator-supplied entity labels.
* **No age** uses the extended terms with the ledger's coverage, importance and confidence scoring but omits age.
* **Scan** invokes the full ledger with FTS disabled.
* **FTS** uses the temporary SQLite FTS5 index, shortlists at most 128 active candidates and applies normal metadata scoring.

## Results

Correct first selections on positive cases. Rows reflect specific stress conditions. No pooled intelligence or semantic score is implied.

| Condition | N | Overlap | Aliases | No age | Scan | Original FTS | Revised FTS |
|---|---:|---:|---:|---:|---:|---:|---:|
| Same-language label | 72 | 72 | 72 | 72 | 72 | 72 | 72 |
| Other language, aliases available | 36 | 3 | 36 | 36 | 36 | 36 | 36 |
| Other language, no aliases | 36 | 0 | 0 | 0 | 0 | 0 | 0 |
| Latest event against older, more important event | 72 | 72 | 72 | 0 | 24 | 24 | 24 |
| Operator source against newer low-confidence transcript | 72 | 0 | 0 | 72 | 72 | 72 | 72 |
| Time-limited override and expiry | 72 | 72 | 72 | 72 | 72 | 72 | 72 |
| Newest of 160 equal lexical ranks | 12 | 12 | 12 | 12 | 12 | 0 | 12 |

Both revisions flagged 72/72 conflicting top hits, produced no results for 72/72 genuinely unmatched tags and returned **irrelevant candidates in all 72 partial label probes**. Those hard negatives requested nonexistent labels but still matched broad vocabulary. Retrieval alone cannot justify an assertion. No model saw these records.

**Shortlist failure.** At commit [498b57e](https://github.com/BitsTested/Mia/commit/498b57e0737912eb1775ed9dbc0b963398cede7a), lexical rank alone admitted 128 equal-rank rows before importance and age scoring. The desired record was missing even from the top five. The repaired ledger at [1649bc4](https://github.com/BitsTested/Mia/commit/1649bc4c1cfb9e310a08879c79a756c8d6e5baa8) has SHA-256 `f7e5c12fe25d844890e4806348ad78f1237d6c5347c86aa27a7069319bd80bad`. Only the 12 dense FTS lists changed. Both files' controls and scan lists were independently compared and were identical. This repair does not guarantee parity when lexical ranks differ or when an older record deserves greater weight.

**Aging.** For explicit newest requests the previous event had importance 0.6 versus 0.5 for its replacement. Its 0.012 advantage overtook the age bonus as both got older. The latest record was ranked first 24/24 times at one hour, then 0/24 each at seven and thirty days. All 72 targets remained in the top five. Conversely, confidence favored older operator entries against a newer transcript in 72/72 cases. The fixtures intentionally correlate confidence with source. They do not demonstrate evidence verification or source understanding.

**Cross-language matching.** Explicit translated labels helped on the 36 queries with paired aliases. The three overlap-only successes were a single shared word, “panda”, repeated across the three simulated times. Only 3/36 unaliased targets appeared anywhere in the top five. No verified multilingual sentence-embedding model and redistribution record were identified among the available lab assets. Speech ONNX weights are not substitutes. No embedding model was fetched, licensed, tested or promoted.

## Offline intervention and recommendation

A second pass used only the recorded top five. A strict rule requiring every query token rejected all 72 unsupported partial labels. It also rejected every latest, dense, expiry and operator query, including 180 originally correct revised hits. Reject this standalone rule.

An **oracle** instead supplies the intended query type, isolates the referring entity in the templated query, optionally requests a specific source, and orders by time only when recency matters. It never sees the target ID during selection. The oracle resolved 72/72 latest requests and rejected all 72 partial-label probes while preserving 72/72 operator, 72/72 expiry and 12/12 repaired dense hits. It could not recover any of the original 12 missing dense winners or any of the 36 unaliased cases. Task type and entity extraction were supplied by the generator, so this is a diagnostic upper-bound example for that intervention. No natural-language parser achieved these results. Next evaluate independent bilingual referent extraction and explicit ordering instructions, with negative controls where users are discussing prior events. Continue to withhold conflicting or unsupported claims.

## Cost and rerun

Hosted Linux x86-64, Python 3.12 and SQLite 3.53 on a shared CPU, private temporary directories in shared memory, 114,688 bytes per database. No GPU, network, private records, embeddings or language inference. Query timings include Python calls and projections. The FTS index rebuild occurs on open.

| Arm | Lookups | Median / p95 / max ms | Median open ms |
|---|---:|---:|---:|
| Original scan | 588 | 1.251 / 3.388 / 12.108 | 0.901 |
| Original FTS | 588 | 0.133 / 0.967 / 3.062 | 5.086 |
| Revised scan | 588 | 1.428 / 3.712 / 18.531 | 1.121 |
| Revised FTS | 588 | 0.111 / 0.807 / 4.702 | 3.947 |

P95 uses nearest rank. Host variation and repeated lookups prevent attribution of between-revision speed changes to the tie-break. No physical Ally latency, storage or sustained memory results are claimed.

Run from repository root. Choose new output paths. For the original comparison use the same script against the original ledger in a disposable tree. The second command replays the committed paired traces and writes a separate diagnostic file.

```sh
PYTHONPATH=. python qa/cognitive/retrieval.py /tmp/new-retrieval
PYTHONPATH=. python qa/cognitive/retrieval.py --oracle docs/cognition/evidence /tmp/new-oracle.json
```
