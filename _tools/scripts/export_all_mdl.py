"""Export every .mdl referenced by a Penumbra mod's meta.json to FBX via a writable ConsoleTools copy.

Usage: python export_all_mdl.py <mod_dir> <out_dir>
Output layout: <out_dir>/<group>/<option>/<game_file_name>.fbx  plus index.csv
"""
import csv, json, os, re, subprocess, sys

CT_DIR = r"E:\custom14mods\_tools\TexTools"
CT = os.path.join(CT_DIR, "ConsoleTools.exe")


def safe(s):
    return re.sub(r'[<>:"/\\|?*]+', "_", s).strip(" .") or "_"


def options(meta, mod_dir):
    dm = os.path.join(mod_dir, "default_mod.json")
    if os.path.exists(dm):
        with open(dm, encoding="utf-8-sig") as f:
            yield "_default", "_default", json.load(f).get("Files", {})
    for g in meta.get("Groups", []):
        for o in g.get("Options", []):
            yield g["Name"], o["Name"], o.get("Files", {}) or {}


def main(mod_dir, out_dir):
    with open(os.path.join(mod_dir, "meta.json"), encoding="utf-8-sig") as f:
        meta = json.load(f)
    os.makedirs(out_dir, exist_ok=True)
    done, rows = {}, []
    for gname, oname, files in options(meta, mod_dir):
        for game_path, rel in files.items():
            if not game_path.endswith(".mdl"):
                continue
            src = os.path.join(mod_dir, rel)
            dest = os.path.join(out_dir, safe(gname), safe(oname), os.path.basename(game_path)[:-4] + ".fbx")
            key = (src.lower(), game_path)
            status = "ok"
            if key in done:
                status = "dup-of:" + done[key]
            elif not os.path.exists(src):
                status = "missing-source"
            else:
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                r = subprocess.run([CT, "/unwrap", src, dest, game_path], cwd=CT_DIR,
                                   capture_output=True, text=True, errors="replace")
                if not os.path.exists(dest):
                    status = "FAIL: " + (r.stdout + r.stderr).strip().splitlines()[-1][:200] if (r.stdout + r.stderr).strip() else "FAIL"
                done[key] = os.path.relpath(dest, out_dir)
            rows.append([gname, oname, game_path, rel, os.path.relpath(dest, out_dir), status])
            print(status[:60], "|", gname, "/", oname, "|", game_path, flush=True)
    with open(os.path.join(out_dir, "index.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["group", "option", "game_path", "source", "fbx", "status"])
        w.writerows(rows)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
