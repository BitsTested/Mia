"""Remove isolated edge fragments from the shipped indexed-color GBA atlas.
No third-party image library is needed on the Ally. Keep the source PNG immutable.
"""
import struct
import zlib
import hashlib

SIGNATURE = b"\x89PNG\r\n\x1a\n"

def _chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind+data)&0xffffffff)

def _paeth(a,b,c):
    p=a+b-c
    da,db,dc=abs(p-a),abs(p-b),abs(p-c)
    return a if da<=db and da<=dc else b if db<=dc else c

def decode_indexed(data):
    if not data.startswith(SIGNATURE):
        raise ValueError("Not a PNG")
    chunks={}
    offset=8
    while offset<len(data):
        size=struct.unpack_from(">I",data,offset)[0]
        kind=data[offset+4:offset+8]
        payload=data[offset+8:offset+8+size]
        if zlib.crc32(kind+payload)&0xffffffff != struct.unpack_from(">I",data,offset+8+size)[0]:
            raise ValueError("PNG CRC mismatch")
        chunks.setdefault(kind,[]).append(payload)
        offset+=size+12
    header=chunks[b"IHDR"][0]
    w,h,depth,kind,compression,filter_method,interlace=struct.unpack(">IIBBBBB",header)
    if (depth,kind,compression,filter_method,interlace)!=(8,3,0,0,0) or w*h>4000000:
        raise ValueError("Unsupported sprite format")
    palette=chunks[b"PLTE"][0]
    alpha=chunks[b"tRNS"][0]
    raw=zlib.decompress(b"".join(chunks[b"IDAT"]))
    if len(raw)!=(w+1)*h:
        raise ValueError("Invalid sprite scanlines")
    pixels=bytearray(w*h)
    for y in range(h):
        i=y*(w+1); row=bytearray(raw[i+1:i+1+w]); method=raw[i]
        if method>4:
            raise ValueError("Invalid PNG filter")
        if method:
            for x in range(w):
                a=row[x-1] if x else 0
                b=pixels[(y-1)*w+x] if y else 0
                c=pixels[(y-1)*w+x-1] if x and y else 0
                row[x]=(row[x]+(a if method==1 else b if method==2 else (a+b)//2 if method==3 else _paeth(a,b,c)))&255
        pixels[y*w:(y+1)*w]=row
    return w,h,header,palette,alpha,pixels

# Reviewed against the original illustrated gym sheet, not generated poses.
# These six fragments lie outside the previous five-pixel edge band.
# Bounds are half-open (left, top, right, bottom), with exact pixel count.
REVIEWED_ATLAS_SHA = "586811aa458606113941c3fdd10dc1d22069e2835a0c21c8b776e0e62637857c"
REVIEWED_FRAGMENTS = {
    33: (90,158,92,168,19), 37: (90,158,92,168,19),
    39: (20,152,24,166,44), 43: (20,152,24,166,44),
    54: (99,57,105,79,64), 55: (99,57,105,79,64),
}


def clean_cell(pixels,w,h,transparent,edge=5,max_area=140,reviewed=None):
    """Discard only small disconnected components that touch a lateral edge.
    Never trim the largest connected component or erase any connected limb/prop.
    """
    solid={i for i,v in enumerate(pixels) if v not in transparent}
    groups=[]
    while solid:
        first=solid.pop()
        group=[first]
        for i in group:
            x,y=i%w,i//w
            for dy in (-1,0,1):
                for dx in (-1,0,1):
                    nx,ny=x+dx,y+dy
                    if 0<=nx<w and 0<=ny<h:
                        j=ny*w+nx
                        if j in solid:
                            solid.remove(j)
                            group.append(j)
        groups.append(group)
    if not groups:
        return pixels,0
    largest=max(groups,key=len)
    removed=0
    for group in groups:
        if group is largest or len(group)>max_area:
            continue
        bounds=(min(i%w for i in group),min(i//w for i in group),
                max(i%w for i in group)+1,max(i//w for i in group)+1,len(group))
        if bounds==reviewed or bounds[0]<edge or bounds[2]>w-edge:
            for i in group:
                pixels[i]=min(transparent)
            removed+=len(group)
    return pixels,removed

def clean_atlas(data,cell_w,cell_h,indices):
    w,h,header,palette,alpha,pixels=decode_indexed(data)
    if w%cell_w or h%cell_h:
        raise ValueError("Invalid frame grid")
    transparent={i for i,a in enumerate(alpha) if a==0}
    if not transparent:
        raise ValueError("Sprite has no transparent palette entry")
    cols=w//cell_w
    removed={}
    reviewed_sheet=(cell_w,cell_h)==(112,176) and hashlib.sha256(data).hexdigest()==REVIEWED_ATLAS_SHA
    for index in indices:
        if not 0<=index<cols*(h//cell_h):
            raise ValueError("Invalid frame index")
        x=index%cols*cell_w; y=index//cols*cell_h
        starts=[(y+j)*w+x for j in range(cell_h)]
        cell=bytearray().join(pixels[i:i+cell_w] for i in starts)
        cell,count=clean_cell(cell,cell_w,cell_h,transparent,
                              reviewed=REVIEWED_FRAGMENTS.get(index) if reviewed_sheet else None)
        if count:
            removed[index]=count
            for j,i in enumerate(starts):
                pixels[i:i+cell_w]=cell[j*cell_w:(j+1)*cell_w]
    if not removed:
        return data,removed
    raw=b"".join(b"\0"+pixels[y*w:(y+1)*w] for y in range(h))
    return SIGNATURE+_chunk(b"IHDR",header)+_chunk(b"PLTE",palette)+_chunk(b"tRNS",alpha)+_chunk(b"IDAT",zlib.compress(raw,6))+_chunk(b"IEND",b""),removed
