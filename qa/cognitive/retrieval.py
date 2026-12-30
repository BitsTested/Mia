"""Matched synthetic retrieval ablation. No installed profiles, models or network.

PYTHONPATH=. python qa/cognitive/retrieval.py /path/to/empty/scratch/output
"""
from collections import defaultdict
from hashlib import sha256
from itertools import groupby
import json
import math
from pathlib import Path
import platform
import random
import sqlite3
import statistics
import sys
import tempfile
from time import perf_counter_ns

from cognitive_lab.ledger import Ledger, _tokens

SEEDS = (807, 1193, 1997, 5227)
DAY = 86400
START = 1797984000
CLOCKS = (1, 24 * 7, 24 * 30)
MODES = ("text", "aliases", "no_age", "scan", "fts")
ANIMALS = (("fox", "zorro"), ("cat", "gato"), ("horse", "caballo"), ("dog", "perro"),
           ("eagle", "águila"), ("bear", "oso"), ("wolf", "lobo"), ("lynx", "lince"),
           ("falcon", "halcón"), ("deer", "ciervo"), ("panda", "oso panda"), ("duck", "pato"))
COLORS = (("gray", "gris"), ("brown", "marrón"), ("green", "verde"), ("white", "blanco"),
          ("red", "rojo"), ("yellow", "amarillo"), ("blue", "azul"), ("black", "negro"))


def corpus(seed):
    """Annotate desired records from event identity before executing any search."""
    rng = random.Random(seed)
    rows, questions = [], []
    values = iter(rng.sample(range(10000, 99999), 400))

    def save(description, days=0, **metadata):
        row_id = len(rows)
        rows.append((START - DAY * days, row_id, dict(text=f"{description} {next(values)}", **metadata)))
        return row_id

    def ask(category, prompt, expected):
        questions.append((category, prompt, expected))

    animals = rng.sample(ANIMALS, 12)
    colors = rng.sample(COLORS, 8)
    for index in range(6):
        animal, color = animals[index], colors[index]
        # Balance both directions across each six-query subset.
        src = (index + int(seed > 1500)) % 2
        dest = 1 - src
        codes = ("label", "etiqueta")
        alias = index < 3
        template = ("What was my {}?", "¿Recuerdas mi {}?")
        for a, c in ((animal, color), (animal, colors[index + 1]), (animals[index + 1], color)):
            source = f"{c[src]} {a[src]}" if src == 0 else f"{a[src]} {c[src]}"
            target = f"{c[dest]} {a[dest]}" if dest == 0 else f"{a[dest]} {c[dest]}"
            rid = save(f"{codes[src]} {source}", days=rng.randint(0, 3),
                       entities=[target] if alias else [], category="episodic")
            if a == animal and c == color:
                ask("same", template[src].format(f"{codes[src]} {source}"), rid)
                ask("translated" if alias else "unaliased", template[dest].format(target), rid)
        # The newest event is the target. The prior one was slightly more important.
        shelf = f"rack{rng.randrange(1000,9999)}x{index}"
        save(shelf, days=rng.randint(8, 28), importance=.6, category="episodic")
        fresh = save(shelf, category="episodic")
        ask("newest", f"Latest {shelf}?", fresh)
        # Named provenance, independent of importance. The older record happens
        # to be higher confidence. A ranking is not verification.
        box = f"bin{rng.randrange(1000,9999)}x{index}"
        verified = save(box, days=8, source="operator")
        save(box, source="confirmed_transcript", confidence=.2)
        ask("operator", f"Operator's {box}?", verified)
        # The temporary record expires on day two.
        passcode = f"pass{rng.randrange(1000,9999)}x{index}"
        permanent = save(passcode, days=3)
        temporary = save(passcode, expires_at=START+2*DAY)
        ask("expiry", f"Current {passcode}?", [temporary, permanent, permanent])
        slot = f"tag{rng.randrange(1000,9999)}x{index}"
        save("ticket", key=slot)
        save("ticket", key=slot)
        ask("conflict", slot, "flag")
        ask("missing", f"Missing {slot}z?", None)
        # A partial match to a label never seen in this profile is a hard negative.
        ask("partial", f"{codes[src]} {animals[index+6][src]}?", None)
    # A single common term leaves FTS rank tied across more than 128 candidates.
    for i in range(160):
        latest = save("procession", days=159-i, category="episodic")
    ask("dense", "Latest procession?", latest)
    rng.shuffle(rows)
    rows.sort(key=lambda r: r[0])
    rng.shuffle(questions)
    return rows, questions


