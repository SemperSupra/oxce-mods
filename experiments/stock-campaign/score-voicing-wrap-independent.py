"""Independent native 96s wrap checker of original score stock OXCE.
Consumes exact retained ZIPs, not renderer. Requires NumPy and SciPy.
Prior references from baseline-audio/geoscape.zip artifact 17712870315
and candidate-audio/intercept.zip artifact 17924457933.
"""
import json,sys,zipfile,hashlib
from pathlib import Path
import numpy as np
from importlib.machinery import SourceFileLoader
from pathlib import Path
ref=SourceFileLoader('independent',str(Path(__file__).with_name('score-voicing-independent-review.py'))).load_module()
from independent import ARCHIVES, receipt, reference, fget, readcase, peak_match
R=22050
p=Path(sys.argv[1])
with zipfile.ZipFile(p) as z,zipfile.ZipFile("baseline-audio/geoscape.zip") as short,zipfile.ZipFile("candidate-audio/intercept.zip") as long:
 receipts={k:receipt(v,k) for k,v in [("new",z),("short",short),("long",long)]}
 j=json.loads(fget(z,"score-state-result.json"))
 assert j["new"]==ARCHIVES["new"] and j["stock"]=="d39ad766c9c2054caa9a1a65e294d1ac93fb2a6de577a5dbe3e938cb66c60038"
 role="gmgeo1" if j["cell"]=="strategic" else "gmtactic1"
 new=reference(z,"new",role,receipts["new"][role]["newSha256"])
 periodic=np.tile(new,2);span=len(new)
 rivals={"short_loop":np.tile(reference(short,"new",role,receipts["short"][role]["newSha256"]),4),"previous_long":np.tile(reference(long,"new",role,receipts["long"][role]["newSha256"]),2)}
 opening=np.tile(new[:32*R],3)
 out=[]
 for label,e in j["cases"].items():
  x=readcase(z,label,e);r={"case":label,"peak":int(max(abs(x))),"samples":len(x)}
  if label.endswith("active"):
   score,lag=peak_match(new,x[R:6*R]);phase=lag-R;seam=span-phase
   assert score>.98 and -R<phase<10*R and 85*R<seam<100*R and len(x)>seam+8*R
   r["anchor"]={"match":score,"lag":lag,"phase":phase,"seam_capture_sample":seam}
   for key,offsets,n,min_n in [("brief",(-6,-4.5,-3,-1.5,-.4,.4,1.5,3,4.5,6),4096,8),("one",(-5,-3,-1.5,1,3,5),R,5),("five",(-6,1),5*R,2),("cross",(-2,),5*R,1)]:
    rows=[]
    for offset in offsets:
     pos=seam+int(offset*R);w=x[pos:pos+n]
     lo=max(0,pos+phase-8820);hi=min(len(periodic),pos+phase+8820+n)
     c,k=peak_match(periodic[lo:hi],w);lag=lo+k
     other={name:peak_match(value,w)[0] for name,value in rivals.items()}
     if key=="cross":other["candidate_opening_loop"]=peak_match(opening,w)[0]
     rows.append({"offset":pos,"length":n,"match":c,"lag":lag,"competitors":other})
    lags=[v["lag"]-v["offset"] for v in rows]
    metrics={"windows":rows,"min_match":min(v["match"] for v in rows),"margin_n":sum(v["match"]>max(v["competitors"].values())+.01 for v in rows),"lag_drift":max(lags)-min(lags),"max_phase_error":max(abs(v-phase) for v in lags)}
    metrics["pass"]=metrics["min_match"]>.98 and metrics["margin_n"]>=min_n and metrics["lag_drift"]<8820 and metrics["max_phase_error"]<8820
    if key=="cross":metrics["pass"]=metrics["pass"] and rows[0]["lag"]<span<rows[0]["lag"]+n
    else:metrics["pass"]=metrics["pass"] and any(v["lag"]+n<=span for v in rows) and any(v["lag"]>=span for v in rows)
    r[key]=metrics
   r["pass"]=all(r[key]["pass"] for key in ("brief","one","five","cross")) and 100<r["peak"]<32767
  else:r["pass"]=r["peak"]==0 and len(x)>=105*R
  assert r["pass"]==e["pass"],(label,r["pass"],e["pass"])
  out.append(r)
 r={"artifact_sha256":hashlib.sha256(p.read_bytes()).hexdigest(),"result":out}
 dest=p.with_suffix(".independent.json");dest.write_text(json.dumps(r,indent=2))
 for k in out:print(k["case"], {n:v for n,v in k.items() if n not in ("brief","one","five","cross")}, {n:{nn:vv for nn,vv in k[n].items() if nn!="windows"} for n in ("brief","one","five","cross") if n in k})
 print(dest,hashlib.sha256(dest.read_bytes()).hexdigest())
