"""Local-only preparation: native SF post-victory campaign progression.
Never writes seed; never launches hosted jobs. Actual native execution NOT_RUN.
Requires exact admitted stock binary, public game archive, original data roots,
verified prior tactical/post-victory saves and an owning victory receipt.
"""
from __future__ import annotations
import argparse, datetime as dt, hashlib, json, os, re, shutil, subprocess as sp, time
from pathlib import Path
from zipfile import ZipFile
import yaml
from PIL import Image, ImageOps
from stock_font_label import read_font,match as font_match

SHELL='STR_SF_SURVEY_SHELL'; EVIDENCE='STR_SF_FIELD_EVIDENCE'; RELAY='STR_SF_RELAY_RESEARCH'; PASSIVE='STR_SF_PASSIVE_SURVEY'
SAMPLE='STR_SF_RELAY_SAMPLE'; BRIEF='STR_SF_FOLLOWUP_BRIEF'; OPENING='STR_SF_RELAY'
FOLLOWUPS={'STR_SF_RESURVEY_SITE':'STR_SF_RESURVEY_MISSION','STR_SF_SECOND_SIGNAL_SITE':'STR_SF_SECOND_SIGNAL_MISSION'}
REPORTS={'STR_SF_RESURVEY_RESULT','STR_SF_SECOND_SIGNAL_RESULT'}
LABELS={SHELL:'Reference survey shell', EVIDENCE:'Examine relay sample', RELAY:'Signal investigation'}
ORDER=(SHELL,EVIDENCE,RELAY)

def check(ok,msg):
    if not ok: raise RuntimeError(msg)

def sha(raw): return hashlib.sha256(raw).hexdigest()
def read_state(raw):
    docs=list(yaml.safe_load_all(raw));check(len(docs)==2 and all(isinstance(d,dict) for d in docs),'expected two native save documents')
    head,game=docs
    check(head.get('version')=='Extended 8.6.5' and head.get('mods')==['signal-frontier ver: 0.1.0'],'wrong stock version/master')
    check(len(game.get('bases',[]))==1,'one-base P0 required');base=game['bases'][0]
    check(len(base.get('crafts',[]))==1,'one-craft P0 required');craft=base['crafts'][0]
    stamp=head['time'];when=dt.datetime(*(stamp[x] for x in ('year','month','day','hour','minute','second')))
    battle=game.get('battleGame');sites=game.get('missionSites',[])
    return {'sha':sha(raw),'time':when.isoformat(),'base':base.get('name'),'funds':game.get('funds',[]),
            'soldiers':len(base.get('soldiers',[])),'scientists':base.get('scientists',0),
            'craft':{k:craft.get(k) for k in ('id','status','fuel','dest')},
            'sample':base.get('items',{}).get(SAMPLE,0),'shells':base.get('items',{}).get(SHELL,0),
            'discovered':sorted(game.get('discovered',[])),
            'projects':{p['project']:{k:p[k] for k in ('assigned','spent','cost')} for p in base.get('research',[])},
            'generatedEvents':game.get('generatedEvents') or {},
            'missionStats':[{k:m.get(k) for k in ('id','type','success','score','markerId')} for m in (game.get('missionStatistics') or [])],
            'battle':None if not battle else battle.get('missionType'),
            'sites':[{k:s.get(k) for k in ('id','type','deployment','detected','secondsRemaining')} for s in sites]}

def count_event(state): return state['generatedEvents'].get(BRIEF,0)
def validate_seed(before,seed):
    check(before['battle']==OPENING,'pre-victory evidence must be opening tactical save')
    check(seed['battle'] is None,'post-victory seed still tactical')
    check(seed['base']==before['base'] and seed['craft']['id']==before['craft']['id'],'base/craft changed')
    check(seed['time']>=before['time'] and seed['soldiers']>0,'non-continuous or lost campaign')
    check(seed['sample']>before['sample'] and seed['sample']>0,'no recovered sample delta')
    old=before['missionStats'];new=seed['missionStats']
    check(len(new)==len(old)+1 and new[:-1]==old,'no single new native mission statistics record')
    last=new[-1];check(last['type']==OPENING and last['success'] is True and type(last['markerId']) is int and last['markerId']>0 and type(last['score']) is int,'not a decisive native opening victory record')
    check(seed['shells']>0,'no reference shell')
    check(seed['scientists']>=4 and not seed['projects'],'need four unassigned scientists/no pre-existing projects')
    check(not (set(seed['discovered']) & {SHELL,EVIDENCE,RELAY,PASSIVE,*REPORTS}),'already progressed/passive contamination')
    check(count_event(seed)==0 and not any(s['deployment'] in FOLLOWUPS or s['deployment']==OPENING for s in seed['sites']),'opening/followup not cleanly resolved')

def assert_route(state,prior):
    check(state['base']==prior['base'] and state['craft']['id']==prior['craft']['id'],'base/craft identity changed')
    check(state['battle'] is None and state['soldiers']>0,'campaign lost/tactical')
    check(not (set(state['discovered'])&{PASSIVE,*REPORTS}),'wrong research route or unearned sortie report')
    check(set(prior['discovered'])<=set(state['discovered']),'lost prior discovery')
    check(state['time']>=prior['time'],'campaign time went backwards')
    check(state['missionStats']==prior['missionStats'],'unexpected additional mission or lost victory record')

def assert_project(state,topic,prior):
    assert_route(state,prior);check(topic not in state['discovered'],'project unexpectedly pre-completed')
    check(set(state['projects'])=={topic} and state['projects'][topic]['assigned']==4,'exact requested project with four scientists not found')
    check(state['projects'][topic]['cost']>0,'nonpositive research cost')
    if topic==EVIDENCE:check(prior['sample']>0,'field evidence lacks preceding actual recovered sample')

def assert_complete(state,topic,prior):
    assert_route(state,prior);check(topic in state['discovered'] and topic not in state['projects'],'research not genuinely completed')
    check(state['scientists']>=4,'scientists not released at completion')

def followup_signature(state):
    return sorted((s['id'],s['type'],s['deployment']) for s in state['sites'] if s['deployment'] in FOLLOWUPS)
def followups_ready(state):
    sites=[s for s in state['sites'] if s['deployment'] in FOLLOWUPS]
    return (len(sites)==2 and {s['deployment']:s['type'] for s in sites}==FOLLOWUPS
            and all(s['detected'] is True and type(s['secondsRemaining']) is int and s['secondsRemaining']>0 for s in sites))
def assert_final(state,seed):
    assert_route(state,seed);check(set(ORDER)<=set(state['discovered']),'incomplete sample route')
    check(count_event(state)==1,'followup brief event not generated exactly once');check(followups_ready(state),'two exact detected positive-duration followups absent')

RESEARCH_RECT=(468,250,556,268)
RESEARCH_RGB_SHA='1beb782d6c86339237d07d96d9f2c520ae08adb9c1435b2e7ff1bccd9b7d9ea4'
BASE_INK={(248,240,212),(224,220,204)}
BASE_LABELS={
    'RESEARCH':((384,248,640,268),'cf8407b679a2c7b7c8c9f8c1d2afda14b2993f1a0b559a4f3f1dbfc2cbdeb9ae'),
    'GEOSCAPE':((384,378,640,398),'d33af059fd844926f8eb0b6cebbd2aefd5b5cad3d73b242bb2a0b942289c1cba'),
}
def base_label_oracle(frame):
    # Independent parent-derived exact masks of two separate controls.
    with Image.open(frame) as source:
        check(source.size==(640,400),'wrong base viewport')
        im=source.convert('RGB')
        for label,(rect,expected) in BASE_LABELS.items():
            digest=sha(bytes(int(pixel in BASE_INK) for pixel in im.crop(rect).getdata()))
            check(digest==expected,f'Base label mask refused {label} {digest}')
    return True