def baselines(active, question):
    """Overlap controls share the ledger's tokenization and tie-breaks."""
    query = _tokens(question)
    ranked = defaultdict(list)
    for order, (timestamp, rid, fields, terms, extended) in enumerate(active):
        base = len(query & terms)
        all_terms = len(query & extended)
        if base:
            ranked["text"].append((base, timestamp, order, rid))
        if all_terms:
            ranked["aliases"].append((all_terms, timestamp, order, rid))
            score = (.78 * all_terms/len(query) + .12*fields.get("importance", .5)
                     + .06*fields.get("confidence", 1.))
            ranked["no_age"].append((score, timestamp, order, rid))
    return {mode: [t[-1] for t in sorted(ranked[mode], reverse=True)[:5]]
            for mode in MODES[:3]}


def timing(samples):
    ordered = sorted(samples)
    return dict(n=len(samples), median_ms=round(statistics.median(samples), 5),
                p95_ms=ordered[math.ceil(.95*len(samples))-1], max_ms=max(samples))


def benchmark(root):
    outcomes, traces, opens = [], [], []
    for seed in SEEDS:
        rows, tasks = corpus(seed)
        profile = f"exercise-{seed}"
        now = 0
        ids = {}
        with Ledger(root, profile, use_fts=False, clock=lambda: now) as db:
            for now, rid, fields in rows:
                ids[db.save(**fields, authorized=True)] = rid
            assert len(ids) == len(rows)
        traces.append(dict(seed=seed, events=rows, queries=tasks))
        for stage, hours in enumerate(CLOCKS):
            now = START + 3600*hours
            active = []
            for stamp, rid, item in rows:
                if item.get("expires_at", now+1) <= now:
                    continue
                terms = _tokens(item["text"]+" "+item.get("key", ""))
                active.append((stamp, rid, item, terms, terms | _tokens(" ".join(item.get("entities", [])))))
            batch = []
            for i, (kind, prompt, target) in enumerate(tasks):
                expected = target[stage] if isinstance(target, list) else target
                batch.append(dict(seed=seed, hours=hours, task=i, kind=kind, expected=expected,
                                  **baselines(active, prompt)))
            # Reopen the exact same database in both modes. Counterbalance arm order.
            for fts in ((False, True) if (SEEDS.index(seed)+stage)%2 else (True, False)):
                mode = "fts" if fts else "scan"
                start = perf_counter_ns()
                with Ledger(root, profile, use_fts=fts, clock=lambda: now) as db:
                    opened = (perf_counter_ns()-start)/1e6
                    if db.fts != fts:
                        raise RuntimeError("SQLite FTS5 unavailable, cannot report matched control")
                    opens.append(dict(seed=seed, hours=hours, mode=mode, ms=opened, bytes=db.path.stat().st_size))
                    for i, (_, query, _) in enumerate(tasks):
                        t = perf_counter_ns()
                        results = db.search(query, limit=5)
                        batch[i][mode+"_ms"] = (perf_counter_ns()-t)/1e6
                        batch[i][mode] = [ids[row["id"]] for row in results]
                        if results and results[0]["status"] == "conflict":
                            batch[i][mode+"_flag"] = True
            outcomes.extend(batch)
    return outcomes, traces, opens


