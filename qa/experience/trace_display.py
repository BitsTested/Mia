"""Observe Tk callbacks alongside the unmodified sampled desktop assertions."""
import json
from time import monotonic
from unittest.mock import patch
import evaluate_desktop
from mia_sprite import WalkingSprite

render = WalkingSprite.render
wait = evaluate_desktop.wait
events = []
start = monotonic()


def trace_render(sprite):
    result = render(sprite)
    if sprite.cycle.active:
        events.append(["render", *sprite.cycle.current(), round(monotonic()-start,6)])
    return result


def trace_wait(root, predicate, seconds=10):
    if predicate.__name__ != "observed_full_loop":
        return wait(root, predicate, seconds)
    def observe():
        complete = predicate()
        events.append(["sample", round(monotonic()-start,6)])
        return complete
    return wait(root, observe, seconds)


if __name__ == "__main__":
    try:
        with patch.object(WalkingSprite,"render",trace_render),patch.object(evaluate_desktop,"wait",trace_wait):
            evaluate_desktop.main()
    finally:
        print(json.dumps(dict(origin="Python callbacks, not physical display scanout",events=events)))
