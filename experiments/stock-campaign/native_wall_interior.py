"""Exact stock paired interior-wall target and independently observed hostile turn."""
import json,time,subprocess as sp
import native_tactical_ab as ab
import native_av_wall as av
from native_tactical_followon import tactical, tile_map, selected, stats, edge, empty, pos

R=av.ROOT; E=av.EVIDENCE
seed=R/'prior-native/av-evidence/prepare-start.sav'
result={'seed':av.sha(seed),'candidate':av.sha(ab.CANDIDATE),'baseline':av.sha(ab.BASELINE),'stock':av.sha(av.STOCK),'wall':'NOT_RUN','hostile':'NOT_RUN'}
av.require(result['seed']=='4cfae34c856a59e850c7b88ab9231cfedec8df52e21d933aea840c8e5165d125','seed identity')
av.require(result['candidate']==ab.EXPECTED_CANDIDATE and result['baseline']=='c4bd4d9f42c1989690598b49201354baec9d44f27817ec26c03176da5128af70','package identity')
source=tactical(seed); anchor=None; wallseed=None; a=(3,11,0); target=(3,10,0); walk=(3,12,0)
av.require(stats(source)['position']==(3,13,0),'unexpected original selected position')
av.require(edge(tile_map(source),a,target)==(17,0),'wrong wall fixture')
av.require(empty(tile_map(source),target,{pos(u) for u in source['units']}),'wall target blocked by object/unit')
s=ab.Session('interior-prepare',ab.CANDIDATE,0,seed)
try:
    s.start(saved=True);b=s.f5('interior-start');ab.same_fixture(b,source,(3,12,0));
    b,cost=ab.ordinary(s,b,walk,'interior-approach-0');b,cost2=ab.ordinary(s,b,a,'interior-approach-1')
    av.require(cost==cost2==4,'expected four-TU normal step')
    while selected(b)['tu']>12:
        b,c=ab.ordinary(s,b,walk,'interior-drain-'+str(selected(b)['tu'])+'a');av.require(c==4,'drain cost')
        b,c=ab.ordinary(s,b,a,'interior-drain-'+str(selected(b)['tu'])+'b');av.require(c==4,'drain return cost')
    av.require(stats(b)['position']==a and selected(b)['tu']==12,'wrong bounded wall-ready exposure')
    anchor=b;wallseed=s.last;result['wall_seed']={'sha256':av.sha(wallseed),'state':stats(b),'edge':edge(tile_map(b),a,target),'target':target}
except Exception as e:result['wall_prepare_failure']=str(e);av.capture('interior-prepare-failure')
finally:s.stop()
if wallseed:
    for label,package in [('interior-candidate',ab.CANDIDATE),('interior-baseline',ab.BASELINE)]:
        try:result[label]=ab.test_arm(label,package,wallseed,anchor,target,4,False)
        except Exception as e:result[label+'-failure']=str(e);av.capture(label+'-failure')
    if all(k in result for k in ('interior-candidate','interior-baseline')):
        c,o=result['interior-candidate'],result['interior-baseline']
        old_cross=tuple(o['after']['position'])==target and 0<o['before']['tu']-o['after']['tu']<=12
        c_same_side=c['after']['position'][1]>=11 and tuple(c['after']['position'])!=target
        result['wall']='PASS_DIRECT_TARGET_DIFFERENTIAL' if old_cross and c_same_side else 'INCONCLUSIVE_OR_DEFECT'
# Independent hostile turn endpoint witness; no engine debug/FOW changes.
s=ab.Session('hostile-observed',ab.CANDIDATE,0,seed)
try:
    s.start(saved=True);b=s.f5('hostile-observed-before');av.click(255,152)
    def read(label):
        av.capture(label);txt=sp.run(['tesseract',str(E/(label+'.png')),'stdout','--psm','6'],capture_output=True,text=True,check=True).stdout
        print('OCR',label,repr(txt),flush=True);return txt.upper()
    t=read('hostile-modal');av.require('PROBES' in t and 'TURN' in t,'hostile modal not visually certified')
    av.command('key','space');seen=False
    for i in range(24):
        time.sleep(2);txt=read(f'hostile-observed-{i:02d}')
        if 'TURN 2' in txt or ('TURN' in txt and 'CLICK OR PRESS A KEY' in txt and 'PROBES' not in txt):
            seen=True;break
    av.require(seen,'subsequent player turn modal not witnessed')
    av.command('key','space');time.sleep(1.5);q=s.f5('hostile-observed-after');av.require(q['turn']>b['turn'],'save turn did not advance')
    def hostiles(z):return {str(u['id']):{'position':pos(u),'tu':u['tu'],'status':u.get('status')} for u in z['units'] if u['faction']==1}
    result['hostile']='TURN_ADVANCED_ENDPOINTS_ONLY';result['hostiles']={'before_turn':b['turn'],'after_turn':q['turn'],'before':hostiles(b),'after':hostiles(q)}
except Exception as e:result['hostile_failure']=str(e);av.capture('hostile-observed-failure')
finally:s.stop()
(E/'interior-result.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2));av.require(result['wall']=='PASS_DIRECT_TARGET_DIFFERENTIAL' and result['hostile']=='TURN_ADVANCED_ENDPOINTS_ONLY','incomplete independent qualification')
