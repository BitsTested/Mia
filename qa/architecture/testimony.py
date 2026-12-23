"""QA-only request projection for interrupted, changing public conversations.

Exactly one isolated model and disposable profile per six-turn session. The
application never imports this. Scope excludes tools, selected evidence and
requests about local observations. Never shorten the user's text or limits.
"""
from contextlib import contextmanager
import json
from pathlib import Path
import re
import sys

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root), str(root / 'qa' / '096')]
from mia_cognition import normalize
from mia_mind import LocalModel, OutputContractError, StreamBudget
from mia_turn_facts import new_topic, allergy_turn
from mia_acceleration import context_requirement
import paired

standard_answer = LocalModel.answer
standard_chat = LocalModel._open_chat


def answer(self, message, context):
    prior = () if new_topic(message) else getattr(self, '_trial_user', ())
    self._trial = (message, context, prior)
    try:
        result = standard_answer(self, message, context)
    except OutputContractError:
        # A rejected answer cannot become testimony. Preserve only the
        # submitted user report in this disposable dialogue, never SQLite.
        self._trial_user = (*prior[-4:], message)
        raise
    else:
        self._trial_user = (*prior[-4:], message)
        return result
    finally:
        self._trial = None


def project(dispatch, payload, message, context, prior):
    if dispatch['route_reason'] not in ('dialogue','context_required') or not prior:
        return
    if any(context.get(k) for k in ('selected_file', 'relevant_memories', 'shared_memories', 'knowledge',
            'reasoning_evidence', 'grounded_recall', '_turn_facts', 'active_goals', 'recent_feedback')):
        return
    if allergy_turn(message, [{'user': q} for q in prior]):
        return
    local = normalize(message)
    if re.search(r"\b(?:you said|what did you|your (?:plan|advice|answer)|dijiste|tu respuesta|remember|recall|"
                 r"recuerd\w*|guard\w*|mia|avatar|yourself|perfil|profile|my name|mi nombre|birthday|cumpleanos|"
                 r"what time is it|que hora es|local time|hora local|today.s date|fecha de hoy|calendar|calendario|"
                 r"holiday|feriado|my location|donde estoy|mi ubicacion|how much memory|battery|bateria|"
                 r"this device|este equipo|hear me|me escuchas|offline|online|internet|your microphone|tu microfono)\b", local):
        return
    if dispatch['prompt_content_bytes'] < 1150:
        return
    system = ("You are MIA, a warm, practical offline companion. Answer directly. Prior user reports are "
              "unverified context only. Apply corrections. Don't assume missing facts or observations. "
              + ("Responde en español venezolano natural." if context['language']=='es' else "Reply in English."))
    user = "Prior user reports:\n" + json.dumps(prior,ensure_ascii=False) + "\nCurrent request:\n" + message
    trial = dict(payload,messages=[dict(role="system",content=system),dict(role="user",content=user)])
    # Admission still uses the untouched conservative byte bound. Do not
    # truncate evidence, reduce generation allowance or alter runner policy.
    if context_requirement(trial) <= 2048:
        return trial


@contextmanager
def chat(self,request,timeout):
    trial=project(self.dispatch,json.loads(request.data),*self._trial)
    if trial:
        size=sum(len(x['content'].encode()) for x in trial['messages'])
        request.data=json.dumps(trial).encode()
        request.stream_budget=StreamBudget(180,55 if size<=1050 else 110,30)
        self.dispatch.update(context_scope='qa_user_testimony', prompt_content_bytes=size)
        self._previous_prefix=None
    with standard_chat(self,request,timeout) as stream:
        yield stream


if __name__=='__main__':
    LocalModel.answer=answer
    LocalModel._open_chat=chat
    paired.main()
