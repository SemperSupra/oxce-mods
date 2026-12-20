"""Signal Frontier first launch. Optional argument checks a built package too."""
from copy import deepcopy
from io import BytesIO
from pathlib import Path
import sys
import unittest
from zipfile import ZipFile

import yaml


ROOT = Path(__file__).resolve().parents[1]
MOD = 'user/mods/signal-frontier/'
DISPLAY = MOD + 'Ruleset/11-display.rul'
ENGLISH = MOD + 'Language/en-US.yml'
PANEL = 'multiplayer/sf-expedition-ended.png'


def require(ok, why):
    if not ok:
        raise ValueError(why)


def verify(display, strings):
    scenes = display.get('cutscenes', [])
    # Stock StartState supplies this exact lower-case ID when playIntro is on.
    opening = [row for row in scenes if row['type'] == 'intro']
    require(len(opening) == 1, 'expected exactly one intro')
    intro = opening[0]
    require(not any(intro.get(k) for k in ('winGame', 'loseGame', 'videos')),
            'intro must be an ordinary slideshow')
    show = intro['slideshow']
    require(show['musicId'] in {row['type'] for row in display['musics']}, 'missing music')
    require(len(show['slides']) == 1, 'expected one opening card')
    slide = show['slides'][0]
    require(1 <= slide.get('transitionSeconds', show.get('transitionSeconds', 30)) <= 6,
            'opening must advance without input')
    require(slide['imagePath'] == PANEL, 'unbound opening panel')
    caption = slide['caption']
    require(caption == 'STR_SF_OPENING_SIGNAL' and strings.get(caption, '').strip(),
            'opening must have its own localized caption')
    require(slide['captionColor'] == 1, 'expected the strategic text ramp')
    require(len(slide['captionPos']) == len(slide['captionSize']) == 2, 'invalid rectangle')
    for origin, length, limit in zip(slide['captionPos'], slide['captionSize'], (320, 200)):
        require(0 <= origin < origin + length <= limit, 'caption outside frame')
    loss, = (r for r in scenes if r['type'] == 'loseGame')
    require(loss.get('loseGame') and loss['slideshow']['slides'][0]['caption'] ==
            'STR_SF_EXPEDITION_ENDED', 'loss scene changed')
    return show['musicId']


def package(path):
    from PIL import Image
    with ZipFile(path) as archive:
        display = yaml.safe_load(archive.read(DISPLAY))
        strings = yaml.safe_load(archive.read(ENGLISH))['en-US']
        track = verify(display, strings)
        require(archive.read('data/SF_ORIGINAL/SOUND/' + track.lower() + '.wav')[:4] == b'RIFF',
                'missing track data')
        with Image.open(BytesIO(archive.read('data/SF_ORIGINAL/' + PANEL))) as screen:
            require(screen.mode == 'P' and screen.size == (320, 200), 'wrong panel format')
            require(screen.getextrema()[0] > 0, 'transparent area on panel')
            require(screen.getpalette()[6:9] == [248, 240, 212], 'missing ivory text color')


class OpeningTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.display = yaml.safe_load((ROOT / DISPLAY).read_bytes())
        cls.strings = yaml.safe_load((ROOT / ENGLISH).read_bytes())['en-US']

    def test_default_intro(self):
        verify(self.display, self.strings)

    def test_reject_broken_first_launch(self):
        def opening(d):
            return next(s for s in d['cutscenes'] if s['type'] == 'intro')

        def slide(d):
            return opening(d)['slideshow']['slides'][0]

        for reason, mutate in [
            ('exactly one intro', lambda d: d['cutscenes'].remove(opening(d))),
            ('exactly one intro', lambda d: d['cutscenes'].append(opening(d))),
            ('ordinary slideshow', lambda d: opening(d).update(loseGame=True)),
            ('unbound', lambda d: slide(d).update(imagePath='missing.png')),
            ('localized caption', lambda d: slide(d).update(caption='STR_SF_EXPEDITION_ENDED')),
            ('advance', lambda d: slide(d).update(transitionSeconds=0)),
            ('outside frame', lambda d: slide(d).update(captionSize=[320, 200])),
        ]:
            with self.subTest(reason=reason):
                display = deepcopy(self.display)
                mutate(display)
                with self.assertRaisesRegex(ValueError, reason):
                    verify(display, self.strings)
        with self.assertRaisesRegex(ValueError, 'localized caption'):
            verify(self.display, {})


if __name__ == '__main__':
    if len(sys.argv) == 2 and sys.argv[1].endswith('.zip'):
        package(sys.argv[1])
        print('Packaged intro rule, caption, panel and music present')
    else:
        unittest.main()
