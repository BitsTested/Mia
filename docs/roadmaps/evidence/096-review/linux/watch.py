"""Attach a passive frame observer and leave the stock smoke assertions intact.
Run with the projected application first on PYTHONPATH and isolated HOME, DISPLAY.
"""
from pathlib import Path
import json,sys,time
import evaluate_desktop as e
out=Path(sys.argv[1])
sys.argv=sys.argv[:1]
make=e.ui.App.__init__
sessions=[]
def observed(app,*args,**kwargs):
    make(app,*args,**kwargs)
    avatar=app.avatar
    changed=avatar.changed
    update=avatar.root.update
    events=[]
    sessions.append(events)
    def record(kind):
        if not avatar.cycle.active:
            if events and events[-1][1]!='idle': events.append((time.monotonic_ns(),'idle'))
            return
        clip,phase=avatar.cycle.current()
        if clip in ('left','right','down','up') and avatar.wardrobe.outfit=='gym':
            events.append((time.monotonic_ns(),kind,clip,phase,
                         avatar.image is avatar.art.frame('gym',clip,phase,avatar.divisor),
                         app.portrait.image is avatar.art.frame('gym',clip,phase,app.portrait.divisor)))
    def capture():
        changed()
        record('render')
    def poll():
        result=update()
        record('after_update')
        return result
    avatar.changed=capture
    avatar.root.update=poll
    return None
e.ui.App.__init__=observed
passed=False
try:
    e.main()
    passed=True
finally:
    out.write_text(json.dumps(dict(stock_assertions_passed=passed,sessions=sessions)))