def report(rows, opens):
    summary = {"platform": platform.platform(), "python": platform.python_version(),
               "sqlite": sqlite3.sqlite_version,
               "ledger_sha256": sha256(Path("cognitive_lab/ledger.py").read_bytes()).hexdigest(),
               "opens": opens, "timing": {}, "outcomes": {}, "newest_by_hour": {}}
    for mode in MODES[3:]:
        summary["timing"][mode] = dict(
            lookup=timing([r[mode+"_ms"] for r in rows]),
            reopen=timing([r["ms"] for r in opens if r["mode"]==mode]))
    for group, bucket in groupby(sorted(rows, key=lambda x:x["kind"]), key=lambda x:x["kind"]):
        items = list(bucket)
        stats = {"n":len(items), "scan_fts_top5_disagree":sum(r["scan"]!=r["fts"] for r in items)}
        for mode in MODES:
            if group == "conflict":
                if mode in MODES[3:]:
                    stats[mode] = {"flagged": sum(bool(r.get(mode+"_flag")) for r in items)}
            elif group in ("partial", "missing"):
                stats[mode] = {"empty":sum(not r[mode] for r in items)}
            else:
                stats[mode] = dict(hit1=sum(r["expected"] in r[mode][:1] for r in items),
                                   hit5=sum(r["expected"] in r[mode] for r in items))
        summary["outcomes"][group] = stats
    for hour in CLOCKS:
        subset=[r for r in rows if r["kind"]=="newest" and r["hours"]==hour]
        summary["newest_by_hour"][hour]=dict(n=len(subset),
            **{m:sum(r["expected"] in r[m][:1] for r in subset) for m in MODES})
    return summary


def main(output):
    output.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory() as root:
        outcomes, bank, opens = benchmark(root)
    for key, data in (("cases",bank), ("raw",outcomes), ("summary",report(outcomes,opens))):
        with (output / f"retrieval-{key}.json").open("x", encoding="utf-8") as stream:
            json.dump(data,stream,ensure_ascii=False,indent=2 if key=="summary" else None,separators=(",",":"))
            stream.write("\n")


def oracle_probe(source, output):
    """Benchmark-only reranking with ideal, externally supplied intent metadata.

    Compare *top five from the ledger* unchanged, strict lexical coverage, and
    structured constraints. Do not feed the labelled target into reranking.
    """
    corpus_path = source / "retrieval-original-cases.json"
    banks = {b["seed"]: b for b in json.loads(corpus_path.read_text(encoding="utf-8"))}
    probes = {}
    for revision in ("original", "fixed"):
        raw = "retrieval-original-raw.json" if revision == "original" else "retrieval-raw.json"
        data = json.loads((source / raw).read_text(encoding="utf-8"))
        counts, interventions = {}, []
        for row in data:
            bank = banks[row["seed"]]
            event = {rid: (stamp, fields) for stamp, rid, fields in bank["events"]}
            task, query, _ = bank["queries"][row["task"]]
            # Structured task annotations are oracle inputs, not an NLU result.
            recent = task in {"dense", "newest", "expiry"}
            source_filter = "operator" if task == "operator" else None
            required = _tokens(query)
            terms = required
            if recent or source_filter:
                # Fixture generator places the search entity in the last slot.
                terms = _tokens(query.split()[-1])
            candidates = row["fts"] if not row.get("fts_flag") else []
            strict, structured = [], []
            for rid in candidates:
                stamp, fields = event[rid]
                words = _tokens(" ".join([fields["text"], *fields.get("entities", []), fields.get("key", "")]))
                if required <= words:
                    strict.append(rid)
                if terms <= words and (not source_filter or source_filter == fields.get("source", "user")):
                    structured.append(rid)
            if recent:
                structured.sort(key=lambda rid: event[rid][0], reverse=True)

            def top(seq):
                return seq[0] if seq else None

            if top(strict) != top(candidates) or top(structured) != top(candidates):
                interventions.append([row["seed"],row["hours"],row["task"],top(strict),top(structured)])
            # A flagged conflict requires withholding, just as a missing item does.
            expected = None if task == "conflict" else row["expected"]
            tally = counts.setdefault(task, dict(n=0, ledger=0, strict=0, structured=0))
            tally["n"] += 1
            for mode, values in [("ledger", candidates), ("strict", strict), ("structured", structured)]:
                tally[mode] += int(top(values) == expected)
        probes[revision] = dict(counts=counts,
            columns=["seed","hours","task","strict_top","structured_top"], changed_only=interventions)
    with output.open("x",encoding="utf-8") as f:
        json.dump(probes,f,separators=(",",":"))
        f.write("\n")


if __name__ == "__main__":
    if sys.argv[1] == "--oracle":
        oracle_probe(Path(sys.argv[2]), Path(sys.argv[3]))
    else:
        main(Path(sys.argv[1]))
