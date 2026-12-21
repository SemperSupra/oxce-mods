"""Read-only native battle-save checks for a standalone experiment (not a campaign)."""
import yaml

MISSION = "STR_SF_RELAY"

def need(ok, message):
    if not ok:
        raise ValueError(message)

def read(raw):
    header, body = yaml.safe_load_all(raw)
    need(header["version"] == "Extended 8.6.5" and header["mods"] == ["signal-frontier ver: 0.1.0"], "wrong engine/master")
    b = body["battleGame"]
    need(b["missionType"] == MISSION and [b[k] for k in ("width","length","height")] == [20,20,1], "wrong mission/map")
    units = {u["id"]: u for u in b["units"]}
    need(len(units) == len(b["units"]) and b["turn"] >= 1, "bad units/turn")
    s = units[b["selectedUnit"]]
    need(s["faction"] == 0 and s["health"] > 0 and s["tu"] > 0, "no live selected player")
    need(any(u["faction"] == 1 and u["health"] > 0 for u in units.values()), "no live hostile")
    return b, units

def choose_neighbor(raw):
    b, units = read(raw)
    s = units[b["selectedUnit"]]
    x,y,z = s["position"]
    need(z == 0 and 0 <= x < 20 and 0 <= y < 20, "bad player position")
    occupied = {tuple(u["position"]) for u in units.values() if u["health"] > 0}
    candidates = [(x+dx,y+dy,z,dx,dy) for dx,dy in [(1,0),(0,1),(-1,0),(0,-1)] if 0 <= x+dx < 20 and 0 <= y+dy < 20 and (x+dx,y+dy,z) not in occupied]
    need(candidates, "no unoccupied adjacent tile")
    tx,ty,tz,dx,dy = min(candidates,key=lambda v:abs(v[0]-9)+abs(v[1]-9))
    # Camera centered after Home, 320x200 logical, 56px toolbar, 32x40 tiles.
    return (tx,ty,tz),(176+16*(dx-dy),94+8*(dx+dy))

def movement(before, after, target):
    a, au = read(before)
    b, bu = read(after)
    uid = a["selectedUnit"]
    need(a["turn"] == b["turn"] and uid == b["selectedUnit"] and set(au) == set(bu), "not matched player action")
    x,y = au[uid],bu[uid]
    need(x["position"] != y["position"] and tuple(y["position"]) == tuple(target), "target position not reached")
    need(0 <= y["tu"] < x["tu"], "no TU expenditure")
    return {"id":uid,"before":x["position"],"after":y["position"],"tu_spent":x["tu"]-y["tu"],"turn":a["turn"]}

def next_turn(after, later):
    a, au = read(after)
    b, bu = read(later)
    need(b["turn"] == a["turn"] + 1 and set(au) == set(bu), "not next player turn")
    host = [i for i in au if au[i]["faction"] == 1 and any(au[i][k] != bu[i][k] for k in ("position","health","status","direction"))]
    hurt = [i for i in au if au[i]["faction"] == 0 and bu[i]["health"] < au[i]["health"]]
    return {"turn_before":a["turn"],"turn_after":b["turn"],"hostile_state_change_ids":host,"player_health_decrease_ids":hurt,"hostile_effect_evidence":bool(host or hurt)}
