"""Offline counter fixtures only. Run in a separate interpreter from live QA."""
import json
from types import SimpleNamespace
from unittest.mock import patch

import mia_rc_native as native


def snapshots():
    # No NativeModel, binary, HTTP client, weights, or allocator in this test.
    for ram, commit, cold, warm in (
        (3.77, 4, True, True),
        (1.75, 4, False, True),
        (4, 1.75, False, True),
        (3.77, None, False, False),
        (0.79, 4, False, False),
    ):
        fixture = dict(available_ram_bytes=int(ram * native.GIB),
                       available_commit_bytes=None if commit is None else int(commit * native.GIB))
        subject = SimpleNamespace(_stats={})
        with patch.object(native, "device_status", return_value=fixture):
            decisions = [native.NativeModel._memory_ok(subject, resident) for resident in (False, True)]
        assert decisions == [cold, warm]
        yield dict(simulated=True, ram_gib=ram, commit_gib=commit, **subject._stats,
                   fresh=decisions[0], resident=decisions[1])


if __name__ == "__main__":
    print(json.dumps(list(snapshots()), indent=2))