def research_pixel_oracle(frame):
    # Measured actual stock base screen (runner 51985112321 artifact 17926159562).
    # Fail closed: exact viewport, exact RGB crop at fixed control location.
    with Image.open(frame) as source:
        check(source.size==(640,400),'wrong research viewport')
        digest=sha(source.convert('RGB').crop(RESEARCH_RECT).tobytes())
    check(digest==RESEARCH_RGB_SHA,f'Research pixel oracle refused {digest}')
    base_label_oracle(frame)
    return digest

GEO_INK={(248,240,212),(232,224,196)}
CONTACT_TITLE_RECT=(56,106,470,134)
CONTACT_2_SHA='06bce95aecbe2838560b46be053defa98af15aadc2b5406f7bceb27e6dca3878'
def contact2_modal(frame,small):
    # Actual run 52005080014 artifact 17933612849, stock UfoDetectedState.
    # An exact mask binds the observed CONTACT-2 title; it contains one
    # foreground-colored pixel from the transparent map behind the native text.
    # All four independent actual stock-font labels must be exact as well.
    with Image.open(frame) as source:
        if source.size!=(640,400):return False
        im=source.convert('RGB')
        digest=sha(bytes(int(c in GEO_INK) for c in im.crop(CONTACT_TITLE_RECT).getdata()))
        if digest!=CONTACT_2_SHA:return False
        for label,rect in [('Detected',(56,138,256,156)),('INTERCEPT',(56,236,456,260)),('CENTER ON CONTACT-TIME=5 Secs',(56,268,456,292)),('CANCEL',(56,300,456,324))]:
            try:
                if not font_match(im,rect,small,label,GEO_INK):return False
            except ValueError:return False
    return True

def signal_anomaly_modal(frame,small,big):
    # Actual run 52005626008 artifact 17934785881, stock MissionDetectedState.
    # The title and each of the three action rows must match separate exact
    # stock-font masks in their native 2x rectangles before Cancel is allowed.
    checks=(
        ("SIGNAL ANOMALY DETECTED",(10,96,502,160),big),
        ("INTERCEPT",(56,260,456,292),small),
        ("CENTER ON SITE-TIME=5 Secs",(56,300,456,332),small),
        ("CANCEL",(56,340,456,372),small),
    )
    try:
        with Image.open(frame) as source:
            if source.size!=(640,400):return False
            image=source.convert('RGB')
            return all(font_match(image,rect,font,label,BASE_INK)
                       for label,rect,font in checks)
    except (OSError,ValueError):
        return False

RESEARCH_INK={(168,188,80),(128,152,56)}
def research_completed_modal(frame,small,big,topic=SHELL):
    # Actual run 52018000797 artifact 17938813652. Exact title, project, and
    # both distinct stock-font buttons must match before dismissing with OK.
    checks=(
        ("Research completed",(158,140,488,172),big,RESEARCH_INK),
        (LABELS[topic],(90,192,550,224),big,RESEARCH_INK),
        ("OK",(128,292,288,324),small,BASE_INK),
        ("View reports",(352,292,512,324),small,BASE_INK),
    )
    try:
        with Image.open(frame) as source:
            if source.size!=(640,400):return False
            image=source.convert('RGB')
            return all(font_match(image,rect,font,label,ink)
                       for label,rect,font,ink in checks)
    except (OSError,ValueError):
        return False

def research_available_modal(frame,small,big):
    # Actual run 52019295748 artifact 17939008279, after native shell
    # completion. Both offers must be observed; this test deliberately
    # dismisses with OK, not Allocate research or a passive-route selection.
    checks=(
        ("Research now available",(132,38,510,70),big,RESEARCH_INK),
        ("Examine relay sample",(144,96,500,130),big,RESEARCH_INK),
        ("Passive signal survey",(144,130,500,164),big,RESEARCH_INK),
        ("OK",(160,298,480,328),small,BASE_INK),
        ("Allocate research",(160,330,480,360),small,BASE_INK),
    )
    try:
        with Image.open(frame) as source:
            if source.size!=(640,400):return False
            image=source.convert('RGB')
            return all(font_match(image,rect,font,label,ink)
                       for label,rect,font,ink in checks)
    except (OSError,ValueError):
        return False

def field_available_modal(frame,small,big):
    # Source-derived expected single newly available topic: RELAY requires
    # EVIDENCE. Not a prior observed frame; refuse extra offers or changed
    # geometry/labels rather than assume the screen is equivalent.
    checks=(
        ("Research now available",(132,38,510,70),big,RESEARCH_INK),
        (LABELS[RELAY],(90,96,550,166),big,RESEARCH_INK),
        ("OK",(160,298,480,328),small,BASE_INK),
        ("Allocate research",(160,330,480,360),small,BASE_INK),
    )
    try:
        with Image.open(frame) as source:
            if source.size!=(640,400):return False
            image=source.convert('RGB')
            return all(font_match(image,rect,font,label,ink)
                       for label,rect,font,ink in checks)
    except (OSError,ValueError):
        return False

def relay_available_modal(frame,small,big):
    # Source-derived expected two newly available watch choices. Never
    # click Allocate research; leave both branches unselected.
    checks=(
        ("Research now available",(132,38,510,70),big,RESEARCH_INK),
        ("Clinic watch",(100,96,540,130),big,RESEARCH_INK),
        ("Ridge watch",(100,130,540,164),big,RESEARCH_INK),
        ("OK",(160,298,480,328),small,BASE_INK),
        ("Allocate research",(160,330,480,360),small,BASE_INK),
    )
    try:
        with Image.open(frame) as source:
            if source.size!=(640,400):return False
            image=source.convert('RGB')
            return all(font_match(image,rect,font,label,ink)
                       for label,rect,font,ink in checks)
    except (OSError,ValueError):
        return False

def checkpoint_map_oracle(frame,reference):
    # Compare only static non-clock map chrome from the immediately preceding
    # native load of this exact checkpoint. The center globe can rotate; these
    # strips and the left rail do not. Centered modal states alter the left rail.
    stable=((0,0,64,400),(0,0,514,20),(0,380,514,400),(514,0,640,140))
    try:
        with Image.open(frame) as source,Image.open(reference) as baseline:
            if source.size!=(640,400) or baseline.size!=(640,400):return False
            image=source.convert('RGB');known=baseline.convert('RGB')
            return all(image.crop(rect).tobytes()==known.crop(rect).tobytes()
                       for rect in stable)
    except (OSError,ValueError):
        return False
