"""Independent artifact readback: exact bytes/stock-native saves, reported lags challenged on held-out audio."""
import argparse,hashlib,io,json,wave,zipfile
import numpy as np
from scipy import signal
import yaml
RATE=22050
sha=lambda b:hashlib.sha256(b).hexdigest()
def readwav(b):
    with wave.open(io.BytesIO(b)) as w:
        assert (w.getframerate(),w.getnchannels(),w.getsampwidth())==(RATE,1,2)
        return w.readframes(w.getnframes())
def arr(b):return np.frombuffer(b,dtype='<i2').astype(float)
def st(z,E,n):
    b=list(yaml.safe_load_all(z.read(E+n+'.sav')))[-1]['battleGame']
    u=next(u for u in b['units'] if u['id']==b['selectedUnit'])
    weapon=[i for i in b['items'] if i.get('owner')==u['id'] and i.get('inventoryslot')=='STR_RIGHT_HAND' and i.get('type')=='STR_SF_SURVEY_TOOL']
    assert len(weapon)==1
    ammo=next(i for i in b['items'] if i['id']==weapon[0]['ammoItem'])
    assert b['missionType']=='STR_SF_RELAY' and b['depth']==0 and b['ambience']==41 and abs(b['ambientVolume']-.65)<1e-6
    return dict(selected=u['id'],position=u['position'],tu=u['tu'],turn=b['turn'],ammo=ammo['ammoqty'],weapon=weapon[0]['id'],ambience=b['ambience'],ambientVolume=b['ambientVolume'])

def main(p,composition_artifact,refined_score_artifact):
    z=zipfile.ZipFile(p); E='av-evidence/' if 'av-evidence/mix-result.json' in z.namelist() else ''
    r=json.loads(z.read(E+'mix-result.json'))
    source=json.loads(z.read(E+'refined-composition-result.json'))
    assert source['status']=='PASS_REFINED_COMPOSITION_SOURCE_NATIVE_PENDING'
    package=z.read('build/signal-frontier-source.zip')
    assert sha(package)==source['candidate']==r['candidate']
    original=zipfile.ZipFile(io.BytesIO(zipfile.ZipFile(composition_artifact).read('build/signal-frontier-source.zip')))
    composed=zipfile.ZipFile(io.BytesIO(package))
    assert len(original.namelist())==135 and original.namelist()==composed.namelist()
    diff=[name for name in original.namelist() if original.read(name)!=composed.read(name)]
    isol=zipfile.ZipFile(refined_score_artifact)
    expected={f'data/SF_ORIGINAL/SOUND/{name}.wav':isol.read(f'av-evidence/new-{name}-reference.wav') for name in ['gmenbase','gmgeo1','gminter','gmtactic1']}
    assert set(diff)==set(expected) and all(composed.read(p)==expected[p] for p in diff)
    assert source['unchangedCAT']==sha(composed.read('data/SF_ORIGINAL/SOUND/SAMPLE2.CAT'))
    assert r['stock']=='d39ad766c9c2054caa9a1a65e294d1ac93fb2a6de577a5dbe3e938cb66c60038'
    files=['gmtactic1-reference.wav','cue-41.wav','cue-40.wav']
    digests=['fb5827dd55fcff03387951fabfc3f93aefd862a05cd1fc748e27bc144dd4f13c','e9bea588930caaa7c2786f193bf22a3426626d1140e419f9341819cd02749155','94eb4b60b618a2d531516d9b89024a8e452fa968de20c139038f785a21a5d9b5']
    ref=[]
    for f,h in zip(files,digests):
        b=z.read(E+f);assert sha(b)==h;ref.append(arr(readwav(b)))
    before=[];after=[];attempt={}
    for label in ('combined','music-only','effects-only','mute'):
        if label not in r['arms']:continue
        obs=r['arms'][label]
        if 'audio' not in obs:
            attempt[label]={'error':obs.get('error','audio missing')};continue
        a=st(z,E,label+'-before');b=st(z,E,label+'-after')
        assert a==obs['before'] and b==obs['after'] and a['ammo']==b['ammo']+1 and a['tu']>b['tu']
        before.append(a);after.append(b)
        raw=z.read(E+label+'-mix.pcm');assert raw==readwav(z.read(E+label+'-mix.wav'));x=arr(raw)
        offsets=obs['audio']['offsets_pre'];active=[i for i,v in enumerate(offsets) if v is not None]
        pre=slice(RATE,int(RATE*5.5));post=slice(10*RATE,14*RATE);pred=np.zeros(len(x));gain=[]
        if active:
            A=np.stack([ref[i][(np.arange(len(x))+offsets[i]-RATE)%len(ref[i])] for i in active],axis=1)
            # Fit using independent analytic covariance and test with unchanged gains on holdout.
            P=A[pre]-A[pre].mean(0);c=np.linalg.solve(P.T@P,P.T@(x[pre]-x[pre].mean()))
            pred=A@c;gain=c.tolist();cpost=np.corrcoef(pred[post],x[post])[0,1]
            rr=x[post]-pred[post]
            error=float(np.sqrt(np.mean(rr**2)))
        else:cpost=None;error=0.
        residual=x-pred;start=6*RATE;rr=residual[start:10*RATE];p=ref[2]-np.mean(ref[2]);n=len(p)
        cv=signal.correlate(rr,p,mode='valid',method='fft')
        u=np.r_[0,np.cumsum(rr)];v=np.r_[0,np.cumsum(rr*rr)]
        ss=v[n:]-v[:-n]-(u[n:]-u[:-n])**2/n
        score=np.where(ss>n*15**2,cv/np.sqrt(np.maximum(ss,1)*np.dot(p,p)),0)
        lag=int(np.argmax(score));result={'before':a,'after':b,'raw_sha256':sha(raw),'gain':gain,'postHoldoutCorrelation':cpost,'postHoldoutRMSError':error,'pulseCorrelation':float(score[lag]),'pulseAbsoluteSeconds':(lag+start)/RATE,'peak':float(np.max(np.abs(x))),'clipped':int(np.sum(np.abs(x)>=32767)),'nativePass':obs['pass']}
        attempt[label]=result
    same=bool(before) and all(t==before[0] for t in before) and all(t==after[0] for t in after)
    print(json.dumps({'candidate':source['candidate'],'archiveChanges':diff,'nativeStatus':r['status'],'matchedState':same,'arms':attempt},indent=2))
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('artifact',help='run52005084385/artifact17934152828 ZIP');a.add_argument('composition_artifact',help='run51982673975/artifact17925561386 ZIP');a.add_argument('refined_score_artifact',help='run52004144198/artifact17933887817 ZIP');v=a.parse_args();main(v.artifact,v.composition_artifact,v.refined_score_artifact)
