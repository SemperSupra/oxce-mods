"""Synthetic public-safe graph fixture, only in a derived RDTE archive."""
import argparse, hashlib,json, pathlib,zipfile, yaml
BASE='164e0f1a22df57b39e4e6163629887dbbdf2fdc109ada91d7e0d4abca6110187'
ROOT='user/mods/signal-frontier/'
A='STR_ADV_TEST_MATERIAL';B='STR_ADV_TEST_TOOLING';C='STR_ADV_TEST_PRESSURE';D='STR_ADV_TEST_CHARTER';P='STR_ADV_TEST_LAB_OK';N='STR_ADV_TEST_LAB_MISSING'
LABELS={A:'Materials analysis',B:'Precision tooling',C:'Pressure systems',D:'Alternative charter',P:'Lab service test',N:'Missing service test'}
RULE={'research':[{'name':A,'cost':3},{'name':B,'cost':3},{'name':C,'cost':3,'dependencies':[A,B]},{'name':D,'cost':3,'unlocks':[C],'disables':[B]},{'name':P,'cost':3,'requiresBaseFunc':['ADV_TEST_LAB']},{'name':N,'cost':3,'requiresBaseFunc':['ADV_TEST_MISSING']} ]}
def req(c,m):
 if not c:raise RuntimeError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('base',type=pathlib.Path);p.add_argument('out',type=pathlib.Path);p.add_argument('receipt',type=pathlib.Path);a=p.parse_args()
 req(sha(a.base.read_bytes())==BASE,'baseline digest mismatch');rule=yaml.safe_dump(RULE,sort_keys=False).encode();req(yaml.safe_load(rule)==RULE,'fixture YAML mismatch')
 with zipfile.ZipFile(a.base) as z,zipfile.ZipFile(a.out,'w') as dst:
  old=z.namelist();req(len(old)==len(set(old))==135,'unexpected baseline');f=ROOT+'Ruleset/99-advancement-rdte.rul';lang=ROOT+'Language/en-US.yml';core=ROOT+'Ruleset/10-core.rul';req(f not in old,'existing fixture')
  for info in z.infolist():
   b=z.read(info.filename)
   if info.filename==lang:
    s=yaml.safe_load(b);req(not set(LABELS)&set(s['en-US']),'label collision');b=b.rstrip(b'\n')+b'\n'+''.join('  '+k+': '+json.dumps(v)+'\n' for k,v in LABELS.items()).encode();req(yaml.safe_load(b)['en-US']|LABELS==yaml.safe_load(b)['en-US'],'localization mismatch')
   elif info.filename==core:
    needle=b'    labs: 8\n';req(b.count(needle)==1 and b'ADV_TEST_' not in b,'lab source mismatch');b=b.replace(needle,needle+b'    provideBaseFunc: [ADV_TEST_LAB]\n',1)
   dst.writestr(info,b)
  info=zipfile.ZipInfo(f,date_time=(2020,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;dst.writestr(info,rule)
 with zipfile.ZipFile(a.base) as old,zipfile.ZipFile(a.out) as new:
  req(set(new.namelist())==set(old.namelist())|{f},'unexpected additions');changed=[n for n in old.namelist() if old.read(n)!=new.read(n)];req(set(changed)=={lang,core},'unexpected source changes');req(new.read(f)==rule,'wrong fixture bytes');req(new.read(core).replace(b'    provideBaseFunc: [ADV_TEST_LAB]\n',b'')==old.read(core),'core changes other than service');req(yaml.safe_load(old.read(lang))['en-US']|LABELS==yaml.safe_load(new.read(lang))['en-US'],'language changes other than labels')
  receipt={'baseline':BASE,'fixture':sha(a.out.read_bytes()),'fixture_rule_sha256':sha(rule),'changed':changed,'added':[f],'fixture_only':True,'graph':RULE,'release_qualified':False}
  a.receipt.write_text(json.dumps(receipt,sort_keys=True,indent=2));print(json.dumps(receipt,sort_keys=True))
if __name__=='__main__':main()