def normalize(text): return ' '.join(re.findall(r'[A-Z0-9]+',text.upper()))
class Driver:
    def __init__(self,args,label,seed):
        self.args=args; self.profile=args.out/label; self.profile.mkdir(); self.evidence=self.profile/'evidence';self.evidence.mkdir()
        with ZipFile(args.game) as z:
            # Archive already hash-admitted; still reject unsafe extraction.
            for n in z.namelist(): check(not n.startswith('/') and '..' not in Path(n).parts,'unsafe ZIP member')
            z.extractall(self.profile)
        for folder in ('common','standard'): shutil.copytree(args.engine_data/folder,self.profile/'data'/folder)
        (self.profile/'config').mkdir();(self.profile/'config/options.cfg').write_text('options:\n  fullscreen: false\n  playIntro: false\n  autosave: false\n  language: en-US\n  musicVolume: 0\n  soundVolume: 0\n  customInitialBase: false\nmods:\n  - id: signal-frontier\n    active: true\n')
        self.saves=self.profile/'user/signal-frontier';self.saves.mkdir(exist_ok=True)
        self.seed=self.saves/'native-input.sav';self.seed.write_bytes(seed);self.seed_bytes=seed
        self.quick=self.saves/'_quick_.asav';self.log=self.profile/'user/openxcom.log';check(not self.quick.exists() and not self.log.exists(),'profile not clean')
        self.console=(self.evidence/'console.txt').open('w');self.proc=sp.Popen([str(args.engine),'-data',str(self.profile/'data'),'-user',str(self.profile/'user'),'-config',str(self.profile/'config'),'-load',self.seed.name],cwd=self.profile,env=dict(os.environ,SDL_AUDIODRIVER='dummy'),stdout=self.console,stderr=sp.STDOUT)
        self.counter=0;self.brief_seen=False
        fontdir=args.engine_data/'common/Language'; self.font=read_font(fontdir);self.bigfont=read_font(fontdir,big=True)
    def health(self):
        check(self.proc.poll() is None,'stock process exited'); log=self.log.read_text(errors='replace') if self.log.exists() else ''
        check(not any(b in log for b in ('[FATAL]','[ERROR]')),'stock startup/runtime error')
        # The exact P0 candidate intentionally supplies an empty, no-op intro.
        # Keep the known warning only; reject other empty cutscenes.
        for line in log.splitlines():
            if 'cutscene definition empty' in line:
                check('[WARN]' in line and line.rstrip().endswith('cutscene definition empty: intro'),'unexpected cutscene warning')
        return log
    def wait(self,condition,seconds):
        deadline=time.monotonic()+seconds
        while time.monotonic()<deadline:
            self.health()
            if condition():return True
            time.sleep(.15)
        return False
    def start(self):
        check(self.wait(lambda:'OpenXcom started successfully!' in self.health(),24),'startup missing');check(self.wait(lambda:'Loading saved game passed as parameter' in self.health(),14),'native load request missing');time.sleep(2)
        self.key('1');return self.safe_snap('cold-input')
    def key(self,*keys):sp.run(['xdotool','key',*keys],check=True);time.sleep(.35)
    def click(self,x,y):
        check(0<=x<320 and 0<=y<200,'logical click outside viewport');sp.run(['xdotool','mousemove',str(2*x+1),str(2*y+1),'sleep','.12','mousedown','1','sleep','.1','mouseup','1'],check=True);time.sleep(.45)
    def frame(self,label):
        self.counter+=1;p=self.evidence/f'{self.counter:04}-{label}.png'
        # Park pointer in bottom-right non-control corner of strategic sidebar.
        # No click or key event; avoids software-cursor occlusion of native labels.
        sp.run(['xdotool','mousemove','639','399','sleep','.12'],check=True)
        sp.run(['scrot','-o',str(p)],check=True)
        with Image.open(p) as im:check(im.size==(640,400),'wrong viewport')
        self.health();return p
    def ocr(self,frame,rect=None,psm=6):
        with Image.open(frame) as source:
            im=source.convert('L');im=im.crop(tuple(v*2 for v in rect)) if rect else im
            im=ImageOps.autocontrast(im).resize((im.width*3,im.height*3),Image.Resampling.NEAREST)
            outputs=[]
            for variant in (im,ImageOps.invert(im)):
                p=sp.run(['tesseract','stdin','stdout','--psm',str(psm)],input=png_bytes(variant),capture_output=True,check=True)
                outputs.append(normalize(p.stdout.decode(errors='replace')))
        return outputs
    def require(self,label,rect=None,psm=6):
        frame=self.frame('guard'); texts=self.ocr(frame,rect,psm)
        check(any(normalize(label) in t for t in texts),f'UI oracle did not see {label!r} in {frame.name}: {texts}');return frame
    def snap(self,label,optional=False):
        check(not self.quick.exists(),'stale native save');self.key('F5')
        if not self.wait(lambda:self.quick.exists() and self.quick.stat().st_size>0,3):
            if optional:return None
            raise RuntimeError('missing native F5: '+label)
        time.sleep(.5);raw=self.quick.read_bytes();self.quick.unlink();p=self.evidence/(label+'.sav');check(not p.exists(),'duplicate receipt name');p.write_bytes(raw)
        check(self.seed.read_bytes()==self.seed_bytes,'input slot mutated');state=read_state(raw);print('NATIVE_STATE',label,json.dumps(state,sort_keys=True));return state,raw
    def dismiss_known(self):
        frame=self.frame('modal')
        if contact2_modal(frame,self.font):
            print('PASS_KNOWN_CONTACT_2_CANCEL',frame.name)
            self.click(128,156);return
        texts=self.ocr(frame)
        modals=(
            ('THE PATTERN','OK',(48,158,156,176),(102,167),(42,23,278,55)),
            ('THE SILENT RELAY','OK',(48,158,156,176),(102,167),(42,23,278,55)),
            ('RESEARCH COMPLETED','OK',(64,146,144,162),(104,154),(45,70,275,87)),
            ('RESEARCH NOW AVAILABLE','OK',(80,149,240,163),(160,156),(16,20,304,60)),
            ('SUPPLIES ARRIVING','OK',(16,166,158,182),(87,174),(5,18,315,35)),
            ('FIRST RELAY READY FOR RESURVEY','CANCEL',(28,170,228,186),(128,178),(5,48,251,80)),
            ('SECOND SIGNAL DETECTED','CANCEL',(28,170,228,186),(128,178),(5,48,251,80)),
            ('CURRENT RESEARCH','OK',(164,176,312,192),(238,184),(5,8,315,25)),
            ('NEW RESEARCH PROJECTS','OK',(164,146,267,162),(215,154),(53,38,267,54)),
        )
        for title,button,rect,pos,title_rect in modals:
            title_read=self.ocr(frame,title_rect,6)
            if any(title in t for t in title_read):
                labels=(button,'Cancel') if button=='CANCEL' else (button,)
                check(any(self.exact(frame,l,rect,required=False,ink=palette) for l in labels for palette in (BASE_INK,GEO_INK)),f'modal button {button!r} not confirmed: {frame.name}')
                if title=='THE PATTERN':self.brief_seen=True
                self.click(*pos);return
        raise RuntimeError(f'unknown popup, preserving screen and refusing click: {frame.name} {texts}')
    def safe_snap(self,label):
        for i in range(5):
            got=self.snap(f'{label}-{i}',optional=True)
            if got:return got
            self.dismiss_known();self.key('1')
        raise RuntimeError('no geoscape F5 after bounded known-popup dismissals')
    def exact(self,frame,label,rect,big=False,required=True,ink=BASE_INK):
        # All rects are stock source logical UI coordinates. Use exact original
        # font masks at 2x, not a fuzzy OCR label or default first row.
        with Image.open(frame) as source:
            try: found=font_match(source,tuple(2*v for v in rect),self.bigfont if big else self.font,label,ink)
            except ValueError: found=False
        if required: check(found,f'Exact stock font refused {label!r} in {frame.name}: {rect}')
        if found: print('PASS_STOCK_FONT_ORACLE',label,frame.name,rect)
        return found
    def current_research(self,frame):
        self.exact(frame,'CURRENT RESEARCH',(5,8,315,25),big=True)
        self.exact(frame,'New Project',(8,176,156,192))
        self.exact(frame,'OK',(164,176,312,192))
    def offer_list(self,frame):
        self.exact(frame,'NEW RESEARCH PROJECTS',(53,38,267,54))
        self.exact(frame,'OK',(164,146,267,162))
    def project(self,topic,prior,strict_map=False):
        label=LABELS[topic]
        if strict_map:
            frame=self.frame('base-entry-guard')
            check(checkpoint_map_oracle(frame,self.args.map_reference),'map entry guard refused')
        else:self.require('BASES',(257,12,320,23),7)
        self.click(284,17)
        frame=self.frame('research-button-pixels');digest=research_pixel_oracle(frame);print('PASS_RESEARCH_RGB_ORACLE',digest);self.click(251,129)
        frame=self.frame('current-research');self.current_research(frame);self.click(80,184)
        frame=self.frame('research-offers');self.offer_list(frame);matches=[]
        # Source list is 198x88 from (53,54), one centered 190px column,
        # exactly 8px stock small-font line pitch. Never guess or choose row 1.
        for y in range(54,142,8):
            if self.exact(frame,label,(53,y,243,y+8),required=False):matches.append(y+4)
        check(len(matches)==1,f'expected exactly one matching offer {label!r}; detected {matches}')
        self.click(153,matches[0]);frame=self.frame('research-allocation')
        self.exact(frame,label,(61,40,271,57),big=True)
        self.exact(frame,'Start project',(169,145,259,161))
        self.exact(frame,'Increase',(85,100,195,117),big=True)
        self.exact(frame,'Scientists Allocated>0',(61,80,271,97),big=True)
        for _ in range(4):self.click(201,107)
        frame=self.frame('research-staffed');self.exact(frame,label,(61,40,271,57),big=True);self.exact(frame,'Start project',(169,145,259,161))
        self.exact(frame,'Scientists Allocated>4',(61,80,271,97),big=True)
        self.click(215,153)
        frame=self.frame('research-list-return');self.offer_list(frame);self.click(215,154)
        frame=self.frame('current-research-return');self.current_research(frame);self.click(238,184)
        frame=self.frame('base-return-pixels');base_label_oracle(frame);print('PASS_BASE_RETURN_MASKS');self.click(251,194)
        if strict_map:
            frame=self.frame('staffed-map-return')
            check(checkpoint_map_oracle(frame,self.args.map_reference),'map return guard refused')
            state,_=self.snap('staffed-'+topic)
        else:state,_=self.safe_snap('staffed-'+topic)
        assert_project(state,topic,prior);return state
    def advance(self,prior,topic=None):
        # Research needs daily ticks. One explicitly bounded pulse at 1-day
        # mode; site detection after RELAY uses 30-minute mode to avoid expiry.
        for i in range(1,33 if topic else 65):
            speed='6' if topic else '4';sp.run(['xdotool','key',speed,'sleep','.14','key','1'],check=True);time.sleep(.35)
            state,raw=self.safe_snap((topic or 'followup')+'-advance-'+str(i));assert_route(state,prior)
            elapsed=(dt.datetime.fromisoformat(state['time'])-dt.datetime.fromisoformat(prior['time'])).total_seconds()
            check(0<=elapsed<= (3*86400 if topic else 6*3600),'observer gap too large; stop')
            if topic and topic in state['discovered']:
                assert_complete(state,topic,prior);return state,raw
            prior=state
            if not topic and followups_ready(state):return state,raw
        raise RuntimeError('bounded time advance exhausted')
    def close(self):
        if self.proc.poll() is None:
            self.proc.terminate()
            try:self.proc.wait(timeout=3)
            except sp.TimeoutExpired:self.proc.kill();self.proc.wait()
        if self.log.exists():shutil.copyfile(self.log,self.evidence/'openxcom.log')
        self.console.close()

