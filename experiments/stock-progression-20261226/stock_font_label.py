"""Exact recognition of existing stock FontSmall glyph masks (read-only).
Use pinned stock runtime Font.dat and FontSmall.png; no font assets copied into code.
Comparisons operate on exact screen-pixel masks; unknown palettes/geometry fail closed.
"""
from pathlib import Path
from PIL import Image
import yaml
SCREEN=(640,400)
INK={(248,240,212),(224,220,204)}
def trim(m, vertical=True):
    ys=[y for y,r in enumerate(m) if any(r)]
    xs=[x for x in range(len(m[0])) if any(r[x] for r in m)]
    if not ys or not xs:return ()
    return tuple(tuple(r[min(xs):max(xs)+1]) for r in m[min(ys):max(ys)+1]) if vertical else tuple(tuple(r[min(xs):max(xs)+1]) for r in m)
def read_font(folder,big=False):
    folder=Path(folder)
    fs=next(x for x in yaml.safe_load((folder/'Font.dat').read_text())['fonts'] if x['id']==('FONT_BIG' if big else 'FONT_SMALL'))
    s=Image.open(folder/('FontBig.png' if big else 'FontSmall.png'));w,h=fs['width'],fs['height'];chars=fs['images'][0]['chars']
    if (w,h)!=((16,16) if big else (8,9)) or s.mode!='P':raise ValueError('unexpected stock font geometry or encoding')
    out={}
    for c in chars:
        j=chars.index(c);xx=(j%(s.width//w))*w;yy=(j//(s.width//w))*h
        q=trim([[s.getpixel((xx+x,yy+y)) in (1,2) for x in range(w)] for y in range(h)],False)
        if q:out[c]=q
    return out
def expected(font,label):
    if not label or label != " ".join(label.split()) or any(c.isspace() and c != " " for c in label):
        raise ValueError("canonical label required")
    h=len(next(iter(font.values())))
    gap,space_gap=(2,10) if h==16 else (1,5)
    rows=[[] for _ in range(h)]
    first=True;space=False
    for c in label:
        if c==' ':space=True;continue
        if c not in font:raise ValueError('unknown stock glyph '+repr(c))
        a=font[c]
        for y in range(h):
            if not first:rows[y].extend([False]*(space_gap if space else gap))
            rows[y].extend(a[y])
        first=space=False
    return trim(rows)
def observed(im,rect,ink=INK):
    if im.size!=SCREEN:raise ValueError('unexpected screen geometry')
    if any(v%2 for v in rect):raise ValueError('rectangle must align to native 2x pixels')
    x0,y0,x1,y1=rect
    if not (0<=x0<x1<=SCREEN[0] and 0<=y0<y1<=SCREEN[1]):raise ValueError("rectangle out of screen bounds")
    im=im.convert('RGB');r=[]
    for y in range(y0,y1,2):
        a=[]
        for x in range(x0,x1,2):
            c=[im.getpixel((x+xx,y+yy)) in ink for xx in (0,1) for yy in (0,1)]
            if len(set(c))>1:raise ValueError('ink not aligned to native 2x pixels')
            a.append(c[0])
        r.append(a)
    return trim(r)
def match(im,rect,font,label,ink=INK):
    return observed(im,rect,ink)==expected(font,label)
