"""Project Mia desktop icon, derived from the original 32x48 overworld walk art."""
import base64
import os
import struct
import tempfile
import zlib
from pathlib import Path
from mia_atlas_cleanup import decode_indexed, _chunk, SIGNATURE

SOURCE=Path(__file__).resolve().parent/"assets"/"sprites"/"mia-walk.png.b64"
SIZES=(32,48,64,96,128)

def icon_images():
    w,h,_,palette,alpha,pixels=decode_indexed(base64.b64decode(SOURCE.read_text().strip(),validate=True))
    if (w,h)!=(96,192):
        raise ValueError("Invalid overworld artwork")
    # Middle cell of the front-facing walking row. Retain hard pixel edges.
    frame=[pixels[y*w+32:y*w+64] for y in range(48)]
    result=[]
    for size in SIZES:
        height=min(size,48*max(1,size//48))
        width=round(32*height/48)
        left,top=(size-width)//2,(size-height)//2
        raw=bytearray()
        for y in range(size):
            raw.append(0)
            for x in range(size):
                if left<=x<left+width and top<=y<top+height:
                    index=frame[(y-top)*48//height][(x-left)*32//width]
                    raw.extend(palette[index*3:index*3+3])
                    raw.append(alpha[index] if index<len(alpha) else 255)
                else:
                    raw.extend(b"\0\0\0\0")
        header=struct.pack(">IIBBBBB",size,size,8,6,0,0,0)
        result.append((size,SIGNATURE+_chunk(b"IHDR",header)+_chunk(b"IDAT",zlib.compress(raw))+_chunk(b"IEND",b"")))
    return result

def icon_bytes():
    images=icon_images()
    offset=6+16*len(images)
    entries=[]
    for size,png in images:
        entries.append(struct.pack("<BBBBHHII",size,size,0,0,1,32,len(png),offset))
        offset+=len(png)
    return struct.pack("<HHH",0,1,len(images))+b"".join(entries)+b"".join(png for _,png in images)

def ensure_icon(directory=None):
    directory=Path(directory) if directory is not None else Path.home()/".mia"/"icons"
    directory.mkdir(parents=True,exist_ok=True)
    target=directory/"project-mia.ico"
    data=icon_bytes()
    if target.is_file() and target.read_bytes()==data:
        return target
    fd,name=tempfile.mkstemp(prefix="project-mia-",suffix=".tmp",dir=directory)
    try:
        with os.fdopen(fd,"wb") as stream:
            stream.write(data)
        os.replace(name,target)
    finally:
        Path(name).unlink(missing_ok=True)
    return target

def apply_icon(root):
    import tkinter as tk
    # PNG is suitable for Tk on every supported desktop platform. Windows
    # Explorer also receives the multi-resolution ICO via the shortcut.
    image=tk.PhotoImage(master=root,data=base64.b64encode(icon_images()[2][1]))
    root.iconphoto(True,image)
    return image
