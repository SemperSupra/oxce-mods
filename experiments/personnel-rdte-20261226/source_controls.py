"""Machine-check exact source predicates + derived acceptance cases; not engine runtime."""
from pathlib import Path
import hashlib,json,yaml
# Run with two local or public source checkouts (no network by this script).
import argparse,subprocess
parser=argparse.ArgumentParser();parser.add_argument("--engine",required=True);parser.add_argument("--studio",required=True);args=parser.parse_args()
refs={"engine":"668880bb756852f0734cfe92e438e400080a2f4d","studio":"56fdd28853d2545d720d7626e801cff7e5d1a10c"}
expected={'GeoscapeEventState.cpp': 'e609d3cee830ad4285abe5e0d22facb9d3cb9fea', 'Base.cpp': 'ac1a454d0b8beedde426e25bbac95d21d8cc3274', 'PurchaseState.cpp': '581f3b8f3dca02e8c56ffa6caf17fc82c80d0017', 'RuleManufacture.cpp': '36e7a85863455db17e4b492c5d18d5fd9bfd86fc', 'Mod.cpp': '39e407ac991fecf0a2178c758664b1ac725d7f64', 'Transfer.cpp': 'babca51db06705676d5cd7e3b6876e8b07902470', 'Production.cpp': '0f483500d55e13a67c41f5da318bec4a6a924643', '30-strategy.rul': 'fc02fd4b8bbf2b82440d86058afb7e5f8085d1e0', '20-personnel.rul': '4f5ddbfc8cc076272937b1a2342917a1f1999c38', '10-core.rul': '152f05da160a84044d62b2908b75ebb8899179e1'}
paths={'GeoscapeEventState.cpp': ('engine', 'src/Geoscape/GeoscapeEventState.cpp'), 'Base.cpp': ('engine', 'src/Savegame/Base.cpp'), 'PurchaseState.cpp': ('engine', 'src/Basescape/PurchaseState.cpp'), 'RuleManufacture.cpp': ('engine', 'src/Mod/RuleManufacture.cpp'), 'Mod.cpp': ('engine', 'src/Mod/Mod.cpp'), 'Transfer.cpp': ('engine', 'src/Savegame/Transfer.cpp'), 'Production.cpp': ('engine', 'src/Savegame/Production.cpp'), '30-strategy.rul': ('studio', 'signal-frontier/user/mods/signal-frontier/Ruleset/30-strategy.rul'), '20-personnel.rul': ('studio', 'signal-frontier/user/mods/signal-frontier/Ruleset/20-personnel.rul'), '10-core.rul': ('studio', 'signal-frontier/user/mods/signal-frontier/Ruleset/10-core.rul')}
corpus={}
for name,(repo,path) in paths.items():
    raw=subprocess.check_output(["git","-C",getattr(args,repo),"show",refs[repo]+":"+path]);corpus[name]={"sha":expected[name],"content":raw.decode()}
checks=0
def check(name,expr):
    global checks
    if not expr:raise RuntimeError('FAIL '+name)
    checks+=1;print('PASS_SOURCE_CONTROL',name)
def src(file):return corpus[file]['content']
def section(file,first,last):return src(file).split(first,1)[1].split(last,1)[0]
for name,v in sorted(corpus.items()):
    raw=v['content'].encode();calc=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
    check('git_blob '+name,calc==v['sha'])
core=yaml.safe_load(src('10-core.rul')); people=yaml.safe_load(src('20-personnel.rul')); strategy=yaml.safe_load(src('30-strategy.rul'))
base=core['startingBase'];fac={f['type']:f for f in core['facilities']};built=lambda f,key:sum(fac[x['type']].get(key,0) for x in f if x['buildTime']==0)
quarters=built(base['facilities'],'personnel');initial=sum(base['randomSoldiers'].values())+base['scientists']+base['engineers']
check('baseline resident 8 capacity 16 labs 8 workshops 0', (initial,quarters,built(base['facilities'],'labs'),built(base['facilities'],'workshops'))==(8,16,8,0))
check('baseline hiring time and fee', (core['timePersonnel'],core['costScientist'],core['costEngineer'],people['soldiers'][0]['costBuy'])==(72,30000,25000,100))
check('stock default hire price doubles scientist and engineer salaries', 'return _costHireEngineer != 0 ? _costHireEngineer : _costEngineer * 2;' in src('Mod.cpp') and 'return _costHireScientist != 0 ? _costHireScientist: _costScientist * 2;' in src('Mod.cpp'))
check('effective one-each hire cost 110100', people['soldiers'][0]['costBuy']+core['costScientist']*2+core['costEngineer']*2==110100)
for first,last,t in [('int Base::getTotalSoldiers()', 'int Base::getAvailableScientists()', 'TRANSFER_SOLDIER'),('int Base::getTotalScientists()', 'int Base::getAvailableEngineers()', 'TRANSFER_SCIENTIST'),('int Base::getTotalEngineers()', 'int Base::getTotalOtherStaffAndInventoryCost(', 'TRANSFER_ENGINEER')]:
    s=section('Base.cpp',first,last);check('quarters includes pending '+t,'_transfers' in s and t in s and 'getQuantity()' in s)
