#!/bin/bash
# shapepics.sh <project _work> <blend stem> <scratch> <page image prefix> ["<second set hide list>"]: page pictures
B="/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"; cd "$1"; N="$2"; S=$3; PX=$4; H="$5"; mkdir -p ../renders
for w in miqote lalafell; do if [ $w = miqote ]; then F="../$N - Miqote TBSE-X.blend"; z=.93; s=1.98; c=1.42; d=.80; h=.27; e=.66; else F="../$N - Lalafell FluxHD2.blend"; z=.50; s=1.12; c=.72; d=.56; h=.15; e=.38; fi
"$B" -b "$F" -P render.py -- "$S/p_$w.png" 700x1000 front,q,left,back $z $s >/dev/null 2>&1 & "$B" -b "$F" -P render.py -- "$S/c_$w.png" 900x900 front,q,back $c $d >/dev/null 2>&1 &
if [ -n "$H" ]; then "$B" -b "$F" -P render.py -- "$S/n_$w.png" 700x1000 front,q,left,back $z $s "$H" >/dev/null 2>&1 & else "$B" -b "$F" -P render.py -- "$S/n_$w.png" 900x900 front,q,left $h $e >/dev/null 2>&1 & fi; done; wait
python - "$S" $PX "/e/custom14mods/Alt Wardrobe/page/img" <<'P'
import sys
from PIL import Image
S,px,out=sys.argv[1:]
for w in("miqote","lalafell"):
    for a,k in(("p",1),("n",2),("c",3)):
        i=Image.open(f"{S}/{a}_{w}.png").convert("RGB");i.save(f"../renders/{w} {k}.jpg",quality=90);i.resize((1800,round(1800*i.size[1]/i.size[0]))).save(f"{out}/{px}_{w}_{k}.jpg",quality=86)
    i=Image.open(f"{S}/{w}_poses_full.png").convert("RGB");i.save(f"../renders/{w} 4 poses.jpg",quality=88);i.resize((2100,1500)).save(f"{out}/{px}_{w}_4.jpg",quality=84)
P
