import copy
import unittest
from test_tactical import state,raw
from verify_cold import compare

class Tests(unittest.TestCase):
 def test_equal(self):
  self.assertEqual(compare(raw(state()),raw(state()))["units"],2)
 def test_turn(self):
  with self.assertRaisesRegex(ValueError,"turn"): compare(raw(state()),raw(state(turn=2)))
 def test_position(self):
  with self.assertRaisesRegex(ValueError,"position"): compare(raw(state()),raw(state([5,4,0])))
 def test_tu(self):
  with self.assertRaisesRegex(ValueError,"tu"): compare(raw(state()),raw(state(tu=49)))
 def test_hostile(self):
  a=state();b=copy.deepcopy(a);b["battleGame"]["units"][1]["direction"]=2
  with self.assertRaisesRegex(ValueError,"direction"): compare(raw(a),raw(b))
 def test_inventory(self):
  a=state();b=copy.deepcopy(a);a["battleGame"]["items"]=[{"id":10,"owner":1}];b["battleGame"]["items"]=[{"id":10,"owner":2}]
  with self.assertRaisesRegex(ValueError,"items"): compare(raw(a),raw(b))
 def test_duplicate_inventory(self):
  a=state();a["battleGame"]["items"]=[{"id":10},{"id":10}]
  with self.assertRaisesRegex(ValueError,"duplicate item"): compare(raw(a),raw(a))
if __name__=="__main__": unittest.main()
