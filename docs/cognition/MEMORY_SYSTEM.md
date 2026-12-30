# Experimental memory ledger

This isolated research store takes an application-private root and a stable, opaque identifier for one authenticated lab profile. It never opens or imports desktop MIA profiles. It has no network client, embedding download, scheduled worker or model access. Use synthetic fixtures until storage protection and deletion policies have been independently reviewed.

## Operator interface

```python
from tempfile import TemporaryDirectory
from cognitive_lab.ledger import Ledger, launch_inspector

with TemporaryDirectory() as root, Ledger(root, "synthetic-a") as db:
    event = db.save("Visit to Orchid field", category="episodic", authorized=True)
    label = db.save("Blue", key="badge", entities=["insignia"], related=[event], authorized=True)
    print(db.search("¿Qué insignia?"))
    db.correct(label, "Teal", entities=["insignia"], authorized=True)
    window = launch_inspector(db)
    window.mainloop()
```

Only trusted operator controls may grant authorization. Keep record IDs and profile selection outside model control. The optional local Tk inspector displays active memory, source and revision history. It allows replacement and explicit removal with confirmation. Replacing text clears old search aliases. The Python interface also supports listing records, conflict resolution, expiry cleanup and recovery. Opening a profile may initialize the store, recover a SQLite journal or back up and migrate a recognized lab schema. Ordinary lookup leaves retrieval time unchanged unless the operator chooses `record_access=True`.

## Semantics and safeguards

* Store explicitly authorized episodic, semantic, autobiographical, procedural and preference records. Working facts belong in volatile session state. No generator source is accepted. A source label and retention permission do not certify factual truth.
* IDs are random. Timestamp fields use UTC Unix seconds. Each row contains origin, category, importance, confidence, optional expiry, entity aliases and directed references to active records in the same profile. Exact repeats within the same category and slot consolidate whitespace and NFC-equivalent text without erasing distinctions in case, accents or negation. An earlier expiry wins.
* Different values for one explicit single-value key and category remain in conflict until the user resolves them. Even a search hitting only one alternative returns its conflict flag. Withhold conflicted claims. `resolve(id, authorized=True)` keeps the selected value and deletes competing active records and histories, so review alternatives first. Unkeyed free text gets no automatic contradiction detection.
* Corrections retain the prior text for inspection. Search ignores superseded text. Expiry hides an item and its references, based on the system clock. A backwards clock adjustment can expose an unpurged record. Explicit `purge_expired` or `forget` removes live rows and cascades to history and edges. Separately copied text, snapshots, prior disk blocks and quarantined databases have their own retention. Deletion provides no forensic erasure guarantee.
* A per-profile process lease prevents simultaneous sessions or replacement while open. The per-handle lock also serializes cross-thread calls. SHA-256 names avoid using a profile ID as a path. They provide no authentication. Protect the root against other users, use OS volume encryption where needed and verify inherited ACLs on Windows. The ledger itself is plaintext. POSIX profile directories and files require owner-only mode. This design assumes a trusted local account and trusted parent directory.
* `snapshot = db.backup(authorized=True)` writes a validated SQLite snapshot alongside the live store. After closing that profile, `Ledger.restore(root, profile, snapshot, authorized=True)` checks the filename digest, profile, version, structural and foreign-key integrity and pending journals. It preserves the previous file under a quarantine name before atomic replacement. Never restore untrusted snapshots. A checksum detects corruption and cannot authenticate hostile edits. Storage loss can affect all local copies. A synthetic v1 lab database migrates to v2 with a prior snapshot and transactional addition of retrieval timestamps. Production upgrades are outside this experiment.

## Retrieval and evidence

An ephemeral SQLite FTS5 index shortlists up to 128 rows, with a scan fallback if unavailable or the query exceeds 48 distinct terms. Casefolded, accent-preserving tokens come from the record text, slot and explicit aliases. Coverage of distinct search terms contributes 78%, importance 12%, source confidence 6% and inverse age in days 4%. The result is a retrieval ordering. It is uncalibrated. Index construction scales with active and expired data at open. High-frequency terms can crowd the shortlist. A lexical match cannot establish entailment or resolve homonyms. Bilingual matches here use explicit aliases. Local vector retrieval requires separate quality and memory comparisons before integration.

Hosted Linux x86-64, Python 3.12.14, SQLite 3.53.1, temporary storage in memory. Two disposable profiles of 256 records each, 126,976 bytes per live database. Reopen each at four **simulated** intervals of 1 hour, 24 hours, 7 days and 30 days. At each interval query 32 identifiers per profile in both languages. Each result must contain exactly the expected profile-specific record. Times below exclude inference and include no persistent access logging. Each mode has eight opens. P90 and p95 use nearest rank.

Initial ledger at `498b57e` before the equal-rank correction

| Mode | Correct | Open median / max ms | Retrieval median / p90 / p95 / max ms |
| --- | --- | --- | --- |
| In-memory FTS5 | 512/512 | 2.8528 / 6.1241 | 0.0363 / 0.0628 / 0.1148 / 2.1911 |
| Scan fallback | 512/512 | 0.7656 / 10.6051 | 1.5236 / 3.2093 / 3.7152 / 32.0382 |

The initial 12 tests passed but a new 150-row regression showed that an equal-rank FTS shortlist could omit the latest inserted item before scoring. Ties now prefer the latest modification time then the latest row ID. An older row corrected most recently also wins this fixture. This narrowly fixes equal ranks. The behavior of the 128-row cutoff for different ranks remains experimental.

Updated ledger SHA-256 `f7e5c12fe25d844890e4806348ad78f1237d6c5347c86aa27a7069319bd80bad`, same synthetic protocol

| Mode | Correct | Open median / max ms | Retrieval median / p90 / p95 / max ms |
| --- | --- | --- | --- |
| In-memory FTS5 | 512/512 | 3.3704 / 4.4074 | 0.0319 / 0.1348 / 0.1931 / 1.0818 |
| Scan fallback | 512/512 | 0.6114 / 0.9496 | 1.3539 / 2.0755 / 2.4521 / 4.5228 |

The update passed 13 tests. Run-to-run timing varied even with unchanged scan logic. These observations support a correctness change only. A separate Tk smoke test on Xvfb selected and corrected a record and tested both declined and confirmed deletion using controlled modal responses. These results cover synthetic deterministic lookup, software controls and reopen behavior only. Physical Ally latency, natural-language accuracy, Windows locking and ACLs, real elapsed retention and multi-user security remain unverified.

```sh
python -m unittest discover -s tests -p test_lab_ledger.py
PYTHONPATH=. python tests/test_lab_ledger.py --benchmark
PYTHONPATH=. python tests/test_lab_ledger.py --inspector-smoke
```
