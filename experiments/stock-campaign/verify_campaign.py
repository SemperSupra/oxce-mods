"""Semantic checks for genuine stock geoscape F5, independently of pixels."""
from datetime import datetime
import math
import yaml

BASE_NAME = "Relay Test"
ANCHOR_DEG = (22.3, 1.3)

def check(ok, reason):
    if not ok:
        raise ValueError(reason)

def separation_deg(lon, lat, anchor=ANCHOR_DEG):
    a, b = map(math.radians, anchor)
    return math.degrees(math.acos(max(-1., min(1., math.sin(b)*math.sin(lat)+
        math.cos(b)*math.cos(lat)*math.cos(lon-a)))))

def inspect(raw):
    h, s = yaml.safe_load_all(raw)
    check(h["version"] == "Extended 8.6.5" and h["mods"] == ["signal-frontier ver: 0.1.0"], "wrong engine or master")
    check(s["end"] == 0 and not s.get("battleGame"), "not live campaign on globe")
    b, = s["bases"]
    check(b["name"] == BASE_NAME, "new base missing or unexpected name")
    lon, lat = b["lon"], b["lat"]
    sep = separation_deg(lon, lat)
    check(sep <= 5, "actual placement not near opening anchor")
    crew = sorted(p["id"] for p in b["soldiers"])
    check(len(crew) >= 1 and len(crew)==len(set(crew)), "no unique crew")
    c, = [c for c in b["crafts"] if c["type"]=="STR_SF_RESPONDER"]
    craft = [c["type"], c["id"]]
    t = h["time"]
    stamp = datetime(*(t[k] for k in ("year","month","day","hour","minute","second")))
    sites = [{k:m.get(k) for k in ("id","type","deployment","detected","lon","lat","secondsRemaining")} for m in s.get("missionSites", [])]
    opening = [m for m in sites if m["deployment"]=="STR_SF_RELAY" and m["type"]=="STR_SF_OPENING_RELAY_MISSION" and m["detected"] is True]
    return {"stamp":stamp.isoformat(), "base":BASE_NAME, "lon_deg":math.degrees(lon), "lat_deg":math.degrees(lat),
            "anchor_distance_deg":sep, "crew":crew, "craft":craft, "site_count":len(sites), "sites":sites,
            "opening_detected":opening, "active_missions":[m.get("type") for m in s.get("alienMissions", [])],
            "ufo_count":len(s.get("ufos", []))}

def progress(before, after):
    for k in ("base","lon_deg","lat_deg","crew","craft"):
        check(before[k] == after[k], "unexpected changed "+k)
    check(after["stamp"] >= before["stamp"], "clock regressed")
    return after
