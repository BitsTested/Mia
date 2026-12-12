"""Real Tk renderer and exercise-source regression under native virtual display."""
import hashlib,json,os,sys,tkinter as tk
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from PIL import ImageGrab
from mia_character import DIRECTIONS,WIDTH,HEIGHT
import mia_animation_084 as original
import mia_walk_1ef2 as candidate
from mia_sprite import CharacterArt,WalkingSprite
from mia_avatar_context import completed_activity
OUT=Path("docs/roadmaps/evidence/092-1ec/1ef2-walk-v2")
root=tk.Tk();root.geometry("560x380");root.configure(bg="#20252e");root.title("MIA integrated walking candidate — renderer")
label=tk.Label(root,bg="#20252e");label.pack(expand=True)
status=tk.Label(root,bg="#20252e",fg="white");status.pack()
os.environ["MIA_WALK_INTERPOLATED"]="0"
old=CharacterArt(root)
os.environ["MIA_WALK_INTERPOLATED"]="1"
sprite=WalkingSprite(root,label);sprite.divisor=1
assert sprite.art.walk_1ef2_data is not None
assert all(sprite.cycle.lengths[d]==20 for d in DIRECTIONS)
rows=[]
def pixels(im,path):
    im.write(str(path),format="png")
    return hashlib.sha256(path.read_bytes()).hexdigest()
for d in DIRECTIONS:
    sprite.start(d);sprite.clear_timer()
    for i in range(20):
        assert sprite.cycle.current()==(d,i) or i==0 and sprite.cycle.current()==(d,10)
        # Explicit phase assignment checks all slots, independent of contact restart.
        sprite.cycle.phase=i;sprite.render();root.update()
        assert (sprite.image.width(),sprite.image.height())==(WIDTH,HEIGHT)
        if i%2==0:
            before=old.frame("gym",d,i//2,1)
            assert pixels(before,OUT/"_old.png")==pixels(sprite.image,OUT/"_new.png"),(d,i)
        if i==7:
            status.configure(text=d+" — new midpoint 7 / 20");root.update()
            ImageGrab.grab(bbox=(root.winfo_rootx(),root.winfo_rooty(),
                                root.winfo_rootx()+root.winfo_width(),root.winfo_rooty()+root.winfo_height())).save(OUT/(d+"-native.png"))
        sprite.cycle.advance()
    assert sprite.cycle.current()==(d,0)
    rows.append({"direction":d,"native_frames":20,"original_frames_pixel_equal":10,"dimensions":[WIDTH,HEIGHT],"wrap":True})
    assert completed_activity({"outfit":"gym","clip":d,"artwork":candidate.SOURCE,"cycles":1})
    sprite.stop()
exercise_count=0
for clip in ("curls","triceps","lateral_raises","squats","cycling"):
    for i in range(original.MOTION_LENGTHS[clip]):
        before=old.frame("gym",clip,i,1);after=sprite.art.frame("gym",clip,i,1)
        assert old.source_for_frame("gym",clip,i)==sprite.art.source_for_frame("gym",clip,i)
        assert pixels(before,OUT/"_old.png")==pixels(after,OUT/"_new.png"),(clip,i)
        exercise_count+=1
for name in ("_old.png","_new.png"):(OUT/name).unlink(missing_ok=True)
root.destroy()
report={"native_walk":rows,"exercise_cells_pixel_identical":exercise_count,"scope":"Real Tk renderer; not physical screen or visual approval."}
(OUT/"native-audit.json").write_text(json.dumps(report,indent=2),encoding="utf8")
print(json.dumps(report),flush=True)
