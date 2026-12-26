#!/usr/bin/env python3
"""Independent source composition + controlled synthetic numerical visibility challenge.
Does NOT execute a native stock binary, simulate SDL positional filtering, or assert listening approval.
Inputs are public workflow artifacts from own project, not external music.
"""
import io, json, zipfile, struct, hashlib, wave, itertools, math
from pathlib import Path
import numpy as np
from scipy.signal import correlate
R=Path(__file__).resolve().parent
BASE=R.parent
S=lambda b:hashlib.sha256(b).hexdigest()
OUTER_SHA='76b6126fe4b4fef5dfe829f865bc26ea8f47f5f2b9f118ae8b7c5ef19c58be1d'
PKG_SHA='541bd9e83c6cf22c3b5f2f8d3893b7e623643fe47ce35cecca3e0c864135620b'
LEGACY_CAT_SHA='c53f02f0a4648f0fceeb7d23d64cdac13988e924d46fb5c2f5c9d88806f63ef4'
PULSE_SHA='94eb4b60b618a2d531516d9b89024a8e452fa968de20c139038f785a21a5d9b5'
AMB_SHA='e9bea588930caaa7c2786f193bf22a3426626d1140e419f9341819cd02749155'
BASELINE_WITNESS_SHA='fc4b9ff965022ef6b43330ead49a379241846e1db98ae130b7d0c89b1c0cf389'
def parse(cat):
 n=struct.unpack_from('<I',cat)[0]//8; pos=8*n;out=[]
 for i in range(n):
  off,size=struct.unpack_from('<II',cat,i*8)
  assert off==pos and size>=44 and pos+1+size<=len(cat) and cat[pos]==0
  b=cat[pos+1:pos+1+size]
  assert b[:4]==b'RIFF' and struct.unpack_from('<I',b,4)[0]==len(b)-8
  out.append(b);pos+=1+size
 assert pos==len(cat)
 return out
def encode(wavs):
 header=bytearray(); data=bytearray(); offset=8*len(wavs)
 for b in wavs:
  header+=struct.pack('<II',offset+len(data),len(b));data+=b'\0'+b
 return bytes(header+data)
def samples(b):
 with wave.open(io.BytesIO(b)) as w:
  assert (w.getframerate(),w.getnchannels(),w.getsampwidth(),w.getcomptype())==(22050,1,2,'NONE')
  return np.frombuffer(w.readframes(w.getnframes()),dtype='<i2').astype(np.float64)
def rms(x):return float(np.sqrt(np.mean(x*x)))
def peak(x):return float(np.max(np.abs(x)))
def corr(x,y):
 x=x-x.mean(); y=y-y.mean()
 d=np.linalg.norm(x)*np.linalg.norm(y)
 return float(np.dot(x,y)/d) if d else 0.
def matched_windows(signal,ref):
 y=ref-ref.mean(); n=len(y)
 pref=np.r_[0,np.cumsum(signal)]; sq=np.r_[0,np.cumsum(signal**2)]
 var=np.maximum(0,(sq[n:]-sq[:-n])-(pref[n:]-pref[:-n])**2/n)
 denom=np.sqrt(var*np.dot(y,y)); dot=correlate(signal,y,mode='valid',method='fft')
 return np.divide(dot,denom,out=np.zeros_like(dot),where=denom>1e-10)

def load(path, outer, inner):
    assert S(path.read_bytes())==outer
    with zipfile.ZipFile(path) as z:
        pkg=z.read('build/signal-frontier-source.zip')
    assert S(pkg)==inner
    with zipfile.ZipFile(io.BytesIO(pkg)) as a:
        assert len(a.namelist())==len(set(a.namelist()))==135
        return parse(a.read('data/SF_ORIGINAL/SOUND/SAMPLE2.CAT')), samples(a.read('data/SF_ORIGINAL/SOUND/gmtactic1.wav'))
