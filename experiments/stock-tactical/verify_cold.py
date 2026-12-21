"""Read-only tactical cold reload retention checks."""
from verify_tactical import read,need
import yaml

UNIT_FIELDS=("faction","position","tu","health","status","direction","energy","morale","stunlevel","mana","originalFaction")
BATTLE_FIELDS=("missionType","width","length","height","turn","selectedUnit")

def compare(before,after):
    a,au=read(before)
    b,bu=read(after)
    for k in BATTLE_FIELDS:
        need(a[k]==b[k],"changed battle "+k)
    need(set(au)==set(bu),"changed unit IDs")
    for uid,u in au.items():
        v=bu[uid]
        for k in UNIT_FIELDS:
            default=u["faction"] if k=="originalFaction" else None
            need(u.get(k,default)==v.get(k,default),f"changed unit {uid} {k}")
    # Serialized inventory records are compared in order-independent ID form.
    # No claim about unobserved transient UI or complete game-world state.
    def items(x):
        li=x.get("items",[])
        out={i["id"]:i for i in li}
        need(len(out)==len(li),"duplicate item ID")
        return out
    need(items(a)==items(b),"changed battle items")
    return {"mission":a["missionType"],"turn":a["turn"],"selected":a["selectedUnit"],
            "units":len(au),"items":len(items(a)),"fields":"battle identity, unit state, serialized items"}
