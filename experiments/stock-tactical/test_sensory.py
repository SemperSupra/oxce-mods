"""Synthetic oracle controls; never native sensory proof."""
import tempfile
from pathlib import Path
import unittest
import yaml
from sensory_replay import candidates, in_sector, patch_rules, prepare, verify
from verify_tactical import read

def fixture():
    unit=lambda i,f,pos,direction: {"id":i,"faction":f,"position":pos,"direction":direction,"health":20,"tu":50,
       "genUnitArmor":"STR_SF_SURVEY_ARMOR" if f==0 else "STR_SF_PROBE_ARMOR","visible":True}
    return yaml.safe_dump_all([{"version":"Extended 8.6.5","mods":["signal-frontier ver: 0.1.0"]},
       {"battleGame":{"missionType":"STR_SF_RELAY","width":20,"length":20,"height":1,"turn":1,"selectedUnit":1,
       "units":[unit(1,0,[3,3,0],2),unit(100,1,[8,3,0],0),unit(101,1,[1,3,0],0)]}}]).encode()

class Contract(unittest.TestCase):
    def test_prepare(self):
        raw=fixture(); clean=prepare(raw)
        self.assertTrue(all(not u.get("visible",False) for u in read(clean)[1].values()))
        self.assertNotEqual(clean,raw)
    def test_geometry(self):
        self.assertEqual(candidates(prepare(fixture())),{100})
    def test_positive(self):
        self.assertEqual(verify({100},set(),{100},set(),{100}),[100])
    def test_control_spotted(self):
        with self.assertRaises(RuntimeError): verify({100},{100},{100},set(),{100})
    def test_enabled_missing(self):
        with self.assertRaises(RuntimeError): verify({100},set(),set(),set(),set())
    def test_mask_leak(self):
        with self.assertRaises(RuntimeError): verify({100},set(),{100},{100},{100})
    def test_repeat_changed(self):
        with self.assertRaises(RuntimeError): verify({100},set(),{100},set(),{100,101})
    def test_rule_patch(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"fixture.rul"
            p.write_text("armors:\n  - type: STR_SF_SURVEY_ARMOR\n    frontArmor: 12\n  - type: STR_SF_PROBE_ARMOR\n    frontArmor: 8\n")
            patch_rules(p,20,1)
            a,b=yaml.safe_load(p.read_text())["armors"]
            self.assertEqual((a["frontArmor"],a["psiVision"],b["frontArmor"],b["psiCamouflage"]),(12,20,8,1))
if __name__=="__main__": unittest.main()

