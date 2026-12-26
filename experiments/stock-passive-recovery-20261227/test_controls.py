import copy,sys,unittest
from pathlib import Path
from recovery import read_state,validate_failure,route,scan_rows,exact_popup,map_guard
from stock_font_label import read_font
class Controls(unittest.TestCase):
 def setUp(self):
  p=Path(sys.argv[0]).resolve().parent
  self.before=read_state((p/'cold-tactical.sav').read_bytes());self.seed=read_state((p/'post-result-cold.sav').read_bytes())
 def test_valid(self):validate_failure(self.before,self.seed);route(self.seed,self.seed)
 def test_invalid(self):
  for field,val in [('sha','0'*64),('sample',1),('scientists',0),('soldiers',0),('battle','STR_SF_RELAY'),('discovered',['STR_SF_SURVEY_SHELL'])]:
   x=copy.deepcopy(self.seed);x[field]=val
   with self.subTest(field=field),self.assertRaises(RuntimeError):validate_failure(self.before,x)
  for field,val in [('sample',1),('soldiers',3),('missionStats',[]),('discovered',['STR_SF_FIELD_EVIDENCE'])]:
   x=copy.deepcopy(self.seed);x[field]=val
   with self.subTest(field=field),self.assertRaises(RuntimeError):route(x,self.seed)
if __name__=='__main__':unittest.main()
