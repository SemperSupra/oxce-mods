"""Synthetic oracle controls; none represents native gameplay."""
import copy
import unittest
from datetime import datetime
import yaml
from verify_ferry import *


def serialized(state, day=3):
    header = {"version": "Extended 8.6.5", "mods": ["signal-frontier ver: 0.1.0"],
              "time": {"year": 2580, "month": 2, "day": day,
                       "hour": 1, "minute": 0, "second": 0, "weekday": day}}
    return yaml.safe_dump_all([header, state]).encode()


def base():
    pre = "STR_SF_CAIRN_LAMPS"
    soldier = {"id": 1, "type": SURVEYOR, "name": "Fixture", "armor": "STR_SF_SURVEY_ARMOR"}
    return {"end": 0, "daysPassed": 33, "monthsPassed": 1, "discovered": [pre],
            "researchDiary": [{"name": pre}], "researchRuleStatus": {LIGHT: 0, DARK: 0},
            "generatedEvents": {}, "funds": [1000],
            "bases": [{"name": "Fixture", "soldiers": [soldier], "items": {},
                       "scientists": 4, "engineers": 0, "crafts": [], "research": []}]}


def result(a, choice):
    b = copy.deepcopy(a)
    selected, rejected, event = (LIGHT, DARK, PILOT) if choice == "light" else (DARK, LIGHT, BLACKOUT)
    b["discovered"].append(selected)
    b["researchDiary"].append({"name": selected})
    b["researchRuleStatus"][rejected] = DISABLED
    b["generatedEvents"][event] = 1
    b["daysPassed"] += 2
    if choice == "light":
        b["bases"][0]["transfers"] = [{"soldier": {"id": 2, "type": SURVEYOR, "name": "Arrival", "armor": "STR_SF_SURVEY_ARMOR"}}]
    return b


class TestFerry(unittest.TestCase):
    def exercise(self, choice, change=None, reopen_change=None, baseline_change=None):
        a = base()
        if baseline_change:
            baseline_change(a)
        b = result(a, choice)
        if change:
            change(b)
        cold = copy.deepcopy(b)
        if reopen_change:
            reopen_change(cold)
        return verify(serialized(a), serialized(a), serialized(b, 5), serialized(cold, 5), choice)

    def test_light(self):
        self.assertEqual(self.exercise("light")["new_crew"], 1)

    def test_dark(self):
        self.assertEqual(self.exercise("dark")["new_crew"], 0)

    def test_missing_event(self):
        with self.assertRaisesRegex(ValueError, "branch event"):
            self.exercise("light", lambda b: b["generatedEvents"].clear())

    def test_opposite_event(self):
        with self.assertRaisesRegex(ValueError, "branch event"):
            self.exercise("dark", lambda b: b["generatedEvents"].update({PILOT: 1}))

    def test_repeated_event(self):
        with self.assertRaisesRegex(ValueError, "branch event"):
            self.exercise("dark", lambda b: b["generatedEvents"].update({BLACKOUT: 2}))

    def test_opposite_enabled(self):
        with self.assertRaisesRegex(ValueError, "opposite choice"):
            self.exercise("light", lambda b: b["researchRuleStatus"].update({DARK: 0}))

    def test_both_discovered(self):
        def mutate(b):
            b["discovered"].append(DARK)
            b["researchDiary"].append({"name": DARK})
        with self.assertRaisesRegex(ValueError, "additional discovery"):
            self.exercise("light", mutate)

    def test_removed_transfer(self):
        with self.assertRaisesRegex(ValueError, "new crew count"):
            self.exercise("light", lambda b: b["bases"][0]["transfers"].clear())

    def test_dark_gets_transfer(self):
        with self.assertRaisesRegex(ValueError, "new crew count"):
            self.exercise("dark", lambda b: b["bases"][0].update({"transfers": result(base(), "light")["bases"][0]["transfers"]}))

    def test_existing_crew_changed(self):
        with self.assertRaisesRegex(ValueError, "existing crew"):
            self.exercise("dark", lambda b: b["bases"][0]["soldiers"][0].update({"name": "Changed"}))

    def test_cold_loss(self):
        with self.assertRaisesRegex(ValueError, "changed events"):
            self.exercise("light", reopen_change=lambda b: b["generatedEvents"].clear())

    def test_baseline_already_event(self):
        with self.assertRaisesRegex(ValueError, "already generated"):
            self.exercise("light", baseline_change=lambda a: a["generatedEvents"].update({PILOT: 1}))

if __name__ == "__main__":
    unittest.main()
