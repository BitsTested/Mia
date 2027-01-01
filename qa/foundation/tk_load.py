"""Measure cache misses with verified assets. Diagnostic only, no changes to the application."""
from hashlib import sha256
import json
from pathlib import Path
import platform
import sys
from time import perf_counter
import tkinter as tk
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import mia_sprite as sprite


def timing(root, art, clip, count):
    times = []
    for i in range(count):
        before = tuple(art.sheets)
        t = perf_counter()
        image = art.frame("gym",clip,i,4)
        root.update_idletasks()
        ms = round(1000*(perf_counter()-t),3)
        png = root.tk.call(str(image),"data","-format","png")
        times.append(dict(frame=i, ms=ms, added=[k for k in art.sheets if k not in before],
                          image=sha256(png).hexdigest()))
    return times


def run(dest):
    root = tk.Tk()
    root.withdraw()
    try:
        label = tk.Label(root)
        rows=[]
        baseline=None
        for mode in ("default","direct","preload","preload","direct","default"):
            started=perf_counter()
            walk=sprite.WalkingSprite(root,label)
            art=walk.art
            assert walk.available and len(art.walk_1ef7_clips)==4
            setup=perf_counter()-started
            load=perf_counter()
            if mode=="preload":
                art.sheet(sprite.reconstructed_walk.SOURCE)
            preload=perf_counter()-load
            frames={}
            for clip in (*sprite.DIRECTIONS,"squats","cycling"):
                if mode=="direct" and clip in sprite.DIRECTIONS:
                    # Use Tk's binary PNG path for the same in-memory verified bytes.
                    with patch.object(sprite.base64,"b64encode",lambda data:data):
                        samples=timing(root,art,clip,walk.cycle.lengths[clip])
                else:
                    samples=timing(root,art,clip,walk.cycle.lengths[clip])
                frames[clip]=samples
            pixels=[[r["image"] for r in seq] for seq in frames.values()]
            if baseline is None:
                baseline=pixels
            assert pixels==baseline
            rows.append(dict(mode=mode,setup_s=setup,preload_s=preload,frames=frames))
            del art,walk
        dest.write_text(json.dumps(dict(platform=platform.platform(),tk=root.tk.call("info","patchlevel"),
                runs=rows),indent=2)+"\n")
    finally:
        root.destroy()


if __name__=="__main__":
    run(Path(sys.argv[1]))
