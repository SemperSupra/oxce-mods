from pathlib import Path
from copy import deepcopy
import sys
from passive import invariant, SEED
from progression import read_state, sha, SHELL, PASSIVE, check
raw=Path(sys.argv[1]).read_bytes()
check(sha(raw)==SEED,'wrong seed')
s=read_state(raw)
invariant(s,s)
c=deepcopy(s);c['discovered']=sorted([SHELL,PASSIVE]);invariant(c,s)
for key,val in [('sample',1),('soldiers',0),('shells',5),('battle','fake'),('missionStats',[]),('discovered',[]),('generatedEvents',{'STR_SF_FOLLOWUP_BRIEF':1})]:
    t=deepcopy(s);t[key]=val
    try:invariant(t,s)
    except RuntimeError:continue
    raise RuntimeError('mutant passed '+key)
print('PASS genuine no-sample recovery invariant and 7 mutation controls')