def resume_signal_cancel(args,initial,before):
    checkpoint=args.checkpoint.read_bytes()
    check(sha(checkpoint)==args.checkpoint_sha,'checkpoint digest mismatch')
    receipt=json.loads(args.checkpoint_receipt.read_text())
    check(receipt.get('status')=='NATIVE_VICTORY'
          and receipt.get('deployment')==OPENING
          and receipt.get('post_victory_sha256')==args.seed_sha
          and receipt.get('pre_battle_sha256')==args.pre_battle_sha,
          'checkpoint parent victory receipt is not bound to the admitted seed')
    prior=read_state(checkpoint)
    assert_route(prior,initial);assert_project(prior,SHELL,initial)
    check(prior['sample']==3 and prior['shells']==5 and prior['soldiers']==3
          and prior['scientists']==0,
          'checkpoint is not the exact staffed P0 research start')
    d=Driver(args,'signal-anomaly-cancel',checkpoint)
    try:
        check(d.wait(lambda:'OpenXcom started successfully!' in d.health(),24),
              'startup missing')
        check(d.wait(lambda:'Loading saved game passed as parameter' in d.health(),14),
              'native checkpoint load request missing')
        time.sleep(2)
        frame=d.frame('checkpoint-loaded')
        cancelled=False
        if signal_anomaly_modal(frame,d.font,d.bigfont):
            cancelled=True
        elif contact2_modal(frame,d.font):
            d.click(128,156)
            frame=d.frame('after-contact-cancel')
            cancelled=signal_anomaly_modal(frame,d.font,d.bigfont)
        if not cancelled:
            check(checkpoint_map_oracle(frame,args.map_reference),
                  'initial loaded screen is not the admitted globe-map checkpoint')
            d.key('6')
            deadline=time.monotonic()+120
            while time.monotonic()<deadline:
                frame=d.frame('wait-for-signal-anomaly')
                if signal_anomaly_modal(frame,d.font,d.bigfont):
                    cancelled=True;break
                if contact2_modal(frame,d.font):
                    d.click(128,156)
                    frame=d.frame('after-contact-cancel')
                    continue
                check(checkpoint_map_oracle(frame,args.map_reference),
                      f'unrecognized native screen; refusing further input: {frame.name}')
                time.sleep(.25)
        check(cancelled,'bounded native wait ended before the exact signal-anomaly modal')
        print('PASS_SIGNAL_ANOMALY_MODAL_STOCK_FONT_GUARDS',frame.name)
        d.click(128,178)
        time.sleep(.5)
        frame=d.frame('after-signal-cancel')
        check(research_completed_modal(frame,d.font,d.bigfont),
              f'unrecognized screen after anomaly Cancel; refusing further input: {frame.name}')
        print('PASS_RESEARCH_COMPLETED_MODAL_STOCK_FONT_GUARDS',frame.name)
        d.click(104,154)  # guarded OK only; View reports is never clicked
        frame=d.frame('after-research-completed-ok')
        check(research_available_modal(frame,d.font,d.bigfont),
              f'unrecognized screen after research OK; refusing further input: {frame.name}')
        print('PASS_RESEARCH_AVAILABLE_EXACT_SAMPLE_AND_PASSIVE_OFFERS_GUARDS',frame.name)
        d.click(160,156)  # guarded OK only, not Allocate research
        frame=d.frame('after-research-available-ok')
        check(checkpoint_map_oracle(frame,args.map_reference),
              f'screen after guarded research OK is unseen; refusing save/reload: {frame.name}')
        after,raw=d.snap('research-complete-save')
        assert_complete(after,SHELL,prior)
        check(after['sample']==prior['sample'] and after['shells']==prior['shells']
              and after['missionStats']==prior['missionStats'],
              'completion changed the admitted sample or opening result')
        cold=Driver(args,'cold-reopen-completed',raw)
        try:
            check(cold.wait(lambda:'OpenXcom started successfully!' in cold.health(),24),
                  'cold-reload startup missing')
            check(cold.wait(lambda:'Loading saved game passed as parameter' in cold.health(),14),
                  'cold-reload native save request missing')
            time.sleep(2)
            cold_frame=cold.frame('cold-reload-loaded')
            check(checkpoint_map_oracle(cold_frame,args.map_reference),
                  f'cold-reload screen is unseen; refusing persistence claim: {cold_frame.name}')
            recalled,reloaded=cold.snap('cold-reload-completed-save')
            assert_complete(recalled,SHELL,prior)
            check(recalled['discovered']==after['discovered']
                  and recalled['projects']==after['projects']
                  and recalled['sample']==after['sample'] and recalled['shells']==after['shells'],
                  'cold reload changed completion/readback fields')
        finally:cold.close()
        result={'status':'NATIVE_RESEARCH_COMPLETE_COLD_RELOAD_PASS',
                'input_checkpoint_sha256':args.checkpoint_sha,
                'completion_save_sha256':sha(raw),'cold_reload_save_sha256':sha(reloaded),
                'input_project':prior['projects'][SHELL],
                'output_discovered':after['discovered'],'output_projects':after['projects'],
                'parent_victory_run':receipt['run_url']}
        (args.out/'checkpoint-cancel-result.json').write_text(json.dumps(result,indent=2))
        print('PASS_NATIVE_RESEARCH_COMPLETION_COLD_RELOAD',json.dumps(result,sort_keys=True))
    finally:d.close()

