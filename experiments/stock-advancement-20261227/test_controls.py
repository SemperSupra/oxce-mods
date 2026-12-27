import unittest, yaml
from fixture import A,B,C,D,P,N, RULE,LABELS
from stock_font_label import read_font, expected
from pathlib import Path
class Controls(unittest.TestCase):
 def test_model_graph(self):
  # This is a declared expectation model, not an engine simulator.
  def available(done,services):
   unlocked={x for r in RULE['research'] if r['name'] in done for x in r.get('unlocks',[])};disabled={x for r in RULE['research'] if r['name'] in done for x in r.get('disables',[])}
   return {r['name'] for r in RULE['research'] if r['name'] not in done|disabled and (set(r.get('dependencies',[]))<=done or r['name'] in unlocked) and set(r.get('requiresBaseFunc',[]))<=services}
  cases=[(set(),{'ADV_TEST_LAB'},{A,B,D,P}),({A},{'ADV_TEST_LAB'},{B,D,P}),({B},{'ADV_TEST_LAB'},{A,D,P}),({A,B},{'ADV_TEST_LAB'},{C,D,P}),({D},{'ADV_TEST_LAB'},{A,C,P}), (set(),set(),{A,B,D}), (set(),{'ADV_TEST_MISSING'},{A,B,D,N})]
  for done,services,want in cases:self.assertEqual(available(done,services),want)
 def test_native_labels_fit(self):
  import os
  p=Path(os.environ['FONTDIR']);s=read_font(p);b=read_font(p,big=True)
  for n in LABELS.values():self.assertLess(len(expected(s,n)[0]),190);self.assertLess(len(expected(b,n)[0]),210)
 def test_fixture_valid(self):
  self.assertEqual(len(RULE['research']),len(LABELS));self.assertEqual({r['name'] for r in RULE['research']},set(LABELS));self.assertTrue(all(r['cost']>0 and 'requires' not in r for r in RULE['research']));self.assertEqual(yaml.safe_load(yaml.safe_dump(RULE)),RULE)
if __name__=='__main__':unittest.main()
