"""Semantic check for Signal Frontier starter slots, loaded and quicksaved at the globe."""
from datetime import datetime
import hashlib
import json

import yaml


def _check(ok, reason):
    if not ok:
        raise ValueError(reason)


def _person(p):
    craft = p.get("craft") or {}
    return (p["id"], p["type"], p["name"], p["armor"], p.get("recovery", 0),
            craft.get("type"), craft.get("id"), p.get("missions", 0))


def _read(data):
    header, s = yaml.safe_load_all(data)
    _check(header["version"] == "Extended 8.6.5" and
           header["mods"] == ["signal-frontier ver: 0.1.0"], "wrong engine or master")
    _check(s["end"] == 0 and not s.get("battleGame"), "not a live globe state")
    clock = header["time"]
    stamp = datetime(*(clock[k] for k in ("year", "month", "day", "hour", "minute", "second")))
    b, = s["bases"]
    names = sorted(s["discovered"])
    diary = s["researchDiary"]
    _check(names and len(set(names)) == len(names) and
           sorted(row["name"] for row in diary) == names, "inconsistent research diary")
    people = sorted(_person(p) for p in b["soldiers"])
    incoming = sorted(_person(t["soldier"]) for t in b.get("transfers", []) if "soldier" in t)
    lost = sorted(_person(p) for p in s.get("deadSoldiers", []))
    all_people = people + incoming + lost
    _check(people and len({p[0] for p in all_people}) == len(all_people), "invalid crew")
    # Ignore the slot title, executable build string, clock ticks, RNG, camera,
    # movement coordinates and detailed logs, which can differ on a new host.
    state = {
        "calendar": [stamp.date().isoformat(), clock["weekday"], s["daysPassed"], s["monthsPassed"]],
        "discoveries": names, "diary": diary, "research_status": s["researchRuleStatus"],
        "events": s.get("generatedEvents", {}), "funds": s["funds"],
        "base": b["name"], "items": b["items"], "crew": people,
        "incoming": incoming, "lost": lost,
        "staff": [b.get("scientists", 0), b.get("engineers", 0)],
        "projects": b.get("research", []),
        "crafts": sorted((c["type"], c["id"], c.get("items", {})) for c in b["crafts"]),
        "missions": s.get("missionStatistics", []),
    }
    return stamp, state


def compare(original: bytes, played: bytes) -> dict:
    """Compare a starter with its F5 output before the next daily update.

    Raise ValueError on a changed retained field. The caller must independently
    establish input identity, an actual new F5 and the provenance of both files.
    """
    start, before = _read(original)
    finish, after = _read(played)
    _check(finish >= start, "campaign clock regressed")
    for field in before:
        _check(before[field] == after[field], "changed " + field)
    encoded = json.dumps(before, sort_keys=True, separators=(",", ":")).encode()
    return {"day": start.date().isoformat(), "elapsed_seconds": int((finish-start).total_seconds()),
            "research": len(before["discoveries"]), "funds": before["funds"][-1],
            "samples": before["items"].get("STR_SF_RELAY_SAMPLE", 0),
            "crew": len(before["crew"]), "assigned": sum(p[6] is not None for p in before["crew"]),
            "incoming": len(before["incoming"]), "state_sha256": hashlib.sha256(encoded).hexdigest()}
