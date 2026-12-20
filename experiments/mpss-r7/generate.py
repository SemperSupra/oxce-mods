#!/usr/bin/env python3
"""Generate an original, non-release stock-OXCE research fixture companion mod.
Usage: python3 generate.py NEW_OUTPUT_DIRECTORY
No input game data; no dependencies beyond Python stdlib; never writes to a live profile.
The output ZIP is a lab candidate, not an accepted stock runtime or product release.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import struct
import wave
import zipfile
import zlib

MOD = 'mpss-fixture'
METADATA = '''id: mpss-fixture
name: "MPSS research reception fixture"
version: "0.0.1"
author: "Original synthetic RDT&E fixture"
description: "Isolated test only; not Signal Frontier canon or production content."
isMaster: false
master: signal-frontier
reservedSpace: 1
requiredExtendedVersion: "8.6"
'''
RULES = '''research:
  - name: STR_MPSS_FIXTURE_RECEIVER
    cost: 1
    points: 0
  - name: STR_MPSS_FIXTURE_RECEIVE
    cost: 1
    points: 0
    dependencies: [STR_MPSS_FIXTURE_RECEIVER]
    cutscene: MPSS_FIXTURE_RECEIVED
musics:
  - type: MPSS_FIXTURE_SIGNAL
cutscenes:
  - type: MPSS_FIXTURE_RECEIVED
    winGame: false
    loseGame: false
    slideshow:
      musicId: MPSS_FIXTURE_SIGNAL
      transitionSeconds: 8
      slides:
        - imagePath: multiplayer/mpss-fixture-signal.png
          caption: STR_MPSS_FIXTURE_UNIDENTIFIED
          captionPos: [24, 144]
          captionSize: [272, 48]
          captionColor: 16
          captionAlign: 1
          captionVerticalAlign: 1
'''
LANG = '''en-US:
  STR_MPSS_FIXTURE_RECEIVER: "Fixture: receiver calibration"
  STR_MPSS_FIXTURE_RECEIVE: "Fixture: receive unidentified signal"
  STR_MPSS_FIXTURE_UNIDENTIFIED: "Unidentified signal"
  MPSS_FIXTURE_SIGNAL: "Fixture signal"
'''

def sha(data):
    return hashlib.sha256(data).hexdigest()

def original_wav():
    pcm = []
    for i in range(16000):
        active = 2000 <= i < 7000 or 9000 <= i < 14000
        t = i % 64
        pcm.append((256*t-4096 if t < 32 else 12288-256*t)*2 if active else 0)
    buf = io.BytesIO()
    with wave.open(buf, 'wb') as w:
        w.setparams((1, 2, 16000, 0, 'NONE', 'not compressed'))
        w.writeframes(struct.pack('<16000h', *pcm))
    data = buf.getvalue()
    assert sha(data) == 'd4e4227905d6e508833fa0358add340fb0777f6ab13388160ca1f6c5ddece716'
    return data

def chunk(kind, data):
    return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data) & 0xffffffff)

def original_png():
    w, h = 320, 200
    pixels = bytearray(w*h)
    for y in range(64):
        for x in range(64):
            r2 = (2*x-63)**2 + (2*y-63)**2
            on = 28**2 <= r2 <= 44**2 or (abs(2*x-63) <= 1 and abs(2*y-63) <= 9)
            if on:
                for dy in (0, 1):
                    for dx in (0, 1):
                        pixels[(8+2*y+dy)*w + 96+2*x+dx] = 16
    assert set(pixels)=={0,16} and not any(pixels[144*w:])
    pal = bytearray(768)
    pal[:3] = bytes((18,26,38))
    for i in range(16,32):
        pal[3*i:3*i+3] = bytes((220,230,240))
    rgb = b''.join(pal[3*p:3*p+3] for p in pixels)
    rgb_sha = sha(rgb)
    assert rgb_sha == '8ae686a8f0ab3647e2c604ecaf9ce0a553a8621964706d5971cc59842f94f698'
    scan = b''.join(b'\x00' + pixels[y*w:(y+1)*w] for y in range(h))
    png = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,3,0,0,0)) + chunk(b'PLTE',bytes(pal)) + chunk(b'IDAT',zlib.compress(scan,9)) + chunk(b'IEND',b'')
    return png,rgb_sha

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output', type=Path)
    out=p.parse_args().output
    out.mkdir(parents=False,exist_ok=False)
    pic,rgb_sha=original_png()
    files={'metadata.yml':METADATA.encode(),'Ruleset/mpss-fixture.rul':RULES.encode(),'Language/en-US.yml':LANG.encode(),'SOUND/mpss_fixture_signal.wav':original_wav(),'multiplayer/mpss-fixture-signal.png':pic}
    prefix='user/mods/'+MOD+'/'
    assert all(not Path(k).is_absolute() and '..' not in Path(k).parts for k in files)
    archive=out/'mpss-fixture.zip'
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_STORED) as z:
        for name,data in sorted(files.items()):
            info=zipfile.ZipInfo(prefix+name,date_time=(1980,1,1,0,0,0))
            info.create_system=3;info.external_attr=0o100644<<16
            z.writestr(info,data)
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        assert z.namelist()==[prefix+n for n in sorted(files)]
        assert all(z.read(prefix+n)==v for n,v in files.items())
    manifest={'status':'synthetic_candidate_native_not_run','disclosure':'detected_only','mod_id':MOD,'master':'signal-frontier','source':'original_integer_geometry_and_waveform','image_rgb_sha256':rgb_sha,'zip_sha256':sha(archive.read_bytes()),'files':{prefix+k:sha(v) for k,v in sorted(files.items())}}
    text=json.dumps(manifest,sort_keys=True,indent=2)+'\n'
    (out/'manifest.json').write_text(text,encoding='utf-8')
    print(text,end='')

if __name__=='__main__':main()
