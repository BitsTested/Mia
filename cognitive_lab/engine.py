"""One request, no redirects, no generation side effects, no raw-text telemetry."""
from dataclasses import dataclass
import json
import time
from urllib.request import Request

from mia_acceleration import context_requirement
from mia_inference_http import StreamBudget
from mia_mind import AnswerCancelled, DEFAULT_MODEL, InferenceFailure, inference_failure_kind, read_chat_stream
from mia_output_contract import rejection_reason, wants_json


@dataclass(frozen=True)
class Completion:
    answer: str
    metrics: dict
    failure: str = ""


class LocalEngine:
    """Accept only an injected owned loopback adapter, never an arbitrary URL.

    The caller must verify model inventory and process ownership. All backend
    state belongs to that single serialized session. No client retry or preload.
    """
    def __init__(self, adapter, owned, profile=None):
        self.adapter, self.owned = adapter, owned
        self.profile = profile or {"num_thread": 4, "keep_alive": "5m"}

    def generate(self, messages, question, cancel):
        if cancel.is_set():
            raise AnswerCancelled()
        a = self.adapter
        payload = dict(model=DEFAULT_MODEL, messages=messages, stream=True,
                       keep_alive=self.profile["keep_alive"], options=dict(
                           num_ctx=2048, num_thread=self.profile["num_thread"],
                           num_gpu=0, num_batch=512, num_predict=320, temperature=0.2, seed=42))
        bound = context_requirement(payload)
        m = dict(bound=bound, calls=0, first_s=None)
        if bound > 2048:
            return Completion("", m, "input_exceeds_budget")
        if not self.owned():
            return Completion("", m, "runtime_unverified")
        a.cancel_event = cancel
        a.cancel_first = False
        a.observation = {"raw": "", "frames": 0}
        req = Request(f"http://127.0.0.1:{a.api_port}/api/chat", data=json.dumps(payload).encode(),
                      headers={"Content-Type": "application/json"})
        req.stream_budget = StreamBudget(90, 45, 18)
        started = time.perf_counter()
        length = 0

        def received(text):
            nonlocal length
            if len(text.rstrip()) > length:
                length = len(text.rstrip())
                req.stream_budget.progress()
                if m["first_s"] is None:
                    m["first_s"] = round(time.perf_counter()-started, 5)

        try:
            m["calls"] += 1
            with a._connect(req, 90) as stream:
                frame = read_chat_stream(stream, 1024*1024, received, cancel.is_set)
            if cancel.is_set():
                raise AnswerCancelled()
            text = frame["message"]["content"].strip()
            m.update({k: frame.get(k) for k in ("prompt_eval_count", "eval_count", "prompt_eval_duration",
                                               "eval_duration", "load_duration", "done_reason")})
            m["cache_tokens"] = a.observation.get("reused")
            if frame.get("done_reason") != "stop" or not text:
                return Completion("", m, "incomplete")
            reason = rejection_reason(text, question, "stop")
            if text.startswith("{") and not wants_json(question):
                reason = "unexpected_object"
            if reason or text.casefold() == question.strip().casefold():
                return Completion("", m, reason or "echo")
            return Completion(text, m)
        except AnswerCancelled:
            raise
        except (OSError, ValueError, MemoryError) as error:
            if cancel.is_set():
                raise AnswerCancelled() from error
            if isinstance(error, TimeoutError):
                failure = "first_text_timeout" if m["first_s"] is None else "generation_stall"
            else:
                failure = inference_failure_kind(error)
            return Completion("", m, failure)
        finally:
            m["inference_s"] = round(time.perf_counter()-started, 5)
