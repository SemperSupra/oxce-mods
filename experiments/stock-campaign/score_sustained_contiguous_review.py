"""Supplemental 1s/5s continuous-window analysis of exact sustained tactical
native capture: earlier 186ms gate remains failed; no threshold relaxation.
"""
import hashlib,io,json,wave,zipfile
from pathlib import Path
import numpy as np
from scipy import signal
ARCHIVE = '0e7695ad2ca64eed21731321d87f15ba9fe032394696d96ea8607069ba8901f0'
SHORT = '242a07d851ca92c33512492770a824869f5a739f0521d96ea6c83c404f58e12f'
STOCK = 'd39ad766c9c2054caa9a1a65e294d1ac93fb2a6de577a5dbe3e938cb66c60038'
ARTIFACT='cb3f765b695af3286f21bb69f41daa7aee6a84506159c02b5997c7be6ba67348'
PRIOR_ARTIFACT='7508b290fcba52383c95e881adcbbfcf5eebbe8b09b8e93418a7914de6d7e5a3'
ROLE='gmtactic1'
RATE=22050
def sha(x): return hashlib.sha256(x).hexdigest()
def read(z,n): return z.read('av-evidence/'+n)
def wav(b):
    with wave.open(io.BytesIO(b)) as f:
        assert (f.getnchannels(),f.getsampwidth(),f.getframerate())==(1,2,RATE)
        data=f.readframes(f.getnframes())
    return np.frombuffer(data,dtype='<i2').astype(float),data
def correlate(reference,observed):
    obs=observed-observed.mean(); n=len(obs)
    conv=signal.correlate(reference,obs,mode='valid',method='fft')
    c=np.r_[0,np.cumsum(reference)];d=np.r_[0,np.cumsum(reference**2)]
    sums=c[n:]-c[:-n];energy=d[n:]-d[:-n]-sums*sums/n
    coef=conv/np.sqrt(np.clip(energy,1e-8,None)*np.sum(obs**2))
    idx=int(np.argmax(coef))
    return {'match':float(coef[idx]),'lag':idx}
def evaluate(raw,new,short,offsets,length):
    windows=[]
    for sec in offsets:
        offset=round(sec*RATE)
        obs=raw[offset:offset+round(length*RATE)]
        assert len(obs)==round(length*RATE) and np.std(obs)>20
        target=correlate(new,obs); previous=correlate(short,obs)
        windows.append({'offset':offset,'new':target,'short_loop':previous,'margin':target['match']-previous['match'],'development':32*RATE<=target['lag']<64*RATE})
    return windows
a=Path('candidate-audio/tactical-sustain.zip');p=Path('baseline-audio/geoscape.zip')
assert sha(a.read_bytes())==ARTIFACT and sha(p.read_bytes())==PRIOR_ARTIFACT
with zipfile.ZipFile(a) as z, zipfile.ZipFile(p) as prior:
    result=json.loads(read(z,'score-state-result.json'))
    assert result['new']==ARCHIVE and result['stock']==STOCK and result['immediate_short_reference']['archive']==SHORT
    assert result['cases']['tactical-sustain-active']['pass']==False and result['cases']['tactical-sustain-active']['margin_windows']==3 and result['cases']['tactical-sustain-active']['development_windows']==9
    oldreceipt=json.loads(read(prior,'archive-delta.json'))
    assert oldreceipt['candidateSha256']==SHORT
    newraw=read(z,'new-'+ROLE+'-reference.wav');short_raw=read(prior,'new-'+ROLE+'-reference.wav')
    assert sha(newraw)==result['longform_reference']['wav_sha256']
    assert sha(short_raw)==result['immediate_short_reference']['wav_sha256']==next(x['newSha256'] for x in oldreceipt['differences'] if x['path'].endswith('/'+ROLE+'.wav'))
    new,_=wav(newraw);short,_=wav(short_raw)
    assert len(new)==96*RATE and len(short)==32*RATE
    short=np.tile(short,2)
    raw,pcm=wav(read(z,'tactical-sustain-active.wav')); muted,mpcm=wav(read(z,'tactical-sustain-muted.wav'))
    assert pcm==read(z,'tactical-sustain-active.pcm') and sha(pcm)==result['cases']['tactical-sustain-active']['pcm']
    assert mpcm==read(z,'tactical-sustain-muted.pcm') and sha(mpcm)==result['cases']['tactical-sustain-muted']['pcm']
    assert len(raw)>=46*RATE and len(muted)>=46*RATE
    ones=evaluate(raw,new,short,[34,35.5,37,38.5,40,41.5],1)
    fives=evaluate(raw,new,short,[34,39],5)
    lag=[x['new']['lag']-x['offset'] for x in ones+fives]
    metrics={'one_second_min':min(x['new']['match'] for x in ones),'one_second_margin_windows':sum(x['margin']>.01 for x in ones),'one_second_dev_windows':sum(x['development'] for x in ones),'five_second_min':min(x['new']['match'] for x in fives),'five_second_margin_windows':sum(x['margin']>.01 for x in fives),'five_second_dev_windows':sum(x['development'] for x in fives),'lag_drift_samples':max(lag)-min(lag),'mute_peak':float(np.max(np.abs(muted)))}
    metrics['pass_development_contiguous']=metrics['one_second_min']>.98 and metrics['one_second_margin_windows']>=5 and metrics['one_second_dev_windows']==6 and metrics['five_second_min']>.98 and metrics['five_second_margin_windows']==2 and metrics['five_second_dev_windows']==2 and metrics['lag_drift_samples']<2205 and metrics['mute_peak']==0
    output={'scope':'supplemental exact retained tactical sustain capture 1s and 5s continuous windows vs immediate prior short loop, earlier 186ms gate remains failed; no listening/loop-wrap approval','artifact_sha256':ARTIFACT,'prior_artifact_sha256':PRIOR_ARTIFACT,'archive_sha256':ARCHIVE,'short_archive_sha256':SHORT,'stock_sha256':STOCK,'prior_186ms_gate':'FAIL 3/10 margin, 9/10 development lags, drift 793800','1s':ones,'5s':fives,'metrics':metrics}
    Path('score-review/sustained-contiguous-result.json').write_text(json.dumps(output,indent=2)+'\n')
    print(json.dumps(output,indent=2),flush=True)
