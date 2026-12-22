"""Stock mission menu exact paired screenshots. No engine modification."""
import json, os, subprocess as sp, time
from pathlib import Path
from PIL import Image, ImageChops
import native_av_wall as av

root=av.ROOT
packages={'old':root/'baseline-build/signal-frontier-source.zip','ramp':root/'build/signal-frontier-source.zip'}
result={'qualification':'SCREEN_CAPTURE_ONLY_NEEDS_VISUAL_REVIEW','packages':{}}
for label,package in packages.items():
    av.CONTENT=package
    p,saves,argv=av.profile('ramp-'+label,0)
    log=p/'user/openxcom.log'
    with (av.EVIDENCE/f'{label}-console.txt').open('w') as con:
        proc=sp.Popen(argv,cwd=p,env=dict(os.environ,SDL_AUDIODRIVER='dummy'),stdout=con,stderr=sp.STDOUT)
        try:
            end=time.monotonic()+25
            while time.monotonic()<end:
                av.require(proc.poll() is None,'stock terminated')
                if log.exists() and 'OpenXcom started successfully!' in log.read_text(errors='replace'):break
                time.sleep(.2)
            else:raise RuntimeError('stock startup absent')
            time.sleep(1.25);av.command('key','Escape');time.sleep(1.6)
            av.capture(label+'-menu');av.click(210,100);av.capture(label+'-setup')
            av.click(304,34);av.capture(label+'-mission-open')
            av.require(proc.poll() is None,'stock process exited')
            s=log.read_text(errors='replace');av.require('[ERROR]' not in s and '[FATAL]' not in s,'stock error')
            result['packages'][label]=av.sha(package)
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:proc.wait(timeout=4)
                except sp.TimeoutExpired:proc.kill();proc.wait()
            if log.exists():(av.EVIDENCE/(label+'-engine.log')).write_bytes(log.read_bytes())
for screen in ['menu','setup','mission-open']:
    old=Image.open(av.EVIDENCE/f'old-{screen}.png').convert('RGB')
    new=Image.open(av.EVIDENCE/f'ramp-{screen}.png').convert('RGB')
    diff=ImageChops.difference(old,new); changed=sum(px!=(0,0,0) for px in diff.getdata())
    result[screen]={'changed_pixels':changed,'bbox':diff.getbbox(),'old_sha':av.sha(av.EVIDENCE/f'old-{screen}.png'),'new_sha':av.sha(av.EVIDENCE/f'ramp-{screen}.png')}
    if screen!='menu':
        pair=Image.new('RGB',(640,200));pair.paste(old.resize((320,200),Image.Resampling.NEAREST),(0,0));pair.paste(new.resize((320,200),Image.Resampling.NEAREST),(320,0));pair.save(av.EVIDENCE/f'{screen}-pair.png')
av.require(result['setup']['changed_pixels']>0,'candidate did not visually differ')
(av.EVIDENCE/'mission-ramp-result.json').write_text(json.dumps(result,indent=2));print(json.dumps(result))
