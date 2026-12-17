"""Compare equivalent read-only local observations on one idle test listener."""
import json
from statistics import median
from time import perf_counter
from urllib.request import ProxyHandler, Request, build_opener


def probe_timings(port, pairs=6):
    from mia_mind import NoRedirect
    from mia_runtime import _local_json

    if type(port) is not int or not 1 <= port <= 65535 or port == 11434:
        raise ValueError("Use only an isolated test instance")

    def before(endpoint, port):
        # Match 1770117's three reads without logging the inventory.
        opener = build_opener(ProxyHandler({}), NoRedirect())
        with opener.open(Request(f"http://127.0.0.1:{port}/api/{endpoint}"), timeout=2) as response:
            raw = response.read(1024*1024+1)
        if len(raw) > 1024*1024:
            raise ValueError("Oversized diagnostic response")
        return json.loads(raw)

    samples = {"before_ms": [], "after_ms": []}
    for i in range(pairs):
        order = (("before_ms", before), ("after_ms", _local_json))
        observations = []
        for key, read in (reversed(order) if i % 2 else order):
            start = perf_counter()
            observations.append([read(endpoint, port) for endpoint in ("version", "ps", "tags")])
            samples[key].append(round((perf_counter() - start) * 1000, 3))
        if observations[0] != observations[1] or observations[0][1]["models"] != []:
            raise ValueError("Requires an unchanged, idle instance")
    return {"scope": "Three local HTTP reads per sample, alternating order, unloaded. No inference.",
            **samples, "medians_ms": {key: median(values) for key, values in samples.items()}}
