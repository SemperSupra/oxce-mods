#!/usr/bin/env python3
"""Synthetic save-shaped test for the independent state oracle, not real game saves."""
import copy,pathlib,tempfile,yaml
from verify_progress import verify,RX,SIGNAL
head={'mods':['signal-frontier ver: 0.1.0','mpss-fixture ver: 0.0.1'],'engine':'fixture','build':'fixture'}
seq=[]
for i in range(4):seq.append([copy.deepcopy(head),{'end':0,'bases':[{}],'daysPassed':min(i,2),'discovered':[[],[RX],[RX,SIGNAL],[RX,SIGNAL]][i]}])
with tempfile.TemporaryDirectory() as d:
    def run(rows):
        paths=[]
        for i,r in enumerate(rows):
            p=pathlib.Path(d)/str(i);p.write_text(yaml.safe_dump_all(r,explicit_start=True));paths.append(p)
        return verify(paths)
    assert run(seq)['status']=='save_state_only_pass'
    cases=['premature','no-prerequisite','missing-companion','campaign-ended','reload-lost','time-backwards','identity-change','missing-doc','duplicate-discovery']
    for k in cases:
        s=copy.deepcopy(seq)
        if k=='premature':s[0][1]['discovered']=[SIGNAL]
        elif k=='no-prerequisite':s[1][1]['discovered']=[]
        elif k=='missing-companion':s[2][0]['mods'].pop()
        elif k=='campaign-ended':s[2][1]['end']=1
        elif k=='reload-lost':s[3][1]['discovered']=[RX]
        elif k=='time-backwards':s[3][1]['daysPassed']=-1
        elif k=='identity-change':s[2][0]['build']='other'
        elif k=='missing-doc':s[2].pop()
        else:s[2][1]['discovered'].append(RX)
        try:run(s)
        except (AssertionError,KeyError):print(k,'REJECTED');continue
        raise AssertionError('false accept '+k)
print('1 positive and 9 negative synthetic save-oracle dispositions correct; native NOT_RUN')
