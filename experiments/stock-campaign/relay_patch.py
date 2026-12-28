"""Reversible Relay Outpost art and briefing experiment on qualified archives."""
from pathlib import Path
from zipfile import ZipFile
from hashlib import sha256
import struct,sys
def require(ok,msg):
    if not ok: raise ValueError(msg)
terrain='data/SF_ORIGINAL/TERRAIN/SFROOM.PCK'
lang='user/mods/signal-frontier/Language/en-US.yml'
brief='Every graft monitor at the clinic skipped a beat. Then the relay went silent. Probes are active.{NEWLINE}{NEWLINE}Recover a disabled or destroyed probe for a sample. No sample? Run a passive survey at base.{NEWLINE}{NEWLINE}Return to any blue deck tile. Carry unconscious crew. Choose ABORT to check the count.'
def change(path,dest,mode):
    require(mode=='both','unknown treatment')
    require(Path(path).resolve()!=Path(dest).resolve(),'keep original')
    with ZipFile(path) as z:
        data={i:z.read(i) for i in z.namelist()}
        require(len(data)==len(z.namelist()),'duplicate')
        orig=data.copy()
        p=bytearray(data[terrain])
        require(sha256(p).hexdigest()=='af01f287cace417f0158cca890dcdb40d38f8c5c70f4cdc51bdf2d8107a0653b','terrain drift')
        m=data[terrain[:-3]+'MCD']
        require(struct.unpack('<23I',data[terrain[:-3]+'TAB'])==tuple(i*1282 for i in range(23)),'TAB')
        require(all(m[62*i+59]==1 and m[62*i]==i-1 for i in range(8,17)),'deck flags')
        # Tone down isolated floor noise. Leave outlines, collision and animation untouched.
        for i in range(1283,2563):
            if p[i] in (132,137): p[i]=134
        # Paired painted dashes along each existing perimeter band. Preserve its outer edge.
        for frame in range(8,16):
            n=1+frame*1282
            for y in (20,21,24,25,26):
                for x in range(32):
                    j=n+32*y+x
                    if p[j]==33: p[j]=16
        # Repeated double dash on the bow and stern of the marked perimeter.
        for frame in range(8,16):
            n=1+frame*1282
            for y in range(17,30):
                for x in (11,12,19,20):
                    j=n+32*y+x
                    if p[j]==33: p[j]=16
        require(all((a==0)==(b==0) for a,b in zip(p,data[terrain])),'transparency')
        if mode!='brief':data[terrain]=bytes(p)
        if mode!='deck':
            b=data[lang]
            require(sha256(b).hexdigest()=='7d35bf898a1f3f5b211f5d412ff5f5c8b71a7b14f83a049607793b38ab794920','text drift')
            line,=[v for v in b.splitlines() if v.startswith(b'  STR_SF_RELAY_BRIEFING: ')]
            text=brief if mode=='both' else brief.replace('the striped blue deck','any blue deck tile')
            data[lang]=b.replace(line,b'  STR_SF_RELAY_BRIEFING: "'+text.encode()+b'"')
        unit='data/SF_ORIGINAL/UNITS/SFPROBE.PCK'
        u=bytearray(data[unit])
        require(sha256(u).hexdigest()=='d30e7d1d37e73660c4ffeba4e4015ed49d70916bf6d7727cb5a105da584ef04f','probe drift')
        # A forked aerial and a warm, ivory-centered sensor, in both torso banks.
        for frame in (*range(32,40),*range(267,275)):
            n=frame*1282+1
            require(u[n-1]==0 and u[n+1280]==255,'PCK sentinel')
            for j in range(1280):
                if u[n+j]==34:u[n+j]=82
            for sign in (-1,1):
                for y in range(6,14):
                    x=16+sign*(8-(y-6)//2)
                    u[n+32*y+x]=18 if y<8 else 98
                    u[n+32*y+x-sign]=178
            for dx,dy in [(0,0),(-1,0),(1,0),(0,1),(0,-1)]:
                u[n+(16+dy)*32+16+dx]=16
        data[unit]=bytes(u)
        with ZipFile(dest,'x') as out:
            for info in z.infolist():out.writestr(info,data[info.filename])
    with ZipFile(dest) as out:
        require(out.namelist()==list(orig) and all(out.read(i)==data[i] for i in orig),'archive parity')
    print(mode,sha256(Path(dest).read_bytes()).hexdigest(),{i:sum(x!=y for x,y in zip(orig[i],data[i])) for i in data if data[i]!=orig[i]})
if __name__=='__main__':change(*sys.argv[1:])
