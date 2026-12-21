"""Synthetic controls only."""
import copy
import unittest
import yaml
from verify_tactical import *

def state(pos=[4,4,0],tu=50,turn=1):
 return {"battleGame":{"missionType":MISSION,"width":20,"length":20,"height":1,"turn":turn,"selectedUnit":1,"units":[{"id":1,"faction":0,"health":30,"status":0,"tu":tu,"position":pos,"direction":0},{"id":2,"faction":1,"health":30,"status":0,"tu":40,"position":[9,9,0],"direction":0}]}}

def raw(s):
 return yaml.safe_dump_all([{"version":"Extended 8.6.5","mods":["signal-frontier ver: 0.1.0"]},s]).encode()

class Tests(unittest.TestCase):
 def test_movement(self):
  self.assertEqual(movement(raw(state()),raw(state([5,4,0],46)),(5,4,0))["tu_spent"],4)
 def test_unchanged(self):
  with self.assertRaisesRegex(ValueError,"position"): movement(raw(state()),raw(state()),(5,4,0))
 def test_no_tu(self):
  with self.assertRaisesRegex(ValueError,"TU"): movement(raw(state()),raw(state([5,4,0],50)),(5,4,0))
 def test_wrong_tile(self):
  with self.assertRaisesRegex(ValueError,"position"): movement(raw(state()),raw(state([4,5,0],46)),(5,4,0))
 def test_turn_regression(self):
  with self.assertRaisesRegex(ValueError,"next player turn"): next_turn(raw(state()),raw(state()))
 def test_unchanged_hostile(self):
  self.assertFalse(next_turn(raw(state()),raw(state(turn=2)))["hostile_effect_evidence"])
 def test_hostile_change(self):
  a=state();b=state(turn=2);b["battleGame"]["units"][1]["position"]=[8,9,0]
  self.assertTrue(next_turn(raw(a),raw(b))["hostile_effect_evidence"])
 def test_neighbor(self):
  self.assertEqual(choose_neighbor(raw(state())),((5,4,0),(192,102)))
 def test_wrong_map(self):
  a=state();a["battleGame"]["width"]=10
  with self.assertRaisesRegex(ValueError,"mission/map"): read(raw(a))
if __name__=="__main__": unittest.main()
