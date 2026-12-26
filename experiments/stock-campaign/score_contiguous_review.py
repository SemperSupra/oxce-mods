"""Public stock score evidence: independent 1s/5s continuous-window review.
Never overrides the earlier 186ms gate; immediate predecessor same-role match
is reported separately, so opening-state identity does not imply longform identity.
"""
import hashlib,io,json,wave,zipfile
from pathlib import Path
import numpy as np
from scipy import signal
ARCHIVE = '0e7695ad2ca64eed21731321d87f15ba9fe032394696d96ea8607069ba8901f0'
OLD = 'c4bd4d9f42c1989690598b49201354baec9d44f27817ec26c03176da5128af70'
SHORT = '242a07d851ca92c33512492770a824869f5a739f0521d96ea6c83c404f58e12f'
STOCK = 'd39ad766c9c2054caa9a1a65e294d1ac93fb2a6de577a5dbe3e938cb66c60038'
RATE=22050
ROLES=('gmgeo1','gmtactic1','gminter','gmenbase')
def sha(raw): return hashlib.sha256(raw).hexdigest()
def read(z,name): return z.read('av-evidence/'+name)
def wav(raw):
    with wave.open(io.BytesIO(raw)) as f:
        assert (f.getnchannels(),f.getsampwidth(),f.getframerate())==(1,2,RATE)
        data=f.readframes(f.getnframes())
    return np.frombuffer(data,dtype='<i2').astype(float),data
def refs(z, labels):
    receipt=json.loads(read(z,'archive-delta.json'))
    assert receipt['baselineSha256']==OLD and receipt['members']==135 and len(receipt['differences'])==4
    result={}
    for label, declared in labels:
        assert receipt['candidateSha256']==declared
        for role in ROLES:
            row=next(x for x in receipt['differences'] if x['path'].endswith('/'+role+'.wav'))
            for v in (('old','new') if label=='long' else ('new',)):
                b=read(z,v+'-'+role+'-reference.wav')
                assert sha(b)==row['newSha256' if v=='new' else 'oldSha256']
                key=('short' if label=='short' else v)+'-'+role
                result[key]=wav(b)[0]
    return result
def correlate(reference,observed):
    obs=observed-observed.mean(); n=len(obs)
    conv=signal.correlate(reference,obs,mode='valid',method='fft')
    c=np.r_[0,np.cumsum(reference)];d=np.r_[0,np.cumsum(reference**2)]
    sums=c[n:]-c[:-n];energy=d[n:]-d[:-n]-sums*sums/n
    coef=conv/np.sqrt(np.clip(energy,1e-8,None)*np.sum(obs**2))
    idx=int(np.argmax(coef))
    return {'match':float(coef[idx]),'lag':idx}
def evaluate(raw, references, expected, offsets, duration):
    windows=[]
    for sec in offsets:
        start=round(sec*RATE)
        obs=raw[start:start+round(duration*RATE)]
        assert len(obs)==round(duration*RATE) and np.std(obs)>20
        rs={k:correlate(r,obs) for k,r in references.items()}
        target=rs['new-'+expected]
        # Prior short score of the same role is intentionally NOT hidden:
        # opening playback may match it. Do not equate role identity with
        # exact longform version identity from a short capture.
        immediate=rs['short-'+expected]
        rival=max(((k,v['match']) for k,v in rs.items() if k not in ('new-'+expected,'short-'+expected)),key=lambda r:r[1])
        windows.append({'offset':start,'target':target,'immediate_short':immediate,'best_other':rival[0],'best_other_match':rival[1],'role_margin':target['match']-rival[1],'longform_margin':target['match']-immediate['match'],'all':rs})
    return windows
output={'scope':'supplemental 1s and 5s reference identity of prior actual native captures; earlier 186ms gate remains failed; no longform-development or listening approval','archive_sha256':ARCHIVE,'short_archive_sha256':SHORT,'stock_sha256':STOCK,'cases':{}}
with zipfile.ZipFile('baseline-audio/geoscape.zip') as p:
    prior=refs(p,[('short',SHORT)])
for cell,role,active,mute,artifact in [
    ('strategic','gmgeo1','strategic-fresh-active','strategic-fresh-muted','3eac3585a590364a7d5b1305f2ef0c9d6ad225778778560c168db04679ca8c7a'),
    ('defeat','gmenbase','defeat-active','defeat-muted','7d346a9d7c7a20628b3191281b8f8d8644d65f48caf26ed277b69d2cab70c083')]:
    path=Path('candidate-audio')/(cell+'.zip')
    assert sha(path.read_bytes())==artifact
    with zipfile.ZipFile(path) as z:
        native=json.loads(read(z,'score-state-result.json'))
        assert native['new']==ARCHIVE and native['old']==OLD and native['stock']==STOCK
        assert native['cases'][active]['pass']==False and native['cases'][active]['margin_windows']==7
        r=refs(z,[('long',ARCHIVE)])|prior
        sample,raw=wav(read(z,active+'.wav'));silent,silraw=wav(read(z,mute+'.wav'))
        assert raw==read(z,active+'.pcm') and sha(raw)==native['cases'][active]['pcm']
        assert silraw==read(z,mute+'.pcm') and sha(silraw)==native['cases'][mute]['pcm']
        ones=evaluate(sample,r,role,range(1,7),1)
        five=evaluate(sample,r,role,[1],5)
        lag=[x['target']['lag']-x['offset'] for x in ones]
        metrics={'target_min':min(x['target']['match'] for x in ones),'role_margin_windows':sum(x['role_margin']>.01 for x in ones),'max_lag_drift_samples':max(lag)-min(lag),'five_second_target':five[0]['target']['match'],'five_second_role_margin':five[0]['role_margin'],'five_second_immediate_short_margin':five[0]['longform_margin'],'mute_peak':float(np.max(np.abs(silent)))}
        metrics['pass_role_identity']=metrics['target_min']>.98 and metrics['role_margin_windows']>=5 and metrics['max_lag_drift_samples']<2205 and metrics['five_second_target']>.98 and metrics['five_second_role_margin']>.01 and metrics['mute_peak']==0
        output['cases'][cell]={'artifact_sha256':artifact,'prior_186ms_gate':'FAIL 7/10 margin','expected':role,'1s':ones,'5s':five,'metrics':metrics}
        print(cell,json.dumps(metrics),flush=True)
Path('score-review/contiguous-result.json').write_text(json.dumps(output,indent=2)+'\n')
