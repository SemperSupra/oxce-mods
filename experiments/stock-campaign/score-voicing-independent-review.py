"""Independent readback of original Signal Frontier candidate artifacts (no audio generation).

Materialize public artifacts 17712870315 as baseline-audio/geoscape.zip and
17924457933 as candidate-audio/intercept.zip; verify their published SHA-256
from the owning DLE. Invoke this script from the evidence root with mode
opening or sustain and the new artifact ZIP. NumPy/SciPy required. Result
JSON remains a separate observer receipt, not a game asset.
"""
import argparse,json,io,zipfile,hashlib,wave,pathlib
import numpy as np
from scipy import signal
ARCHIVES={
 "old":"c4bd4d9f42c1989690598b49201354baec9d44f27817ec26c03176da5128af70",
 "short":"242a07d851ca92c33512492770a824869f5a739f0521d96ea6c83c404f58e12f",
 "long":"0e7695ad2ca64eed21731321d87f15ba9fe032394696d96ea8607069ba8901f0",
 "new":"90c756618b0977eaed2ebc3d143aa71ce06d3a85be70ac25e6ec62464a4ea60e",
}
ROLES=("gmgeo1","gmtactic1","gminter","gmenbase")
def sha(b):return hashlib.sha256(b).hexdigest()
def wav(b):
 with wave.open(io.BytesIO(b),'rb') as f:
  assert (f.getnchannels(),f.getsampwidth(),f.getframerate())==(1,2,22050)
  return np.frombuffer(f.readframes(f.getnframes()),dtype='<i2').astype(np.float64)
def fget(z,n):return z.read("av-evidence/"+n)
def reference(z,label,role,expected):
 b=fget(z,label+"-"+role+"-reference.wav")
 assert sha(b)==expected,(label,role,sha(b))
 w=wav(b)
 if label=="new":
  candidate=json.loads(fget(z,"archive-delta.json"))["candidateSha256"]
  seconds=(24 if role=="gminter" else 32) if candidate==ARCHIVES["short"] else (72 if role=="gminter" else 96)
  assert len(w)==seconds*22050 and w[0]==w[-1]==0,np.max(np.abs(w))
 return w
def receipt(z,archive):
 a=json.loads(fget(z,"archive-delta.json"))
 assert a["candidateSha256"]==ARCHIVES[archive]
 assert a["baselineSha256"]==ARCHIVES["old"] and a["members"]==135
 assert {x["path"].split("/")[-1] for x in a["differences"]}=={r+".wav" for r in ROLES}
 return {x["path"].split("/")[-1][:-4]:x for x in a["differences"]}
def peak_match(ref,x):
 n=len(x); y=x-x.mean()
 p=np.r_[0,np.cumsum(ref)];q=np.r_[0,np.cumsum(ref*ref)]
 var=q[n:]-q[:-n]-(p[n:]-p[:-n])**2/n
 c=signal.correlate(ref,y,mode="valid",method="fft")/np.sqrt(np.maximum(var,1.)*np.dot(y,y))
 i=int(np.argmax(c));return float(c[i]),i
def readcase(z,label,expected):
 w=fget(z,label+".wav");pcm=fget(z,label+".pcm")
 x=wav(w);assert np.array_equal(x,np.frombuffer(pcm,dtype='<i2'))
 assert (len(x),int(max(abs(x))),sha(pcm))==(expected["samples"],int(expected["peak"]),expected["pcm"])
 return x
