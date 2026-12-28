"""Download Garland Tools mob docs (name, level, zone, drops) into a cache folder.

Usage: python fetch_garland.py <cache_dir>
Re-running skips mobs already cached. Uses a few threads to stay polite.
"""
import json
import os
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

BASE = "https://www.garlandtools.org/db/doc"
UA = {"User-Agent": "DropBuddy-databuild/0.1"}


def get(url, tries=4):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            if i == tries - 1:
                raise
            time.sleep(2 * (i + 1))


def main():
    cache = sys.argv[1]
    os.makedirs(os.path.join(cache, "mob"), exist_ok=True)
    browse_path = os.path.join(cache, "browse_mob.json")
    if not os.path.exists(browse_path):
        with open(browse_path, "wb") as f:
            f.write(get(f"{BASE}/browse/en/2/mob.json"))
    mobs = json.load(open(browse_path, encoding="utf-8"))["browse"]
    todo = [m["i"] for m in mobs if not os.path.exists(os.path.join(cache, "mob", f"{m['i']}.json"))]
    print(f"{len(mobs)} mobs, {len(todo)} to fetch", flush=True)

    done = 0

    def one(mid):
        nonlocal done
        try:
            data = get(f"{BASE}/mob/en/2/{mid}.json")
            with open(os.path.join(cache, "mob", f"{mid}.json"), "wb") as f:
                f.write(data)
        except Exception as e:  # noqa: BLE001
            print(f"fail {mid}: {e}", flush=True)
        done += 1
        if done % 250 == 0:
            print(f"{done}/{len(todo)}", flush=True)

    with ThreadPoolExecutor(max_workers=6) as ex:
        list(ex.map(one, todo))
    print("done", flush=True)


if __name__ == "__main__":
    main()
