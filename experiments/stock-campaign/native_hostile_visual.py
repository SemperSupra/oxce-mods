"""Visual next-turn replay in the exact unmodified stock engine; endpoint-only."""
import json,time,hashlib
from PIL import Image,ImageChops
import native_tactical_ab as ab
import native_av_wall as av
from native_tactical_followon import tactical,stats,pos,tile_map
R=av.ROOT; E=av.EVIDENCE
seed=R/'prior-native/av-evidence/prepare-start.sav'
ref=R/'prior-interior/av-evidence/hostile-modal.png'
result={'seed':av.sha(seed),'candidate':av.sha(ab.CANDIDATE),'stock':av.sha(av.STOCK),'modal_template':av.sha(ref),'hostile':'NOT_RUN','screens':[]}
av.require(result['seed']=='4cfae34c856a59e850c7b88ab9231cfedec8df52e21d933aea840c8e5165d125','seed identity')
av.require(result['modal_template']=='5b786d707a14ba9459a9d05eb1bab152c1f934db0418b06940f98ae90b88e83d','reference identity')
av.require(result['candidate']==ab.EXPECTED_CANDIDATE and result['stock']=='d39ad766c9c2054caa9a1a65e294d1ac93fb2a6de577a5dbe3e938cb66c60038','package/stock pin')
reference=Image.open(ref).convert('RGB'); av.require(reference.size==(640,400),'size')
# Actual prior verified screen, crop static title/message and variable turn/side,
# excluding outside cursor and surrounding black border. Exact pixel comparison.
TITLE=(150,128,490,169); MESSAGE=(115,254,525,297); TURN_SIDE=(170,178,470,246)
def same(a,b,region):return ImageChops.difference(a.crop(region),b.crop(region)).getbbox() is None
def read(label):
    av.capture(label); im=Image.open(E/(label+'.png')).convert('RGB')
    title=same(im,reference,TITLE); message=same(im,reference,MESSAGE); same_turn=same(im,reference,TURN_SIDE)
    row={'label':label,'title_match':title,'continue_match':message,'prior_turn_side_match':same_turn,'sha256':av.sha(E/(label+'.png'))};result['screens'].append(row)
    return title and message,same_turn,im

def hostiles(b):return {str(u['id']):{'position':pos(u),'tu':u['tu'],'status':u.get('status'),'faction':u['faction']} for u in b['units'] if u['faction']==1}
s=ab.Session('hostile-visual',ab.CANDIDATE,0,seed)
try:
    s.start(saved=True);b=s.f5('hostile-visual-before');av.require(stats(b)['turn']==1,'seed turn mismatch')
    av.click(255,152)
    modal,same_turn,_=read('hostile-visual-initial-modal')
    av.require(modal and same_turn,'initial prior hostile screen not exactly matched')
    av.command('key','space');seen=False
    # Retain frame sequence while alien/neutral factions advance, without
    # modifying visibility, game state or engine. Endpoint evidence only.
    for i in range(60):
        time.sleep(.65);modal,same_turn,im=read(f'hostile-visual-frame-{i:02d}')
        if modal and not same_turn:
            result['next_modal']=f'hostile-visual-frame-{i:02d}'
            seen=True;break
    av.require(seen,'different native turn modal not witnessed')
    av.command('key','space');time.sleep(1.7)
    q=s.f5('hostile-visual-after');av.require(q['turn']>b['turn'],'native save did not advance to later turn')
    result['hostile']='TURN_ADVANCED_ENDPOINTS_ONLY';result['hostiles']={'before_turn':b['turn'],'after_turn':q['turn'],'before':hostiles(b),'after':hostiles(q)}
except Exception as e:result['failure']=str(e);av.capture('hostile-visual-failure')
finally:s.stop();(E/'hostile-visual-result.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
av.require(result['hostile']=='TURN_ADVANCED_ENDPOINTS_ONLY','hostile turn incomplete')