def validate_field_seed(initial,staffed,prior,receipt,checkpoint_sha,field_sha):
    # All inputs are exact native save byte readbacks, never reconstructed.
    assert_route(staffed,initial);assert_project(staffed,SHELL,initial)
    assert_complete(prior,SHELL,staffed)
    check(receipt.get('status')=='NATIVE_RESEARCH_COMPLETE_COLD_RELOAD_PASS'
          and receipt.get('input_checkpoint_sha256')==checkpoint_sha
          and receipt.get('cold_reload_save_sha256')==field_sha
          and receipt.get('output_discovered')==[SHELL]
          and receipt.get('output_projects')=={}
          and receipt.get('parent_victory_run')=='https://github.com/SemperSupra/oxce-mods/actions/runs/51984451756',
          'native shell completion receipt not bound to exact cold input lineage')
    check(prior['sha']==field_sha and staffed['sha']==checkpoint_sha,
          'native checkpoint byte identities do not match')
    check(prior['discovered']==[SHELL] and not prior['projects']
          and prior['scientists']==4 and prior['sample']==3
          and prior['shells']==5 and prior['soldiers']==3 and count_event(prior)==0,
          'cold shell input not at exact expected progression gate')

def read_loaded_map(d):
    check(d.wait(lambda:'OpenXcom started successfully!' in d.health(),24),'startup missing')
    check(d.wait(lambda:'Loading saved game passed as parameter' in d.health(),14),
          'native checkpoint load request missing')
    time.sleep(2)
    frame=d.frame('checkpoint-loaded')
    check(checkpoint_map_oracle(frame,d.args.map_reference),
          f'loaded checkpoint is not the known globe-map screen: {frame.name}')
    return frame

def field_pause_and_dismiss(d):
    # Bounded map pulse; never issue a popup action unless exact matching
    # labels in disjoint native rectangles affirm both identity and button.
    d.key('6')
    for _ in range(8):
        frame=d.frame('field-pulse-screen')
        if checkpoint_map_oracle(frame,d.args.map_reference):
            d.key('1')
            frame=d.frame('field-after-slow')
            if checkpoint_map_oracle(frame,d.args.map_reference):return
        if contact2_modal(frame,d.font):
            print('PASS_FIELD_KNOWN_CONTACT_2_CANCEL',frame.name)
            d.click(128,156);continue
        if signal_anomaly_modal(frame,d.font,d.bigfont):
            print('PASS_FIELD_SIGNAL_ANOMALY_CANCEL',frame.name)
            d.click(128,178);continue
        if research_completed_modal(frame,d.font,d.bigfont,EVIDENCE):
            print('PASS_FIELD_RESEARCH_COMPLETED_GUARDS',frame.name)
            d.click(104,154);continue
        if field_available_modal(frame,d.font,d.bigfont):
            print('PASS_FIELD_RESEARCH_AVAILABLE_SIGNAL_INVESTIGATION_GUARDS',frame.name)
            d.click(160,156);continue
        raise RuntimeError(f'unrecognized field progression screen; refusing input: {frame.name}')
    raise RuntimeError('bounded field modal dismissals exhausted')

def resume_field(args,initial,before):
    checkpoint=args.checkpoint.read_bytes()
    check(sha(checkpoint)==args.checkpoint_sha,'staffed checkpoint digest mismatch')
    lineage=json.loads(args.checkpoint_receipt.read_text())
    check(lineage.get('status')=='NATIVE_VICTORY'
          and lineage.get('deployment')==OPENING
          and lineage.get('post_victory_sha256')==args.seed_sha
          and lineage.get('pre_battle_sha256')==args.pre_battle_sha,
          'staffed checkpoint has no admitted opening victory lineage')
    field=args.field_seed.read_bytes()
    check(sha(field)==args.field_sha,'field input digest mismatch')
    raw_receipt=args.field_receipt.read_bytes()
    check(sha(raw_receipt)==args.field_receipt_sha,'field receipt digest mismatch')
    prior=read_state(field);staffed=read_state(checkpoint)
    validate_field_seed(initial,staffed,prior,json.loads(raw_receipt),args.checkpoint_sha,args.field_sha)
    d=Driver(args,'field-evidence',field)
    try:
        read_loaded_map(d)
        state,raw=d.snap('field-cold-input')
        assert_route(state,prior)
        check(state['discovered']==prior['discovered'] and state['sample']==prior['sample']
              and state['scientists']==4 and not state['projects'],'cold field input drift')
        started=d.project(EVIDENCE,state,strict_map=True)
        check(started['sample']==3 and started['shells']==5
              and started['scientists']==0 and started['discovered']==[SHELL],
              'field allocation did not preserve actual recovered sample or exact route')
        current=started
        for i in range(1,33):
            field_pause_and_dismiss(d)
            next_state,final_raw=d.snap('field-evidence-advance-'+str(i))
            assert_route(next_state,current)
            elapsed=(dt.datetime.fromisoformat(next_state['time'])-dt.datetime.fromisoformat(current['time'])).total_seconds()
            check(0<=elapsed<=3*86400,'field observer advanced beyond three-day gap')
            check(next_state['sample']==3 and next_state['shells']==5 and next_state['soldiers']==3,
                  'field route unexpectedly changed recovered inventory or surviving personnel')
            if EVIDENCE in next_state['discovered']:
                assert_complete(next_state,EVIDENCE,current)
                check(set(next_state['discovered'])=={SHELL,EVIDENCE} and not next_state['projects'],
                      'field completion advanced unrelated research')
                after=next_state;break
            assert_project(next_state,EVIDENCE,current)
            current=next_state
        else:raise RuntimeError('bounded field research time advance exhausted')
    finally:d.close()
    cold=Driver(args,'field-cold-reopen',final_raw)
    try:
        read_loaded_map(cold)
        recalled,reloaded=cold.snap('field-cold-reload-save')
        assert_complete(recalled,EVIDENCE,after)
        check(recalled['discovered']==after['discovered']
              and recalled['projects']==after['projects']
              and recalled['sample']==after['sample']
              and recalled['shells']==after['shells']
              and recalled['soldiers']==after['soldiers'],
              'cold field reload changed completion/readback fields')
    finally:cold.close()
    result={'status':'NATIVE_FIELD_EVIDENCE_COMPLETE_COLD_RELOAD_PASS',
            'field_input_sha256':args.field_sha,
            'completion_save_sha256':sha(final_raw),
            'cold_reload_save_sha256':sha(reloaded),
            'output_discovered':recalled['discovered'],'output_projects':recalled['projects'],
            'sample':recalled['sample'],'scientists':recalled['scientists'],
            'parent_shell_completion_run':'https://github.com/SemperSupra/oxce-mods/actions/runs/52027167080'}
    (args.out/'field-result.json').write_text(json.dumps(result,indent=2))
    print('PASS_NATIVE_FIELD_EVIDENCE_COMPLETION_COLD_RELOAD',json.dumps(result,sort_keys=True))

