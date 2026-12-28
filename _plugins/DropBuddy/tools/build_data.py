"""Build DropBuddy's drops.json from Garland Tools + Teamcraft data.

Usage: python build_data.py <cache_dir> <out_json>

cache_dir must hold:
  garland/mob/<id>.json   (from fetch_garland.py)
  monsters.json           (Teamcraft libs/data/src/lib/json/monsters.json: spawn positions)
  mobs.json               (Teamcraft libs/data/src/lib/json/db/mobs-database-pages.json: drops)

Output format (compact):
  {"mobs": {"<BNpcNameId>": {"l": "38", "z": [placeNameId...], "p": [[mapId, x, y, fate], ...]}},
   "items": {"<ItemId>": [BNpcNameId, ...]}}
x, y are in-game map coordinates. Names are read from game sheets at runtime.
"""
import glob
import json
import os
import sys
from collections import defaultdict

MAX_POINTS = 60


def main():
    cache, out = sys.argv[1], sys.argv[2]
    items = defaultdict(set)
    mobs = defaultdict(lambda: {"l": "", "z": set(), "p": []})

    # Garland: mob id = BNpcBase * 1e10 + BNpcName
    n_g = 0
    for f in glob.glob(os.path.join(cache, "garland", "mob", "*.json")):
        try:
            mob = json.load(open(f, encoding="utf-8"))["mob"]
        except Exception:  # noqa: BLE001
            continue
        drops = mob.get("drops") or []
        if not drops:
            continue
        name_id = int(mob["id"]) % 10**10
        m = mobs[name_id]
        if mob.get("lvl") and not m["l"]:
            m["l"] = str(mob["lvl"])
        if mob.get("zoneid"):
            m["z"].add(int(mob["zoneid"]))
        for it in drops:
            items[int(it)].add(name_id)
        n_g += 1

    # Teamcraft drops (crowdsourced, covers some newer content)
    n_t = 0
    tc = json.load(open(os.path.join(cache, "mobs.json"), encoding="utf-8"))
    for v in tc.values():
        if not v.get("drops"):
            continue
        name_id = int(v["id"])
        mobs[name_id]
        for it in v["drops"]:
            items[int(it)].add(name_id)
        n_t += 1

    # Teamcraft positions, for every mob it has (so any mob can be marked, hunted or given a kill goal)
    pos = json.load(open(os.path.join(cache, "monsters.json"), encoding="utf-8"))
    for key, v in pos.items():
        name_id = int(key)
        if not v.get("positions"):
            continue
        m = mobs[name_id]
        seen = set()
        for p in v.get("positions", []):
            k = (p["map"], round(p["x"] * 2) / 2, round(p["y"] * 2) / 2)
            if k in seen:
                continue
            seen.add(k)
            m["p"].append([p["map"], round(p["x"], 1), round(p["y"], 1), 1 if p.get("fate") else 0])
            if p.get("zoneid"):
                m["z"].add(int(p["zoneid"]))
            if p.get("level") and not m["l"]:
                m["l"] = str(p["level"])
        # keep a spread of points, not just the first ones
        if len(m["p"]) > MAX_POINTS:
            step = len(m["p"]) / MAX_POINTS
            m["p"] = [m["p"][int(i * step)] for i in range(MAX_POINTS)]

    result = {
        "mobs": {str(k): {"l": v["l"], "z": sorted(v["z"]), "p": v["p"]} for k, v in mobs.items()},
        "items": {str(k): sorted(v) for k, v in items.items()},
    }
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(result, f, separators=(",", ":"))
    with_pos = sum(1 for v in mobs.values() if v["p"])
    print(f"garland mobs with drops {n_g}, teamcraft {n_t}; mobs {len(mobs)} ({with_pos} with positions); items {len(items)}")


if __name__ == "__main__":
    main()
