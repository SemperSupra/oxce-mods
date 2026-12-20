#!/usr/bin/env python3
"""Verify native save progression evidence, NOT audiovisual presentation or inputs.
Usage: python3 verify_progress.py before.sav receiver.sav received.sav reloaded.sav
Requires PyYAML. Save only copies created by actual stock UI. No save mutation.
"""
import argparse,hashlib,json,pathlib,yaml
RX='STR_MPSS_FIXTURE_RECEIVER';SIGNAL='STR_MPSS_FIXTURE_RECEIVE'

def observation(path):
    raw=path.read_bytes()
    docs=list(yaml.safe_load_all(raw))
    assert len(docs)==2 and all(isinstance(d,dict) for d in docs),f'{path}: expected two YAML maps'
    head,game=docs
    mods=head['mods'];assert isinstance(mods,list) and all(isinstance(m,str) for m in mods)
    ids=[m.split(' ver: ',1)[0] for m in mods]
    assert ids==['signal-frontier','mpss-fixture'],f'{path}: wrong active mods {ids}'
    assert game['end']==0 and isinstance(game['bases'],list) and game['bases'],f'{path}: campaign ended or no base'
    discovered=game.get('discovered',[]);assert isinstance(discovered,list) and all(isinstance(x,str) for x in discovered)
    assert len(set(discovered))==len(discovered),f'{path}: duplicate discovery'
    assert isinstance(game['daysPassed'],int)
    return {'sha256':hashlib.sha256(raw).hexdigest(),'mods':mods,'engine':head['engine'],'build':head['build'],'days':game['daysPassed'],'end':game['end'],'discovered':sorted(discovered)}

def verify(paths):
    assert len(paths)==4
    rows=[observation(p) for p in paths]
    expected=[set(),{RX},{RX,SIGNAL},{RX,SIGNAL}]
    for i,(r,e) in enumerate(zip(rows,expected)):
        assert set(r['discovered'])&{RX,SIGNAL}==e,f'stage {i}: incorrect fixture discoveries'
        assert (r['mods'],r['engine'],r['build'])==(rows[0]['mods'],rows[0]['engine'],rows[0]['build']),f'stage {i}: changed runtime identity'
        if i:assert r['days']>=rows[i-1]['days'],f'stage {i}: chronology reversed'
    assert len({r['sha256'] for r in rows[:3]})==3,'reused saves in progression'
    assert rows[2]['discovered']==rows[3]['discovered'],'cold reload discovery mismatch'
    return {'status':'save_state_only_pass','claims_excluded':['actual UI action provenance','signal image/caption playback','audio','native venue identity beyond save header'],'stages':rows}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('saves',type=pathlib.Path,nargs=4)
    print(json.dumps(verify(p.parse_args().saves),sort_keys=True,indent=2))
if __name__=='__main__':main()