def validate_field_partial(prior,cold_input,staffed,complete):
    # The prior run deliberately refused the timed gate; independently
    # preserve the actual native completed save as a cold-persistence target.
    assert_route(cold_input,prior)
    check(cold_input['discovered']==[SHELL] and not cold_input['projects']
          and cold_input['scientists']==4 and cold_input['sample']==prior['sample'],
          'partial run cold input changed the shell state')
    assert_project(staffed,EVIDENCE,cold_input)
    assert_complete(complete,EVIDENCE,staffed)
    check(set(complete['discovered'])=={SHELL,EVIDENCE} and not complete['projects'],
          'partial completion contains unexpected research')
    for state in (cold_input,staffed,complete):
        check(state['sample']==3 and state['shells']==5 and state['soldiers']==3,
              'partial field progression changed inventory or soldiers')
    elapsed=(dt.datetime.fromisoformat(complete['time'])-dt.datetime.fromisoformat(staffed['time'])).total_seconds()
    check(elapsed==345255 and elapsed>3*86400,
          'partial completion is not the exact known failed observation-bound interval')
    check(len(staffed['sites'])==1 and staffed['sites'][0]['type']=='STR_SF_SIGNAL_PATROL'
          and staffed['sites'][0]['id']==2 and not complete['sites'],
          'incidental site expiry evidence differs')
    return elapsed

def resume_field_persistence(args,initial,before):
    checkpoint=args.checkpoint.read_bytes()
    check(sha(checkpoint)==args.checkpoint_sha,'staffed shell checkpoint digest mismatch')
    lineage=json.loads(args.checkpoint_receipt.read_text())
    check(lineage.get('status')=='NATIVE_VICTORY'
          and lineage.get('deployment')==OPENING
          and lineage.get('post_victory_sha256')==args.seed_sha
          and lineage.get('pre_battle_sha256')==args.pre_battle_sha,
          'staffed shell checkpoint missing admitted opening victory lineage')
    field=args.field_seed.read_bytes()
    raw_receipt=args.field_receipt.read_bytes()
    check(sha(field)==args.field_sha and sha(raw_receipt)==args.field_receipt_sha,
          'qualified shell cold seed or receipt digest mismatch')
    prior=read_state(field);staffed_shell=read_state(checkpoint)
    validate_field_seed(initial,staffed_shell,prior,json.loads(raw_receipt),args.checkpoint_sha,args.field_sha)
    raw=[]
    for path,expected in ((args.field_partial_input,args.field_partial_input_sha),
                          (args.field_partial_staffed,args.field_partial_staffed_sha),
                          (args.field_partial_complete,args.field_partial_complete_sha)):
        check(path is not None and expected,'missing exact field partial native save binding')
        data=path.read_bytes();check(sha(data)==expected,'field partial native save digest mismatch')
        raw.append(data)
    cold_input,staffed,complete=map(read_state,raw)
    elapsed=validate_field_partial(prior,cold_input,staffed,complete)
    cold=Driver(args,'field-partial-cold-reopen',raw[-1])
    try:
        read_loaded_map(cold)
        recalled,reloaded=cold.snap('field-cold-persistence-save')
        assert_complete(recalled,EVIDENCE,complete)
        check(recalled['discovered']==complete['discovered']
              and recalled['projects']==complete['projects']
              and recalled['scientists']==complete['scientists']==4
              and recalled['sample']==complete['sample']==3
              and recalled['shells']==complete['shells']==5
              and recalled['soldiers']==complete['soldiers']==3
              and recalled['sites']==complete['sites']==[],
              'cold field partial reload changed completion/readback fields')
        elapsed_cold=(dt.datetime.fromisoformat(recalled['time'])-dt.datetime.fromisoformat(complete['time'])).total_seconds()
        check(0<=elapsed_cold<=300,'cold persistence observation advanced too far')
    finally:cold.close()
    result={'status':'NATIVE_FIELD_COMPLETED_SAVE_COLD_PERSISTENCE_PASS',
            'field_shell_cold_sha256':args.field_sha,
            'field_staffed_sha256':args.field_partial_staffed_sha,
            'completion_save_sha256':args.field_partial_complete_sha,
            'cold_reload_save_sha256':sha(reloaded),
            'output_discovered':recalled['discovered'],'output_projects':recalled['projects'],
            'sample':recalled['sample'],'scientists':recalled['scientists'],
            'timed_gate':'FAIL_OBSERVER_GAP_NOT_WAIVED','prior_elapsed_seconds':elapsed,
            'incidental_site_expired':2,'cold_elapsed_seconds':elapsed_cold,
            'parent_field_run':'https://github.com/SemperSupra/oxce-mods/actions/runs/52027780254'}
    (args.out/'field-persistence-result.json').write_text(json.dumps(result,indent=2))
    print('PASS_NATIVE_FIELD_COMPLETED_SAVE_COLD_PERSISTENCE',json.dumps(result,sort_keys=True))

def validate_relay_seed(complete,prior,receipt,relay_sha):
    assert_complete(prior,EVIDENCE,complete)
    check(receipt.get('status')=='NATIVE_FIELD_COMPLETED_SAVE_COLD_PERSISTENCE_PASS'
          and receipt.get('completion_save_sha256')==complete['sha']
          and receipt.get('cold_reload_save_sha256')==relay_sha
          and receipt.get('parent_field_run')=='https://github.com/SemperSupra/oxce-mods/actions/runs/52027780254'
          and receipt.get('timed_gate')=='FAIL_OBSERVER_GAP_NOT_WAIVED'
          and receipt.get('prior_elapsed_seconds')==345255
          and receipt.get('incidental_site_expired')==2,
          'native field cold receipt not bound to known partial/timing result')
    check(prior['sha']==relay_sha and set(prior['discovered'])=={SHELL,EVIDENCE}
          and not prior['projects'] and prior['scientists']==4
          and prior['sample']==3 and prior['shells']==5 and prior['soldiers']==3
          and prior['sites']==[] and count_event(prior)==0,
          'cold field input is not the exact relay research gate')