def opening(path):
 with zipfile.ZipFile(path) as z,zipfile.ZipFile("baseline-audio/geoscape.zip") as short,zipfile.ZipFile("candidate-audio/intercept.zip") as long:
  r={k:receipt(v,k) for k,v in [("new",z),("short",short),("long",long)]}
  refs={}
  for role in ROLES:
   refs["new-"+role]=reference(z,"new",role,r["new"][role]["newSha256"])
   refs["old-"+role]=reference(z,"old",role,r["new"][role]["oldSha256"])
   refs["short-"+role]=reference(short,"new",role,r["short"][role]["newSha256"])
   refs["long-"+role]=reference(long,"new",role,r["long"][role]["newSha256"])
  j=json.loads(fget(z,"score-state-result.json"));assert j["new"]==ARCHIVES["new"] and j["stock"]=="d39ad766c9c2054caa9a1a65e294d1ac93fb2a6de577a5dbe3e938cb66c60038"
  out=[]
  for label,e in j["cases"].items():
   x=readcase(z,label,e);r={"case":label,"peak":int(max(abs(x))),"samples":len(x)}
   if "target" in e:
    target=e["target"];windows=[]
    for i in range(10):
     off=int((1+i*.55)*22050);q=x[off:off+4096]
     values={k:peak_match(v,q) for k,v in refs.items()}
     others=max((v[0],k) for k,v in values.items() if k!=target)
     windows.append({"offset":off,"match":values[target][0],"lag":values[target][1],"competitor":others[1],"competitor_match":others[0]})
    r.update(windows=windows,min_match=min(w["match"] for w in windows),margin_n=sum(w["match"]>w["competitor_match"]+.01 for w in windows))
    r["pass"]=r["min_match"]>.98 and r["margin_n"]>=8 and 100<r["peak"]<32767
   else:r["pass"]=r["peak"]==0 and len(x)>=88200
   assert r["pass"]==e["pass"],(label,r["pass"],e["pass"])
   out.append(r)
  return {"artifact_sha256":sha(pathlib.Path(path).read_bytes()),"mode":"opening","result":out}
def sustain(path):
 with zipfile.ZipFile(path) as z,zipfile.ZipFile("baseline-audio/geoscape.zip") as short,zipfile.ZipFile("candidate-audio/intercept.zip") as long:
  r={k:receipt(v,k) for k,v in [("new",z),("short",short),("long",long)]}
  j=json.loads(fget(z,"score-state-result.json"));assert j["new"]==ARCHIVES["new"] and j["stock"]=="d39ad766c9c2054caa9a1a65e294d1ac93fb2a6de577a5dbe3e938cb66c60038"
  role="gmgeo1" if j["cell"]=="strategic" else "gmtactic1"
  ref=reference(z,"new",role,r["new"][role]["newSha256"])
  refs={"long":reference(long,"new",role,r["long"][role]["newSha256"]),"short":np.tile(reference(short,"new",role,r["short"][role]["newSha256"]),2),"own_opening":np.tile(ref[:32*22050],3)}
  out=[]
  for label,e in j["cases"].items():
   x=readcase(z,label,e);r={"case":label,"peak":int(max(abs(x))),"samples":len(x)}
   if "windows" in e:
    for key,starts,n,min_n in [("brief",[(34+i*.75)*22050 for i in range(10)],4096,8),("one",[t*22050 for t in (34,35.5,37,38.5,40,41.5)],22050,5),("five",[t*22050 for t in (34,39)],110250,2)]:
     a=[]
     for off in map(int,starts):
      q=x[off:off+n]
      match,lag=peak_match(ref,q)
      others=max((peak_match(v,q)[0],k) for k,v in refs.items())
      a.append({"offset":off,"match":match,"lag":lag,"competitor":others[1],"competitor_match":others[0]})
     timing=[w["lag"]-w["offset"] for w in a]
     g={"windows":a,"min_match":min(w["match"] for w in a),"margin_n":sum(w["match"]>w["competitor_match"]+.01 for w in a),"development_n":sum(32*22050<=w["lag"]<64*22050 for w in a),"lag_drift":max(timing)-min(timing)}
     g["pass"]=g["min_match"]>.98 and g["margin_n"]>=min_n and g["development_n"]==len(a) and g["lag_drift"]<8820
     r[key]=g
    r["pass"]=all(r[k]["pass"] for k in ("brief","one","five")) and 100<r["peak"]<32767
   else:r["pass"]=r["peak"]==0 and len(x)>=42*22050
   assert r["pass"]==e["pass"],(label,r["pass"],e["pass"])
   out.append(r)
  return {"artifact_sha256":sha(pathlib.Path(path).read_bytes()),"mode":"sustain","result":out}
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("mode",choices=("opening","sustain"));p.add_argument("path");a=p.parse_args()
 r=(opening if a.mode=="opening" else sustain)(a.path)
 out=pathlib.Path(a.path).with_suffix(".independent.json");out.write_text(json.dumps(r,indent=2))
 for c in r["result"]:print(c["case"], {k:v for k,v in c.items() if k not in ("windows","brief","one","five")}, {k:{kk:vv for kk,vv in c[k].items() if kk!="windows"} for k in ("brief","one","five") if k in c})
 print(out,sha(out.read_bytes()))
