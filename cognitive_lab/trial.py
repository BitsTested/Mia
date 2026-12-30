"""Same one-call boundary for all controlled configurations and the interactive lab."""
import time
from mia_mind import AnswerCancelled
from .engine import Completion
from .workspace import verify


def respond(engine, space, ledger, monitor, question, cancel, *, commit=None, **optional):
    start = time.perf_counter()
    if cancel.is_set():
        raise AnswerCancelled()
    packet = space.prepare(question, ledger, monitor.report(), **optional)
    prepared = time.perf_counter()
    result = (Completion("", {"calls":0}, packet.blocked) if packet.blocked else
              engine.generate(packet.messages,question,cancel))
    checked = time.perf_counter()
    failure = result.failure or verify(result.answer, question, packet)
    accepted = "" if failure else result.answer

    def finish():
        if cancel.is_set():
            raise AnswerCancelled()
        space.finish(question,packet,accepted)

    if commit is not None:
        commit(finish)
    else:
        finish()
    end = time.perf_counter()
    return Completion(accepted, dict(**result.metrics, audit=packet.audit,
        preparation_s=round(prepared-start,6), verification_s=round(end-checked,6),
        total_s=round(end-start,6)), failure)
