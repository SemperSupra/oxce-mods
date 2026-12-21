import copy
import math
import unittest
import yaml
from verify_campaign import inspect, progress

class CheckCampaign(unittest.TestCase):
    def fixture(self):
        return [
            {"version":"Extended 8.6.5", "mods":["signal-frontier ver: 0.1.0"], "time":dict(year=2580,month=1,day=1,hour=12,minute=0,second=0)},
            {"end":0, "bases":[{"name":"Relay Test", "lon":math.radians(22.3),"lat":math.radians(1.3), "soldiers":[{"id":1}],"crafts":[{"type":"STR_SF_RESPONDER","id":1}]}]}
        ]
    def read(self,f):
        return inspect(yaml.safe_dump_all(f).encode())
    def test_baseline(self):
        self.assertEqual(self.read(self.fixture())["opening_detected"],[])
    def test_exact_site(self):
        f=self.fixture()
        f[1]["missionSites"]=[{"type":"STR_SF_OPENING_RELAY_MISSION","deployment":"STR_SF_RELAY","detected":True,"id":1}]
        self.assertEqual(len(self.read(f)["opening_detected"]),1)
    def test_false_site(self):
        f=self.fixture()
        f[1]["missionSites"]=[{"type":"STR_SF_SIGNAL_PATROL","deployment":"STR_SF_RELAY","detected":True,"id":1}]
        self.assertEqual(self.read(f)["opening_detected"],[])
    def test_undetected_site(self):
        f=self.fixture()
        f[1]["missionSites"]=[{"type":"STR_SF_OPENING_RELAY_MISSION","deployment":"STR_SF_RELAY","detected":False,"id":1}]
        self.assertEqual(self.read(f)["opening_detected"],[])
    def test_bad_name(self):
        f=self.fixture(); f[1]["bases"][0]["name"]="bad"
        with self.assertRaises(ValueError): self.read(f)
    def test_distant(self):
        f=self.fixture(); f[1]["bases"][0]["lon"]=0
        with self.assertRaises(ValueError): self.read(f)
    def test_wrong_mode(self):
        f=self.fixture(); f[1]["battleGame"]={"turn":1}
        with self.assertRaises(ValueError): self.read(f)
    def test_crew_changed(self):
        a=self.read(self.fixture()); b=copy.deepcopy(a); b["crew"]=[2]
        with self.assertRaises(ValueError): progress(a,b)

if __name__=="__main__": unittest.main()