def relay_paced_pulse(d):
    # 1-hour rather than 1-day native speed; stop immediately on modal.
    # Per-save elapsed <=24h is an independent hard gate; no gap waiver.
    sp.run(['xdotool','key','5'],check=True);time.sleep(.12)
    settled=0
    for _ in range(16):
        frame=d.frame('relay-pulse-screen')
        if checkpoint_map_oracle(frame,d.args.map_reference):
            d.key('1')
            frame=d.frame('relay-after-slow')
            if checkpoint_map_oracle(frame,d.args.map_reference):return
        if contact2_modal(frame,d.font):
            print('PASS_RELAY_KNOWN_CONTACT_2_CANCEL',frame.name)
            d.click(128,156);settled=0;continue
        if signal_anomaly_modal(frame,d.font,d.bigfont):
            print('PASS_RELAY_SIGNAL_ANOMALY_CANCEL',frame.name)
            d.click(128,178);settled=0;continue
        if research_completed_modal(frame,d.font,d.bigfont,RELAY):
            print('PASS_RELAY_RESEARCH_COMPLETED_GUARDS',frame.name)
            d.click(104,154);settled=0;continue
        if relay_available_modal(frame,d.font,d.bigfont):
            print('PASS_RELAY_AVAILABLE_WATCHES_GUARDS',frame.name)
            d.click(160,156);settled=0;continue
        # Stock POPUP_BOTH can initially render an empty window; permit a
        # bounded passive screen-settling interval only, never click or send
        # a key on an unidentified frame. Unknown final dialogs still refuse.
        settled+=1
        if settled<=6:
            print('PASSIVE_RELAY_POPUP_SETTLE_NO_INPUT',frame.name)
            time.sleep(.2);continue
        # Chapter II and first/second-site notifications require actual
        # captured evidence for their exact distinct controls.
        raise RuntimeError(f'unrecognized relay campaign screen after passive settling; refusing input: {frame.name}')
    raise RuntimeError('bounded relay modal dismissals exhausted')

def validate_relay_partial(prior,folder,expected_sha):
    # All 34 native saves are independently parsed and checked, with exact
    # last save hash and known route. No synthesized replay state.
    folder=Path(folder)
    cold=read_state((folder/'relay-cold-input.sav').read_bytes())
    staffed=read_state((folder/'staffed-STR_SF_RELAY_RESEARCH.sav').read_bytes())
    check(cold['sha']=='42404e6bc6087a5a676eada385053000a17b074aaf7d6816ea69ee7ed1b422bc'
          and staffed['sha']=='56b1bd91e4fe155a183457b7ce1cf09b591a91db700d68789097d38e9e960ba8',
          'relay partial input or staffed digest mismatch')
    assert_route(cold,prior);assert_project(staffed,RELAY,cold)
    check(cold['discovered']==prior['discovered'] and not cold['projects']
          and cold['scientists']==4 and staffed['scientists']==0
          and staffed['projects'][RELAY]['cost']==19,'relay partial start state changed')
    current=staffed;max_gap=0
    for i in range(1,35):
        raw=(folder/f'relay-research-advance-{i}.sav').read_bytes()
        state=read_state(raw);assert_project(state,RELAY,current)
        elapsed=(dt.datetime.fromisoformat(state['time'])-dt.datetime.fromisoformat(current['time'])).total_seconds()
        check(0<=elapsed<=86400,'prior paced relay snapshot exceeded one-day bound')
        max_gap=max(max_gap,elapsed)
        check(state['sample']==3 and state['shells']==5 and state['soldiers']==3
              and state['scientists']==0 and state['sites']==[]
              and count_event(state)==0 and state['projects'][RELAY]['cost']==19
              and state['projects'][RELAY]['spent']>=current['projects'][RELAY]['spent'],
              'prior paced relay snapshot lost exact route/resources or progress')
        current=state
    check(current['sha']==expected_sha and current['projects'][RELAY]['spent']==16
          and current['time']=='2580-01-13T23:52:40' and max_gap==14480,
          'last paced relay save or interval trace differs')
    return current,raw,max_gap

def resume_relay(args,initial,before):
    # Repeat exact lineage reads, not earlier gameplay, and use only already
    # emitted native save bytes from each owning run.
    checkpoint=args.checkpoint.read_bytes()
    check(sha(checkpoint)==args.checkpoint_sha,'staffed shell checkpoint digest mismatch')
    lineage=json.loads(args.checkpoint_receipt.read_text())
    check(lineage.get('status')=='NATIVE_VICTORY'
          and lineage.get('deployment')==OPENING
          and lineage.get('post_victory_sha256')==args.seed_sha
          and lineage.get('pre_battle_sha256')==args.pre_battle_sha,
          'staffed shell checkpoint missing admitted opening victory lineage')
    field=args.field_seed.read_bytes();raw_receipt=args.field_receipt.read_bytes()
    check(sha(field)==args.field_sha and sha(raw_receipt)==args.field_receipt_sha,
          'qualified shell cold seed or receipt digest mismatch')
    shell=read_state(field);staffed_shell=read_state(checkpoint)
    validate_field_seed(initial,staffed_shell,shell,json.loads(raw_receipt),args.checkpoint_sha,args.field_sha)
    raw=[]
    for path,expected in ((args.field_partial_input,args.field_partial_input_sha),
                          (args.field_partial_staffed,args.field_partial_staffed_sha),
                          (args.field_partial_complete,args.field_partial_complete_sha)):
        check(path is not None and expected,'missing exact field partial native save binding')
        data=path.read_bytes();check(sha(data)==expected,'field partial native save digest mismatch')
        raw.append(data)
    validate_field_partial(shell,*map(read_state,raw))
    relay=args.relay_seed.read_bytes();relay_receipt=args.relay_receipt.read_bytes()
    check(sha(relay)==args.relay_sha and sha(relay_receipt)==args.relay_receipt_sha,
          'exact native relay seed or receipt digest mismatch')
    prior=read_state(relay)
    validate_relay_seed(read_state(raw[-1]),prior,json.loads(relay_receipt),args.relay_sha)
    max_gap=0
    if args.relay_partial_dir is not None:
        check(args.relay_partial_sha,'missing exact latest native relay partial digest')
        prior,relay,max_gap=validate_relay_partial(prior,args.relay_partial_dir,args.relay_partial_sha)
    d=Driver(args,'relay-research',relay)
    try:
        read_loaded_map(d)
        state,raw=d.snap('relay-cold-input')
        assert_route(state,prior)
        if args.relay_partial_dir is not None:
            assert_project(state,RELAY,prior)
            check(state['projects']==prior['projects'] and state['sample']==3
                  and state['scientists']==0,'cold partial relay project drift')
            elapsed=(dt.datetime.fromisoformat(state['time'])-dt.datetime.fromisoformat(prior['time'])).total_seconds()
            check(0<=elapsed<=300,'cold partial relay input time gap too large')
            started=state
        else:
            check(state['discovered']==prior['discovered'] and state['sample']==3
                  and state['scientists']==4 and not state['projects'],'relay cold input drift')
            started=d.project(RELAY,state,strict_map=True)
        check(started['sample']==3 and started['shells']==5 and started['soldiers']==3
              and started['scientists']==0 and set(started['discovered'])=={SHELL,EVIDENCE},
              'relay project did not preserve actual recovered sample and exact route')
        current=started
        for i in range(1,73):
            relay_paced_pulse(d)
            next_state,final_raw=d.snap('relay-research-advance-'+str(i))
            assert_route(next_state,current)
            elapsed=(dt.datetime.fromisoformat(next_state['time'])-dt.datetime.fromisoformat(current['time'])).total_seconds()
            check(0<=elapsed<=86400,'relay observer advanced beyond one-day gap')
            max_gap=max(max_gap,elapsed)
            check(next_state['sample']==3 and next_state['shells']==5 and next_state['soldiers']==3,
                  'relay route unexpectedly changed recovered inventory or surviving personnel')
            if RELAY in next_state['discovered']:
                assert_complete(next_state,RELAY,current)
                check(set(next_state['discovered'])==set(ORDER) and not next_state['projects'],
                      'relay completion advanced unrelated research')
                after=next_state;break
            assert_project(next_state,RELAY,current)
            current=next_state
        else:raise RuntimeError('bounded relay research time advance exhausted')
    finally:d.close()
    cold=Driver(args,'relay-cold-reopen',final_raw)
    try:
        read_loaded_map(cold)
        recalled,reloaded=cold.snap('relay-cold-reload-save')
        assert_complete(recalled,RELAY,after)
        check(recalled['discovered']==after['discovered']
              and recalled['projects']==after['projects']
              and recalled['sample']==after['sample']
              and recalled['shells']==after['shells']
              and recalled['soldiers']==after['soldiers'],
              'cold relay reload changed completion/readback fields')
    finally:cold.close()
    result={'status':'NATIVE_RELAY_RESEARCH_COMPLETE_COLD_RELOAD_PASS',
            'relay_input_sha256':args.relay_sha,
            'completion_save_sha256':sha(final_raw),
            'cold_reload_save_sha256':sha(reloaded),
            'output_discovered':recalled['discovered'],'output_projects':recalled['projects'],
            'max_observed_gap_seconds':max_gap,'field_timed_gate':'FAIL_OBSERVER_GAP_NOT_WAIVED',
            'brief_event_count':count_event(recalled),'followups_ready':followups_ready(recalled),
            'brief_visually_observed':False,
            'parent_field_persistence_run':'https://github.com/SemperSupra/oxce-mods/actions/runs/52028220096'}
    (args.out/'relay-result.json').write_text(json.dumps(result,indent=2))
    print('PASS_NATIVE_RELAY_RESEARCH_COMPLETION_COLD_RELOAD',json.dumps(result,sort_keys=True))

