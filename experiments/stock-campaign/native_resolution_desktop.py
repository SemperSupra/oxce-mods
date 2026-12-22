"""Actual stock desktop resolution control; visual and persisted-config receipts."""
import json,os,subprocess as sp,time
from pathlib import Path
from PIL import Image
import yaml
import native_av_wall as av
R,E=av.ROOT,av.EVIDENCE
av.require(av.sha(av.STOCK)=='d39ad766c9c2054caa9a1a65e294d1ac93fb2a6de577a5dbe3e938cb66c60038','stock pin')
av.require(av.sha(av.CONTENT)=='46ddcbebf7bb5e21f1921bf3b378d6b2a09a5aeb334ddad1b61817e07d6fd0a0','package pin')
p,saves,argv=av.profile('desktop-video',0); log=p/'user/openxcom.log';config=p/'config/options.cfg';out=(E/'desktop-video-console.txt').open('w');r={'binary':av.sha(av.STOCK),'content':av.sha(av.CONTENT),'status':'NOT_RUN','screens':[]}
proc=sp.Popen(argv,cwd=p,env=dict(os.environ,SDL_AUDIODRIVER='dummy'),stdout=out,stderr=sp.STDOUT)
def geometry():
    q=sp.run(['xdotool','search','--onlyvisible','--pid',str(proc.pid)],capture_output=True,text=True)
    if q.returncode or not q.stdout.strip():q=sp.run(['xdotool','search','--onlyvisible','--name','Signal Frontier|OpenXcom|OXCE'],capture_output=True,text=True)
    ids=q.stdout.splitlines()
    for id in ids:
        lines=sp.check_output(['xdotool','getwindowgeometry','--shell',id],text=True).splitlines();g={k:int(v) for k,v in (x.split('=',1) for x in lines if '=' in x) if v.lstrip('-').isdigit()}
        if g.get('WIDTH',0)>=320 and g.get('HEIGHT',0)>=200:return id,g
    raise RuntimeError('stock visible window not found')
def grab(name):
    id,g=geometry();root=E/(name+'-root.png');sp.run(['scrot','-o',str(root)],check=True)
    im=Image.open(root);box=(g['X'],g['Y'],g['X']+g['WIDTH'],g['Y']+g['HEIGHT']);av.require(0<=box[0]<box[2]<=im.width and 0<=box[1]<box[3]<=im.height,'window not inside root')
    path=E/(name+'.png');im.crop(box).save(path);row={'name':name,'window':g,'sha256':av.sha(path)};r['screens'].append(row);print('DESKTOP_FRAME',json.dumps(row),flush=True);return g

def click(x,y):
    id,g=geometry();scale=min(g['WIDTH']/320,g['HEIGHT']/200);dx=(g['WIDTH']-320*scale)/2;dy=(g['HEIGHT']-200*scale)/2
    sp.run(['xdotool','mousemove','--window',id,str(round(dx+x*scale)),str(round(dy+y*scale)),'sleep','0.12','mousedown','1','sleep','0.1','mouseup','1'],check=True);time.sleep(.7)
def key(*args):sp.run(['xdotool','key',*args],check=True)
def opt():
    x=yaml.safe_load(config.read_bytes());o=x['options'];return {k.lower():v for k,v in o.items()}
try:
    until=time.monotonic()+25
    while time.monotonic()<until:
        av.require(proc.poll() is None,'stock terminated')
        if log.exists() and 'OpenXcom started successfully!' in log.read_text(errors='replace'):break
        time.sleep(.2)
    else:raise RuntimeError('stock startup absent')
    time.sleep(1.0);id,g=geometry();sp.run(['xdotool','windowfocus','--sync',id],check=True);key('Escape');time.sleep(1.5)
    before=grab('desktop-menu-before');av.require((before['WIDTH'],before['HEIGHT'])==(640,400),'wrong initial window')
    click(210,128);grab('desktop-options-before');click(164,34);grab('desktop-height-touched');key('End');key('--repeat','5','BackSpace');grab('desktop-height-cleared');sp.run(['xdotool','type','--clearmodifiers','480'],check=True);grab('desktop-height-entered');key('Return');click(58,184);time.sleep(1.2)
    applied=grab('desktop-applied-confirm');av.require((applied['WIDTH'],applied['HEIGHT'])==(640,480),'window did not resize to 640x480')
    click(95,130);time.sleep(.6);grab('desktop-after-confirm')
    opts=opt();r['native_config']={'width':opts.get('displaywidth'),'height':opts.get('displayheight')};av.require(r['native_config']=={'width':640,'height':480},'native config did not retain 640x480')
    click(210,128);after=grab('desktop-options-reopened');av.require((after['WIDTH'],after['HEIGHT'])==(640,480),'reopen changed window');click(48,36);grab('desktop-audio-post-resize');click(48,16);grab('desktop-video-post-resize');r['status']='PASS_WINDOW_AND_NATIVE_CONFIG_NEEDS_VISUAL_REVIEW'
except Exception as e:r['failure']=str(e);print('DESKTOP_FAILURE',e,flush=True)
finally:
    if config.exists():(E/'desktop-final-options.cfg').write_bytes(config.read_bytes())
    if proc.poll() is None:proc.terminate();proc.wait(timeout=5)
    out.close()
    if log.exists():(E/'desktop-video-engine.log').write_bytes(log.read_bytes())
    (E/'desktop-resolution-result.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
av.require(r['status'].startswith('PASS'),'native desktop resolution qualification incomplete')
