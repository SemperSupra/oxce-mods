#!/usr/bin/env python3
"""Synthetic test of startup oracle only; no native runtime claim."""
import pathlib,subprocess,sys,tempfile
awk=pathlib.Path(sys.argv[1]).resolve()
load='Loading data...';active='Active mods:';sf='- signal-frontier v0.1.0';fx='- mpss-fixture v0.0.1';extra='- other v1';data='Data loaded successfully.';lang='Language loaded successfully.';start='OpenXcom started successfully!'
base=[load,active,sf,data,lang,start];comp=[load,active,sf,fx,data,lang,start]
cases=[('base',0,base,True),('companion',1,comp,True),('other-active-before-after',1,[load,active,extra,sf,fx,extra,data,lang,start],True),('no-companion',1,base,False),('unexpected-companion',0,comp,False),('wrong-master-name',1,[load,active,'- signal-frontier-extra v1',fx,data,lang,start],False),('wrong-companion-name',1,[load,active,sf,'- mpss-fixture-extra v1',data,lang,start],False),('error-only-companion',1,[load,active,sf,('ERROR',fx),data,lang,start],False),('error-after-active',1,[load,active,sf,fx,('ERROR','- mpss-fixture v0.0.1'),data,lang,start],False),('startup-before-load',1,[start,load,active,sf,fx,data,lang],False),('missing-language',1,[load,active,sf,fx,data,start],False),('old-generation',1,[*comp,load,active,sf,data,lang,start],False),('quoted-marker',1,[load,active,sf,fx,data,lang,'quoted '+start],False),('no-loading-marker',1,comp[1:],False)]
with tempfile.TemporaryDirectory() as d:
    for name,mode,lines,expected in cases:
        f=pathlib.Path(d)/name
        def record(x):
            severity,msg=x if isinstance(x,tuple) else ('INFO',x)
            return f'2026-01-01\t[{severity}]\t{msg}\n'
        f.write_text(''.join(map(record,lines)))
        p=subprocess.run(['awk','-F','\t','-v',f'require_companion={mode}','-f',str(awk),str(f)])
        assert (p.returncode==0)==expected,(name,p.returncode,expected)
        print(name,'PASS',p.returncode)
print(f'{len(cases)}/{len(cases)} startup-oracle synthetic dispositions correct; native NOT_RUN')
