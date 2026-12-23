"""Offline coordinate-template gesture decoder for K01.
Original implementation, inspired by proportional spatial template matching.
Dictionary data separate, attributed CC BY-SA 4.0; no model/network access.
"""
from collections import defaultdict
from bisect import bisect_left
from math import hypot, log
from pathlib import Path
import statistics
import unicodedata

def spelling(word):
    # ñ is a separate key; acute vowels may be typed via their base key.
    if word.isascii() and word.isalpha():
        return word.casefold()
    out=[]
    for c in unicodedata.normalize("NFC",word.casefold()):
        if c=="ñ":out.append(c);continue
        out.extend(x for x in unicodedata.normalize("NFD",c)
                   if not unicodedata.combining(x) and x.isalpha())
    return "".join(out)

def collapse(word):
    return "".join(c for i,c in enumerate(word) if not i or c!=word[i-1])

def length(points):
    return sum(hypot(b[0]-a[0],b[1]-a[1]) for a,b in zip(points,points[1:]))

def resample(points,n=24):
    if not points:return ()
    clean=[points[0]]
    for p in points[1:]:
        if hypot(p[0]-clean[-1][0],p[1]-clean[-1][1])>1e-8:clean.append(p)
    if len(clean)==1:return (clean[0],)*n
    d=[0.]
    for a,b in zip(clean,clean[1:]):d.append(d[-1]+hypot(b[0]-a[0],b[1]-a[1]))
    result=[];j=1
    for i in range(n):
        target=d[-1]*i/(n-1)
        while j<len(d)-1 and d[j]<target:j+=1
        f=(target-d[j-1])/(d[j]-d[j-1])
        a,b=clean[j-1],clean[j]
        result.append((a[0]+f*(b[0]-a[0]),a[1]+f*(b[1]-a[1])))
    return tuple(result)

def load_words(extra=()):
    data=Path(__file__).with_name("assets")/"keyboard"
    words={}
    maxima={}
    for lang in ("en","es"):
        try:
            rows=(data/(lang+"_10000.txt")).read_text(encoding="utf-8").splitlines()
        except OSError:
            rows=[]
        for line in rows:
            fields=line.split()
            if len(fields)!=2:continue
            w=unicodedata.normalize("NFC",fields[0].casefold())
            if not w.isalpha() or not 2<=len(w)<=25:continue
            try:count=int(fields[1])
            except ValueError:continue
            if count<=0:continue
            maxima[lang]=max(count,maxima.get(lang,1))
            words.setdefault(w,{})[lang]=count
    # General interface vocabulary; separate from frequency-derived data.
    # These are ordinary localized interface words, not recognition references.
    domain={
        "en":"keyboard touchscreen display monitor dock undock cursor pointer swipe gesture suggestion prediction dictionary language accent punctuation backspace clipboard copy paste selection replace cancel confirm profile account settings audio voice microphone speaker volume battery charging charger power memory storage folder file text typing type input output update rollback window screen connection bluetooth usb controller gamepad button joystick navigation offline online network search",
        "es":"teclado pantalla táctil monitor base acoplar desacoplar cursor puntero deslizar gesto sugerencia predicción diccionario idioma acento puntuación borrar retroceso portapapeles copiar pegar selección reemplazar cancelar confirmar perfil cuenta configuración ajustes audio voz micrófono altavoz volumen batería carga cargador energía memoria almacenamiento carpeta archivo texto escritura escribir entrada salida actualizar actualización restaurar ventana conexión bluetooth usb mando control controlador botón palanca navegación desconectado conectado red buscar"
    }
    for lang,entries in domain.items():
        for w in entries.split():
            words.setdefault(w,{}).setdefault(lang,1000)
    # Existing regional/app vocabulary remains available, lower prior unless in list.
    for w in extra:
        w=unicodedata.normalize("NFC",w.casefold())
        if w.isalpha() and 2<=len(w)<=25 and w not in words:
            words[w]={"both":1}
    return words,maxima

