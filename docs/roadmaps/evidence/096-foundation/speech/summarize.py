"""Recompute matched recognition and synthesis diagnostics from raw records."""
from pathlib import Path
from statistics import median
from math import ceil
import json

root = Path(__file__).parent
read = lambda name: [json.loads(line) for line in (root/name).read_text().splitlines()]


def dist(values):
    x = sorted(values)
    return dict(median=round(median(x), 6), p95=round(x[ceil(.95*len(x))-1], 6),
                maximum=round(x[-1], 6))


def asr(records):
    groups = {}
    ids = set()
    waves = {}
    for row in records:
        clip, mode = row['id'], row['mode']
        assert (clip, mode) not in ids
        ids.add((clip, mode))
        assert waves.setdefault(clip, row['pcm_sha256']) == row['pcm_sha256']
        assert row['timings']['repair_attempts'] == 0
        group = ('clean_en' if clip < 10 else 'clean_es' if clip < 14 else
                 'nonspeech' if clip >= 20 else row['group'])
        groups.setdefault(group, {}).setdefault(mode, []).append(row)
    assert len(ids) == 48 and len(waves) == 21
    for variants in groups.values():
        for key, batch in variants.items():
            words = sum(r['words'] for r in batch)
            errors = sum(r['errors'] for r in batch)
            variants[key] = dict(n=len(batch), words=words, errors=errors,
                                 wer=round(errors/words, 5) if words else None,
                                 exact=sum(r['errors']==0 for r in batch) if words else None,
                                 no_draft=sum(not r['suggestion'] for r in batch),
                                 seconds=dist(r['seconds'] for r in batch))
    return groups


def tts(records):
    arms = {}
    first_run = []
    for row in records:
        if 'arm' in row:
            batch = arms[row['arm']] = []
        elif row.get('voice') == 'Dora':
            batch.append(row)
    assert len(arms)==2 and all(len(v)==3 for v in arms.values())
    for arm, batch in arms.items():
        scripts = [''.join(c['text'] for c in r['clips']) for r in batch]
        assert not first_run or first_run == scripts
        first_run = scripts
        assert all(len(r['clips']) == len(r['cues']) and all(r['cues']) and
                   r['first_audible_s'] is None for r in batch)
        arms[arm] = dict(n=len(batch), peak_child_rss_kib=max(r['worker_peak_rss_kib'] for r in batch),
                         first_ready_s=dist(r['first_ready_s'] for r in batch),
                         full_ready_s=dist(r['all_ready_s'] for r in batch),
                         total_ready_s=round(sum(r['all_ready_s'] for r in batch), 6),
                         cpu_s=round(sum(r['worker_cpu_s'] for r in batch), 6))
    return arms


print(json.dumps(dict(synthetic=asr(read('asr.jsonl')[1:]), dora=tts(read('raw.jsonl'))),
                 ensure_ascii=False, indent=2))