def png_bytes(im):
    import io
    b=io.BytesIO();im.save(b,format='PNG');return b.getvalue()

def main():
    p=argparse.ArgumentParser();
    for key in ('engine','engine-data','game','seed','pre-battle','victory-receipt','out'):p.add_argument('--'+key,type=Path,required=True)
    for key in ('engine-sha','game-sha','seed-sha','pre-battle-sha'):p.add_argument('--'+key,required=True)
    p.add_argument('--checkpoint',type=Path)
    p.add_argument('--checkpoint-sha')
    p.add_argument('--checkpoint-receipt',type=Path)
    p.add_argument('--map-reference',type=Path)
    p.add_argument('--map-reference-sha')
    p.add_argument('--completion-reference',type=Path)
    p.add_argument('--completion-reference-sha')
    p.add_argument('--available-reference',type=Path)
    p.add_argument('--available-reference-sha')
    p.add_argument('--field-seed',type=Path)
    p.add_argument('--field-sha')
    p.add_argument('--field-receipt',type=Path)
    p.add_argument('--field-receipt-sha')
    for key in ('field-partial-input','field-partial-staffed','field-partial-complete'):
        p.add_argument('--'+key,type=Path)
        p.add_argument('--'+key+'-sha')
    for key in ('relay-seed','relay-receipt'):
        p.add_argument('--'+key,type=Path)
    p.add_argument('--relay-sha')
    p.add_argument('--relay-receipt-sha')
    p.add_argument('--relay-partial-dir',type=Path)
    p.add_argument('--relay-partial-sha')
    a=p.parse_args();a.out=a.out.resolve();a.engine=a.engine.resolve();a.game=a.game.resolve();a.engine_data=a.engine_data.resolve()
    seed=a.seed.read_bytes();pre=a.pre_battle.read_bytes();check(sha(seed)==a.seed_sha and sha(pre)==a.pre_battle_sha,'seed/pre-battle digest mismatch')
    check(sha(a.engine.read_bytes())==a.engine_sha and sha(a.game.read_bytes())==a.game_sha,'runtime/game digest mismatch')
    # Receipt is an external owning-run evidence binding, not a way to create a fictional seed.
    rec=json.loads(a.victory_receipt.read_text());check(rec.get('status')=='NATIVE_VICTORY' and rec.get('post_victory_sha256')==a.seed_sha and rec.get('pre_battle_sha256')==a.pre_battle_sha and rec.get('deployment')==OPENING and rec.get('run_url'),'owning native victory receipt missing or unbound')
    before,initial=read_state(pre),read_state(seed);validate_seed(before,initial);a.out.mkdir()
    if a.checkpoint is not None:
        check(a.checkpoint_sha and a.checkpoint_receipt is not None,
              'checkpoint hash and lineage receipt are required')
        check(a.map_reference is not None and a.map_reference_sha
              and sha(a.map_reference.read_bytes())==a.map_reference_sha,
              'exact native map reference missing or digest mismatch')
        check(a.completion_reference is not None and a.completion_reference_sha
              and sha(a.completion_reference.read_bytes())==a.completion_reference_sha,
              'exact native research-completion reference missing or digest mismatch')
        check(a.available_reference is not None and a.available_reference_sha
              and sha(a.available_reference.read_bytes())==a.available_reference_sha,
              'exact native research-available reference missing or digest mismatch')
        if a.field_seed is not None:
            check(a.field_sha and a.field_receipt is not None and a.field_receipt_sha,
                  'exact field seed and receipt bindings required')
            if a.relay_seed is not None:
                check(a.relay_sha and a.relay_receipt is not None and a.relay_receipt_sha,
                      'exact native relay seed and receipt bindings required')
                resume_relay(a,initial,before);return
            if a.field_partial_complete is not None:
                resume_field_persistence(a,initial,before);return
            resume_field(a,initial,before);return
        resume_signal_cancel(a,initial,before);return
    first=Driver(a,'progression',seed)
    try:
        state,_=first.start();assert_route(state,initial);check(state['sample']==initial['sample'] and state['discovered']==initial['discovered'],'cold start sample/discovery changed')
        for topic in ORDER:
            prior=state;staffed=first.project(topic,prior);state,raw=first.advance(staffed,topic);assert_complete(state,topic,prior)
        if not followups_ready(state):state,raw=first.advance(state)
        assert_final(state,initial);check(first.brief_seen,'followup brief modal not visually observed');final_raw=raw
    finally:first.close()
    second=Driver(a,'cold-reopen',final_raw)
    try:
        recalled,_=second.start();assert_final(recalled,initial);assert_route(recalled,state)
        check(followup_signature(recalled)==followup_signature(state),'cold reload changed followup identities')
        check(recalled['sample']==state['sample'] and recalled['soldiers']==state['soldiers'] and recalled['discovered']==state['discovered'],'cold reload changed progression fields')
        print('PASS_NATIVE_RECOVERED_SAMPLE_RESEARCH_FOLLOWUPS_COLD_RELOAD',json.dumps(recalled,sort_keys=True))
    finally:second.close()
if __name__=='__main__':main()

