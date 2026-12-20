"""Ferry A/B state oracle. UI provenance is a separate required witness."""
import argparse
import hashlib
import json
from pathlib import Path
from check_starter_state import _read, compare

PILOT_SHA = "1f65d59ea06d0deef6f97944fa0362d683b1db410cd55feb9ccb57f317d7491e"
LIGHT, DARK = "STR_SF_CAIRN_LIGHT", "STR_SF_CAIRN_DARK"
NIGHT = "STR_SF_CAIRN_NIGHT"
PILOT, BLACKOUT = "STR_SF_CAIRN_PILOT", "STR_SF_CAIRN_BLACKOUT"
SURVEYOR = "STR_SF_SURVEYOR"
DISABLED = 2


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def verify(original, before, after, reopened, choice):
    check(choice in ("light", "dark"), "unknown choice")
    compare(original, before)
    compare(after, reopened)
    t0, a = _read(before)
    t1, b = _read(after)
    selected, rejected, event, other_event = (
        (LIGHT, DARK, PILOT, BLACKOUT) if choice == "light"
        else (DARK, LIGHT, BLACKOUT, PILOT)
    )
    check(0 < (t1 - t0).total_seconds() <= 7 * 86400, "no bounded campaign progress")
    check(not ({LIGHT, DARK, NIGHT} & set(a["discoveries"])), "choice already resolved")
    check(not (a["events"].get(PILOT, 0) or a["events"].get(BLACKOUT, 0)), "event already generated")
    check(all(a["research_status"].get(k, 0) != DISABLED for k in (LIGHT, DARK)), "choice disabled at baseline")
    check(set(b["discoveries"]) == set(a["discoveries"]) | {selected}, "wrong or additional discovery")
    check(b["research_status"].get(rejected) == DISABLED, "opposite choice not disabled")
    check(b["events"].get(event, 0) == 1 and not b["events"].get(other_event, 0), "wrong or repeated branch event")
    check(a["lost"] == b["lost"], "crew loss during branch")
    previous = {p[0]: p for p in a["crew"] + a["incoming"]}
    current = {p[0]: p for p in b["crew"] + b["incoming"]}
    check(all(current.get(k) == v for k, v in previous.items()), "existing crew changed")
    new = [p for k, p in current.items() if k not in previous]
    check(len(new) == (1 if choice == "light" else 0), "wrong new crew count")
    if new:
        check(new[0][1] == SURVEYOR and new[0][6] is None, "new arrival wrong type or assignment")
    return {"choice": choice, "selected": selected, "disabled": rejected,
            "event": event, "new_crew": len(new), "pending": len(b["incoming"]),
            "elapsed_seconds": int((t1 - t0).total_seconds()),
            "cold_reopen": "semantic retention pass", "ui_provenance": "external required"}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("choice", choices=["light", "dark"])
    for key in ("original", "before", "after", "reopened"):
        p.add_argument(key, type=Path)
    args = p.parse_args()
    original = args.original.read_bytes()
    check(hashlib.sha256(original).hexdigest() == PILOT_SHA, "wrong published Pilot waiting starter")
    result = verify(original, args.before.read_bytes(), args.after.read_bytes(), args.reopened.read_bytes(), args.choice)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
