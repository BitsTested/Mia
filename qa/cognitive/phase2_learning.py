"""Session-local timing and authorized reflection probe. No model or tool calls."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import random
from statistics import fmean, median
import sys
import time
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from cognitive_lab.control import Control
from cognitive_lab.session import Session
from qa.architecture.layer_trial import fixture, HOST
from mia_acceleration import GIB

SCREEN = ROOT / 'docs/cognition/phase2/screen/raw.jsonl'
SEEDS = (9606, 9607, 9608)
KINDS = ('greeting', 'ordinary', 'complex', 'memory')


def synthetic(pattern, seed):
    # New observed duration each time. After 24 training turns change the mix.
    rng = random.Random(seed)
    for i in range(96):
        k = i % 4 if i < 24 else rng.randrange(4)
        base = 5 if pattern == 'exchangeable' else (2, 6, 13, 3)[k]
        if pattern == 'shift' and i >= 24:
            base = (4, 12, 16, 8)[k]
        seconds = round(base * rng.uniform(.72, 1.28), 5)
        yield str(i), KINDS[k], seconds, 'injected' if i in (36, 37, 38, 62) else ''


def screen():
    seen = set()
    for line in SCREEN.read_text(encoding='utf8').splitlines():
        sample = json.loads(line)
        row = sample['record']
        if sample['condition'] != 'E' or not row['calls'] or row['id'] in seen:
            continue
        seen.add(row['id'])
        mode = row['audit']['mode']
        kind = {'revision':'complex', 'decision':'complex', 'greeting':'greeting',
                'recall':'memory'}.get(mode, 'ordinary')
        yield sample['key'], kind, row['total_s'], row['failure']


def average(values):
    return round(fmean(values), 5) if values else None


def run(samples, train):
    c = Control()
    rows, times = [], []
    for i, (key, kind, actual, failure) in enumerate(samples):
        start = time.perf_counter_ns()
        global_s = c.predict('inference')
        family_s = c.predict(kind)
        c.record('inference', actual, not failure)
        c.record(kind, actual, not failure)
        times.append((time.perf_counter_ns() - start) / 1000)
        rows.append([key, kind, actual, failure, global_s, family_s])
    test = rows[train:]
    ok = [r for r in test if not r[3]]
    paired = [r for r in ok if None not in r[4:]]
    stats = dict(n=len(test), successful=len(ok), paired=len(paired),
                 failed=Counter(r[3] for r in test if r[3]), median_cost_us=median(times),
                 max_cost_us=max(times), peak_final_history=max(v['n'] for v in c.summaries().values()))
    for idx, field in ((4, 'global'), (5, 'family')):
        errors = [abs(r[2]-r[idx]) for r in paired]
        stats[field] = dict(mae_s=average(errors), drops=sum(r[idx] is None for r in test),
                            successful_drops=sum(r[idx] is None for r in ok),
                            max_abs_s=max(errors, default=None))
    return dict(train=train, stats=stats, rows=rows)


def reflection():
    state = HOST | fixture()
    session = Session(SimpleNamespace(), clock=lambda:100)
    c = session.control
    rows = []

    def check(label, observed, expected):
        rows.append(dict(case=label, observed=observed, expected=expected, passed=observed == expected))

    try:
        session.select('balanced', state)
        check('no_permission', session.reflect(state), False)
        session.grant('reflection', authorized=True)
        for field in ('available_ram_bytes', 'available_commit_bytes'):
            for value in (None, GIB):
                check(f'{field}={value}', session.reflect(state | {field:value}), False)
        session.select('reduced', state)
        check('reduced_profile', session.reflect(state), False)
        session.select('balanced', state)
        token = c.begin()
        check('busy', session.reflect(state), False)
        c.finish(token)
        for x in (1, 1, 1, 8, 9):
            c.record('ordinary', x, True)
        for x in (3, 6, 5):
            c.record('complex', x, False)
        check('post_failure_abstention', c.predict('complex'), None)
        with patch('cognitive_lab.control.time.perf_counter', side_effect=[0., .02]):
            check('budget_expired', session.reflect(state), False)
        # Inject cancellation after the snapshot, before publishing any tags.
        ticks = iter((0., .0001))

        def clock():
            tick = next(ticks)
            if tick:
                c.interrupt()
            return tick

        with patch('cognitive_lab.control.time.perf_counter', side_effect=clock):
            check('interrupted', session.reflect(state), False)
        check('nothing_published', c.inspect()['reflection'], {})
        before = c.summaries()
        start = time.perf_counter_ns()
        succeeded = session.reflect(state)
        cost_us = (time.perf_counter_ns()-start) / 1000
        check('idle', succeeded, True)
        check('estimates_unchanged', c.summaries(), before)
        question = 'review ordinary and complex latency'
        check('no_active_goal', c.suggestions(question), {})
        goal = c.add_goal('Latency review', scope='review latency', completion='Identify issues',
                          expires_at=200, authorized=True)
        check('goal', c.suggestions(question),
              {'ordinary':'review_underestimates', 'complex':'review_failures'})
        check('unrelated', c.suggestions('complex chess game'), {})
        check('new_profile', Control().summaries(), {})
        c.record('complex', 4, True)
        check('expired_failure_tag', c.suggestions(question), {'ordinary':'review_underestimates'})
        check('restored_estimate', c.predict('complex'), 4.)
        c.cancel_goal(goal)
        check('cancel_goal', c.suggestions(question), {})
        session.revoke('reflection')
        check('revoked', c.inspect()['reflection'], {})
        check('no_further_updates', session.reflect(state), False)
    finally:
        session.shutdown(wait=True)
    check('shutdown', c.summaries(), {})
    return dict(rows=rows, idle_us=cost_us, passed=sum(r['passed'] for r in rows), n=len(rows))


def main():
    groups = {}
    for pattern in ('separable', 'shift', 'exchangeable'):
        for seed in SEEDS:
            groups[f'{pattern}_{seed}'] = run(synthetic(pattern, seed), 24)
    groups['earlier_screen'] = run(screen(), 0)
    files = [SCREEN, Path(__file__).resolve(), ROOT/'cognitive_lab/session.py',
             ROOT/'cognitive_lab/control.py', ROOT/'cognitive_lab/device.py']
    print(json.dumps(dict(sha256={str(p.relative_to(ROOT)):sha256(p.read_bytes()).hexdigest() for p in files},
                          columns=['key','kind','actual_s','failure','global_s','family_s'],
                          reflection=reflection(), trials=groups), separators=(',', ':'), allow_nan=False))


if __name__ == '__main__':
    main()