check('quarters reserve each spawning production including hold','total += 1;' in section('Base.cpp','int Base::getUsedQuarters()','int Base::getAvailableQuarters()'))
for name,body,nextbody in [('quarters','int Base::getAvailableQuarters()','double Base::getUsedStores('),('labs','int Base::getAvailableLaboratories()','int Base::getUsedWorkshops()'),('workshops','int Base::getAvailableWorkshops()','int Base::getUsedHangars()')]:
    check('completed facility only '+name,'getBuildTime() == 0' in section('Base.cpp',body,nextbody))
check('hire overflow guard','_pQty + 1 > _base->getAvailableQuarters() - _base->getUsedQuarters()' in src('PurchaseState.cpp'))
check('hire personnel transfer rule','new Transfer(_game->getMod()->getPersonnelTime())' in src('PurchaseState.cpp'))
event=section('GeoscapeEventState.cpp','// 3. spawn/transfer persons','// 3. spawn/transfer multiple soldiers')
check('event transfer to HQ fixed 24h and no hiring capacity guard',event.count('new Transfer(24)')==3 and 'hq->getTransfers()->push_back(t)' in event and 'getAvailableQuarters' not in event)
gifts=[(e.get('name',e.get('type')),e.get('spawnedPersonType'),e['spawnedPersons']) for e in strategy['events'] if 'spawnedPersons' in e]
check('actual public event gifts', [(g[1],g[2]) for g in gifts]==[('STR_SCIENTIST',2),('STR_SF_SURVEYOR',1),('STR_SF_SURVEYOR',1)])
print('EVENT_GIFTS',gifts)
prod=section('Production.cpp','bool Production::haveEnoughLivingSpaceForOneMoreUnit','bool Production::haveEnoughMaterialsForOneMoreUnit')
check('academy living-space gate uses existing project reservation','getAvailableQuarters() < b->getUsedQuarters()' in prod)
check('academy delay default 24h second field minimum 1','std::max(1, _rules->getTransferTimes().size() < 2 ? 24 : _rules->getTransferTimes().at(1))' in src('Production.cpp'))
check('academy positive manufacturing time and fields','Manufacturing time must be greater than zero' in src('RuleManufacture.cpp') and 'reader.tryRead("spawnedPersonType",' in src('RuleManufacture.cpp') and 'reader.tryRead("transferTimes",' in src('RuleManufacture.cpp'))
# Derived boundary model, explicitly separate from compiled engine.
used=lambda resident,pending,reserved:resident+pending+reserved
canhire=lambda resident,pending,reserved,n:used(resident,pending,reserved)+n<=quarters
check('hire last slot passes',canhire(8,7,0,1))
check('hire next slot blocked',not canhire(8,8,0,1))
check('academy reserves even hold and prevents extra hire',not canhire(8,7,1,1))
check('event overflow adverse: full HQ plus two scientists exceeds capacity',used(8,8+2,0)==18)
check('academy exactly one reserved final space accepted',quarters>=used(8,7,1))
check('academy while overbooked blocked',not quarters>=used(8,8,1))
extra={'type':'STR_SF_QUARTERS','buildTime':12};facilities=base['facilities']+[extra]
check('quarters under construction grants zero',built(facilities,'personnel')==16);extra['buildTime']=0;check('completed quarters grants 16',built(facilities,'personnel')==32)
check('baseline cannot run positive-engineer workshop project',built(base['facilities'],'workshops')==0)
print('PASS_SOURCE_CONTROLS',checks)