class GestureDecoder:
    def __init__(self,centers,extra=()):
        self.centers=dict(centers)
        self.words,self.maxima=load_words(extra)
        self.index=defaultdict(list)
        self.templates={}
        self.prefix_index=[]
        for word,freq in self.words.items():
            normalized=spelling(word)
            self.prefix_index.append((normalized,word))
            keys=collapse(normalized)
            if len(keys)<2 or any(c not in centers for c in keys):continue
            self.index[keys[0],keys[-1]].append((word,keys,freq))
        self.prefix_index.sort()
    def retarget(self,centers):
        """Reuse geometry-independent indexes only for exactly the same key set."""
        if self.centers.keys()!=centers.keys():
            return False
        if self.centers!=centers:
            self.centers=dict(centers)
            self.templates.clear()
        return True

    def prefix(self,prefix,lang="auto",limit=3):
        p=spelling(prefix)
        if not p:return []
        choices=[]
        lo=bisect_left(self.prefix_index,(p,""))
        hi=bisect_left(self.prefix_index,(p+chr(0x10ffff),""))
        for normalized,w in self.prefix_index[lo:hi]:
            f=self.words[w]
            if normalized!=p and self.allowed(f,lang):
                choices.append((self.prior(f,lang),self.variant_order(w,lang),w))
        return [w for _,_,w in sorted(choices)[:limit]]
    @staticmethod
    def allowed(freq,lang):
        return lang=="auto" or lang in freq or "both" in freq
    def prior(self,freq,lang):
        return min(-log(max(1e-8,count/max(1,self.maxima.get(l,1000000))))
                   for l,count in freq.items() if lang=="auto" or l==lang or l=="both")
    @staticmethod
    def variant_order(word,lang):
        # A tie between equally supported accent variants in explicit Spanish
        # favors written accents; actual corpus frequency still decides non-ties.
        return 0 if lang=="es" and spelling(word)!=word else 1
    def rank(self,points,lang="auto",limit=3):
        if len(points)<2 or length(points)<.55:return []
        p=resample(points)
        plen=length(points)
        nearest=lambda point:sorted(self.centers,key=lambda c:hypot(point[0]-self.centers[c][0],point[1]-self.centers[c][1]))[:2]
        choices=[]
        for first in nearest(p[0]):
            for last in nearest(p[-1]):
                for word,keys,freq in self.index.get((first,last),()):
                    if not self.allowed(freq,lang):continue
                    if keys not in self.templates:
                        t=[self.centers[c] for c in keys]
                        self.templates[keys]=(resample(t),length(t))
                    t,tlen=self.templates[keys]
                    spatial=sum((a[0]-b[0])**2+(a[1]-b[1])**2 for a,b in zip(p,t))/len(p)
                    endpoints=sum((a[0]-b[0])**2+(a[1]-b[1])**2 for a,b in ((p[0],t[0]),(p[-1],t[-1])))
                    geometry=spatial+.28*endpoints+.10*abs(plen-tlen)/max(1,tlen)
                    # Small relative-frequency prior; geometry dominates.
                    score=geometry+.028*self.prior(freq,lang)
                    choices.append((score,geometry,self.variant_order(word,lang),word))
        choices.sort()
        # Limit returned alternatives; never auto-commit poor geometry.
        return [(w,g) for _,g,_,w in choices[:limit] if g<=2.25]

def layout_geometry(keys):
    """Snapshot real screen coordinates and normalize by actual key pitch."""
    rects={c:(k.winfo_rootx(),k.winfo_rooty(),k.winfo_width(),k.winfo_height())
           for k,c in keys.items() if c.isalpha() and c==spelling(c)}
    if not rects:return {},(0,0,1,1)
    w=max(1,statistics.median(r[2]+2 for r in rects.values()))
    h=max(1,statistics.median(r[3]+2 for r in rects.values()))
    x=min(r[0] for r in rects.values());y=min(r[1] for r in rects.values())
    centers={c:((r[0]+r[2]/2-x)/w,(r[1]+r[3]/2-y)/h) for c,r in rects.items()}
    return centers,(x,y,w,h)
