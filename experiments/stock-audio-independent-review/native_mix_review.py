"""Independent native mix artifact replay, no engine run or source manipulation."""
from pathlib import Path
import io,hashlib,zipfile,wave,json
import numpy as np
from scipy.signal import correlate
R=Path(__file__).resolve().parent
S=lambda b:hashlib.sha256(b).hexdigest()
Z=R/'mix-native.zip'
assert S(Z.read_bytes())=='80be68a4f76013a562229da0b7272c71df422e310185edbf2f6339f3a4a13aae'
def raw(z,n):
 with wave.open(io.BytesIO(z.read(n+'.wav'))) as w:
  assert (w.getframerate(),w.getnchannels(),w.getsampwidth())==(22050,1,2)
  b=w.readframes(w.getnframes())
  return np.frombuffer(b,dtype='<i2').astype(float),b
def align(y,ref,cyclic=True):
 n=len(y);x=np.r_[ref,ref[:n-1]] if cyclic else ref
 y=y-y.mean();cs=np.r_[0,np.cumsum(x)];sq=np.r_[0,np.cumsum(x*x)]
 var=np.maximum(0,(sq[n:]-sq[:-n])-(cs[n:]-cs[:-n])**2/n)
 den=np.sqrt(var*np.dot(y,y));dots=correlate(x,y,mode="valid",method="fft")
 c=np.divide(dots,den,out=np.zeros_like(dots),where=den>1e-8)
 j=np.argmax(c)
 return int(j),float(c[j])
def cyc(ref,off,n):
 return ref[(np.arange(n)+off)%len(ref)]
def corr(a,b):
 x=a-a.mean();y=b-b.mean();den=np.linalg.norm(x)*np.linalg.norm(y)
 return float(np.dot(x,y)/den) if den else 0
with zipfile.ZipFile(Z) as z:
 p,bp=raw(z,'cue-40'); a,ba=raw(z,'cue-41'); m,bm=raw(z,'gmtactic1-reference')
 assert S(z.read('cue-40.wav'))=='94eb4b60b618a2d531516d9b89024a8e452fa968de20c139038f785a21a5d9b5'
 assert S(z.read('cue-41.wav'))=='e9bea588930caaa7c2786f193bf22a3426626d1140e419f9341819cd02749155'
 assert S(z.read('gmtactic1-reference.wav'))=='b3ab6d03ab98a4c500ec6400e4551aecd0e02f9ca6370a22e9a4589cd52acaa8'
 j=json.loads(z.read('mix-result.json'));assert j['candidate']=='541bd9e83c6cf22c3b5f2f8d3893b7e623643fe47ce35cecca3e0c864135620b' and j['stock']=='d39ad766c9c2054caa9a1a65e294d1ac93fb2a6de577a5dbe3e938cb66c60038'
 results={}
 for k,mm,aa in [('combined',1,1),('music-only',1,0),('effects-only',0,1),('mute',0,0)]:
  y,b=raw(z,k+'-mix');assert b==z.read(k+'-mix.pcm')
  n=len(y); learn=y[:44100]; mo=ao=0; mg=ag=0.
  for i in range(3):
   if mm:
    target=learn-ag*cyc(a,ao,len(learn));mo,_=align(target,m)
    mr=cyc(m,mo,len(learn));mg=float(np.dot(target,mr)/np.dot(mr,mr))
   if aa:
    target=learn-mg*cyc(m,mo,len(learn));ao,_=align(target,a)
    ar=cyc(a,ao,len(learn));ag=float(np.dot(target,ar)/np.dot(ar,ar))
  # First 2s learns the coefficients; all remainder stays held out.
  est=mg*cyc(m,mo,n)+ag*cyc(a,ao,n)
  res=y-est; hold=slice(3*22050,5*22050)
  pulseoff,pulsec=align(p,res,False)
  P=est[pulseoff:pulseoff+len(p)]
  rg=res[pulseoff:pulseoff+len(p)]
  pg=float(np.dot(p,rg)/np.dot(p,p))
  # Candidate events must occur within documented actuation window in native arm (after6s).
  # Use independent held-out fit, not reported offset or sample.
  assert j['arms'][k]['before']['ammo']==8 and j['arms'][k]['after']['ammo']==7
  results[k]={'samples':n,'peak':float(np.max(np.abs(y))),'clip':int(np.count_nonzero(np.abs(y)>=32767)),
      'music_offset':mo if mm else None,'ambient_offset':ao if aa else None,'fitted_gains':[mg,ag],
      'holdout_corr':corr(y[hold],est[hold]),'holdout_residual_rms':float(np.sqrt(np.mean(res[hold]**2))),
      'pulse_corr_residual':pulsec,'pulse_offset_samples':pulseoff,'pulse_gain':pg,'pulse_time_seconds':pulseoff/22050}
 print(json.dumps(results,indent=2))
 (R/'native-mix-independent.json').write_text(json.dumps(results,indent=2)+'\n')
