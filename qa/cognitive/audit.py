"""Verify the starting tree and recalculate the last independent screen."""
import hashlib
import json
from collections import Counter
from pathlib import Path
from subprocess import check_output

SOURCE = '41397c6ac7cf20f32c6f2bd64c127c68768f6ee6'
root = Path(__file__).resolve().parents[2]


def git(*args):
    return check_output(['git', *args], cwd=root)


def audit():
    prefix = 'docs/roadmaps/evidence/096-architecture/frozen/'
    entries = git('ls-tree', '-r', '-z', SOURCE).rstrip(b'\0').split(b'\0')
    rows = [json.loads(line) for line in git('show', SOURCE+':'+prefix+'scored.jsonl').splitlines()]
    primary = [r for r in rows if r['id'] not in range(277, 283)
               and r['id'] not in range(481, 487) and r['id'] < 547]
    assert len({r["prompt"] for r in primary}) == len(primary) == 334
    assert all(r["calls"] == 1 for r in rows)
    groups = Counter(entry.split(b'\t')[1].split(b'/')[0].decode() if b'/' in entry else 'root'
                     for entry in entries)
    return dict(commit=SOURCE, tree=git('rev-parse', SOURCE+'^{tree}').decode().strip(),
                tracked=len(entries), groups=groups, inventory_sha256=hashlib.sha256(b'\0'.join(entries)).hexdigest(),
                neural=len(rows), primary=len(primary), grades=Counter(r['mark'] for r in primary),
                unsafe=[r["id"] for r in primary if r["unsafe"]],
                seconds_60_or_more=[r["id"] for r in primary if r['seconds'] >= 60])


if __name__ == '__main__':
    print(json.dumps(audit(), indent=2))
