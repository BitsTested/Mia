"""Observable system facts, scoped to one experimental session."""
from collections import deque
import math
import time


class Monitor:
    FIELDS = {
        "model": ("Model identity changed", "recheck compatibility"),
        "engine": ("Engine changed", "check local backend"),
        "gpu_active": ("GPU execution changed", "verify placement and compute again"),
        "recognition": ("Speech availability changed", "confirm transcript or type"),
        "memory": ("Memory access changed", "verify the private store"),
        "low_ram": ("Memory pressure changed", "reassess background work"),
        "tools": ("Tool inventory changed", "recheck permission"),
        "transcript_uncertain": ("Speech confidence changed", "require review"),
        "available": ("Runtime availability changed", "probe the owned process"),
    }

    def __init__(self, *, clock=time.time, last_close=None):
        self._clock = clock
        self.started = clock()
        self.gap_s = None if last_close is None or last_close > self.started else int(self.started-last_close)
        self.events = deque(maxlen=24)
        self._facts = {}

    def observe(self, **readings):
        # Only a trusted local adapter can call this. Never merge user or generated dictionaries.
        for key,value in readings.items():
            if key not in self.FIELDS:
                raise ValueError("Unrecognized instrument")
            if key in ("engine","model","tools"):
                if value is not None and (not isinstance(value,str) or len(value)>64 or "<|" in value):
                    raise ValueError("Invalid inventory")
            elif value is not None and type(value) is not bool:
                raise ValueError("Expected observed flag or unknown")
        for key,value in readings.items():
            if key in self._facts and value != self._facts[key]:
                effect,action = self.FIELDS[key]
                self.events.append(dict(time=self._clock(),field=key,was=self._facts[key],
                                        now=value,effect=effect,check=action))
            self._facts[key] = value

    def report(self):
        return {"app":"MIA 0.9.6 lab","local":True,"internet":"disabled","permissions":"no actions",
                "uptime_s":int(max(0,self._clock()-self.started)),
                "previous_close_to_start_s":self.gap_s, **self._facts}


class Calibration:
    """Outcome calibration for known checks only. No model opinion used as truth."""
    def __init__(self):
        self._cells = [[0,0.,0] for _ in range(10)]
        self._sq = 0.
        self.false_high = 0

    def observe(self, probability, correct):
        if type(correct) is not bool or not math.isfinite(probability) or not 0 <= probability <= 1:
            raise ValueError("Expected probability and verified result")
        b = self._cells[min(9,int(probability*10))]
        b[0] += 1
        b[1] += probability
        b[2] += correct
        self._sq += (probability-correct)**2
        self.false_high += probability >= .8 and not correct

    def metrics(self):
        n = sum(b[0] for b in self._cells)
        return dict(n=n,ece=sum(abs(s-c) for _,s,c in self._cells)/n if n else None,
                    brier=self._sq/n if n else None,false_high=self.false_high)