old,old_music=load(BASE/'root-audio-resume/compose-source.zip',OUTER_SHA,PKG_SHA)
wavs,new_music=load(BASE/'root-audio-resume/final-mix.zip','6240cfe8d71d1c6ab9d1d72ceb19c0c3b6707dc5dc86f642f4b9e9638c87badf','851a9d6ac9c7792c9b96f982b9786bcef5715c7d19fcff66561e643343e42282')
assert wavs==old and len(wavs)==42
results={}
for version,music in [('incumbent',old_music),('refined',new_music)]:
 pulse=samples(wavs[40]); amb=samples(wavs[41]); N=22050*3; L=len(pulse)
 # Game.cpp 409-445 exact positive slider mapping. In lieu of native mixing, linear mono approximation:
 # musicVolume/MIX_MAX, soundVolume/MIX_MAX, ambientVolume=.65 applied to rounded/truncated channel integer.
 def gain(slider):
  return int(((11**(slider/128)-1)/10)*128)/128
 def amb_gain(slider):return int(gain(slider)*128*.65)/128
 def cyclic(x,off,n):return x[(np.arange(n)+off)%len(x)]
 offsets=[(0,0),(17231,62477),(100037,94291),(231722,110911),(408127,2051),(671203,82732)]
 eventpos=round(.941*22050)
 rows=[]
 for sv,mv in ((80,80),(100,80),(80,100),(128,128),(40,128),(128,40),(0,128),(128,0),(0,0)):
  g=np.array([gain(mv),amb_gain(sv),gain(sv)])
  for m_off,a_off in offsets:
   m=cyclic(music,m_off,N); a=cyclic(amb,a_off,N); e=np.zeros(N);e[eventpos:eventpos+L]=pulse
   X=np.column_stack([m,a,e]); raw=X@g
   # same synthetic mixture after nearest integer quantization and saturation.
   y=np.clip(np.rint(raw),-32768,32767)
   base=np.clip(np.rint(X[:,:2]@g[:2]),-32768,32767)
   estimated=np.linalg.lstsq(X,y,rcond=None)[0]
   e_len=base[eventpos:eventpos+L]
   pn=matched_windows(y,pulse); neg=matched_windows(base,pulse)
   strongest=int(np.argmax(pn));event_corr=float(pn[eventpos]);negative_max=float(max(neg))
   signal_rms=rms(g[2]*pulse); noise_rms=rms(e_len)
   snr=20*math.log10(signal_rms/noise_rms) if signal_rms and noise_rms else None
   rows.append({'sliders':[sv,mv],'phases_samples':[m_off,a_off], 'gain_music_amb_event':g.tolist(),
     'peak':peak(y),'clip_count':int(np.count_nonzero((raw>32767)|(raw<-32768))),
     'event_to_background_rms_db':snr,'joint_gain_error_max':float(np.max(np.abs(estimated-g))),
     'pulse_corr_exact':event_corr,'pulse_blind_best_corr':float(pn[strongest]),'pulse_blind_best_lag_error_samples':strongest-eventpos,
     'pulse_no_event_max_corr':negative_max,'pulse_exact_minus_negative_max':event_corr-negative_max,
     'time':eventpos/22050})
 # Source-derived theoretical sum of max raw component amplitudes (all gains = max; ambient .65).
 bound=peak(music)+amb_gain(128)*peak(amb)+peak(pulse)
 summ=[]
 for sv,mv in sorted({tuple(r['sliders']) for r in rows}):
  c=[r for r in rows if r['sliders']==[sv,mv]]
  vals=[r['event_to_background_rms_db'] for r in c if r['event_to_background_rms_db'] is not None]
  summ.append({'sliders':[sv,mv],'cases':len(c),'max_peak':max(r['peak'] for r in c),'clipped':sum(r['clip_count'] for r in c),
               'gain_error_max':max(r['joint_gain_error_max'] for r in c),'event_snr_db_range':[min(vals),max(vals)] if vals else None,
               'pulse_corr_min':min(r['pulse_corr_exact'] for r in c),'no_event_corr_max':max(r['pulse_no_event_max_corr'] for r in c),
               'min_margin':min(r['pulse_exact_minus_negative_max'] for r in c),
               'blind_event_lag_within_1_sample_count':sum(abs(r['pulse_blind_best_lag_error_samples'])<=1 for r in c)})

 results[version]={'cases':rows,'summary':summ,'peak_bound':bound,'music_rms':rms(music)}
(R/'mix-comparison.json').write_text(json.dumps({'status':'SYNTHETIC_CPU_ONLY_NOT_NATIVE_OR_LISTENING','results':results},indent=2)+'\n')
for version,r in results.items():
 print(version, 'music RMS',round(r['music_rms'],1),'peak bound',round(r['peak_bound']))
 for v in r['summary']:print(v['sliders'],v['blind_event_lag_within_1_sample_count'],v['clipped'], [round(n,1) for n in v['event_snr_db_range']] if v['event_snr_db_range'] else None)
