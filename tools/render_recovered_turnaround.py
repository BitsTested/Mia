"""Render five fixed views from the recovered MIA figure in Blender."""
import argparse
import bpy
import math
import sys
from mathutils import Vector
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("output", type=Path)
parser.add_argument("--save-study", type=Path)
args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
dest = args.output
dest.mkdir(parents=True, exist_ok=True)
scene=bpy.context.scene
cam=scene.camera

if args.save_study:
    # Preserve the recovered rest geometry and store a reversible muscle-volume
    # adjustment. Joint locations, face, hands and pelvic landmarks stay fixed.
    body = bpy.data.objects["MIA body"]
    body.shape_key_add(name="Recovered base")
    shape = body.shape_key_add(name="MIA illustrated athletic proportions")
    exp = math.exp
    for vertex in body.data.vertices:
        x,y,z = vertex.co
        side = 1 if x >= 0 else -1
        ax = abs(x)
        shoulder = exp(-((ax-.173)/.036)**2-((z-1.363)/.085)**2)
        upper_arm = exp(-((ax-.236)/.042)**2-((z-1.245)/.09)**2)
        thigh = exp(-((z-.694)/.106)**2)
        calf = exp(-((z-.338)/.082)**2)
        outer_hip = exp(-((ax-.145)/.065)**2-((z-.865)/.083)**2)
        lat = exp(-((ax-.135)/.044)**2-((z-1.244)/.085)**2) * max(0,min(1,y/.06))
        outer_leg = max(0,min(1,(ax-.056)/.05))
        support = min(1, ax/.075)
        dx = side * (.012*shoulder + .008*upper_arm + .009*lat + .008*outer_hip
                     + outer_leg * (.016*thigh + .011*calf))
        dy = -.014 * thigh * support * max(0,min(1,-y/.09))
        dy += .011 * calf * support * max(0,min(1,y/.08))
        dy += .014 * outer_hip * max(0,min(1,y/.08))
        shape.data[vertex.index].co = (x+dx,y+dy,z)
    shape.value = 1
    bpy.ops.wm.save_as_mainfile(filepath=str(args.save_study.resolve()))

for name, degrees in (("front",0),("three-quarter-front",-35),("side",-85),
                      ("three-quarter-rear",-137),("rear",180)):
    angle=math.radians(degrees)
    cam.location=(4*math.sin(angle),-4*math.cos(angle),.95)
    cam.rotation_euler=(Vector((0,0,.85))-cam.location).to_track_quat("-Z","Y").to_euler()
    scene.render.filepath=str(dest/(name+".png"))
    bpy.ops.render.render(write_still=True)
