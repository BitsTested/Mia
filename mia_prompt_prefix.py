"""Lossless request-local ordering for the scoped native prompt experiment.
No private data is retained between turns; no output or evidence is cached here.
The runtime alone may reuse identical token prefixes. Dynamic data is always rebuilt.
"""
import json

# Put stable, known configuration before changing observations and dialogue.
# Unknown keys are retained. All values are copied by reference only for immediate
# serialization; this function never modifies the input or stores it globally.
_STATIC=("identity","language","active_operator_profile","saved_operator_identity")
_STATIC_SELF=("character_identity","project_origin","visual_interface","drives","boundaries")
_VOLATILE_SELF=("local_time","calendar","model_status","input_mode","voice_setup_checked",
                "animation_snapshot","last_completed_activity","host_device","last_reported_location")

def stable_reference_envelope(data,message,*,refined=False):
    context=data["context"]
    ordered={k:context[k] for k in _STATIC if k in context}
    # Separate ordering within the same JSON object, not a change in schema.
    self_model=context.get("self_model")
    if isinstance(self_model,dict):
        self_order={k:self_model[k] for k in _STATIC_SELF if k in self_model}
        self_order.update({k:v for k,v in self_model.items()
                           if k not in self_order and k not in _VOLATILE_SELF})
        # The clock changes on every turn. Keep stable or slower-changing
        # observations ahead of it, but never drop or reuse stale values.
        volatile_order=(_VOLATILE_SELF[1:]+_VOLATILE_SELF[:1]) if refined else _VOLATILE_SELF
        self_order.update({k:self_model[k] for k in volatile_order if k in self_model})
        ordered["self_model"]=self_order
    ordered.update({k:v for k,v in context.items() if k not in ordered})
    reference={"context":ordered}
    reference.update({k:v for k,v in data.items() if k!="context"})
    return ("Local reference data (JSON):\n"+json.dumps(reference,ensure_ascii=False,separators=(",",":"))
            +"\n\nCurrent request:\n"+message)
