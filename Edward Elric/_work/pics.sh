#!/bin/bash
# pics.sh <scratch>: shape pictures for the page
B="/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"; S=$1; mkdir -p "../renders v3"
for w in miqote lalafell; do if [ $w = miqote ]; then F="../Edward v5 - Miqote TBSE-X.blend"; z=.90; s=1.95; c=1.42; d=.60; else F="../Edward v5 - Lalafell FluxHD2.blend"; z=.47; s=1.08; c=.66; d=.42; fi
"$B" -b "$F" -P render.py -- "$S/p_$w.png" 700x1000 front,q,left,back $z $s >/dev/null 2>&1 & "$B" -b "$F" -P render.py -- "$S/n_$w.png" 700x1000 front,q,left,back $z $s "Edward Coat,Edward Jacket under coat,Edward Top under coat,+Edward Jacket,+Edward Top" >/dev/null 2>&1 & "$B" -b "$F" -P render.py -- "$S/c_$w.png" 900x900 front,q,back $c $d >/dev/null 2>&1 & done; wait
python - "$S" <<'P'
import sys
from PIL import Image
S=sys.argv[1]
for w in("miqote","lalafell"):
    for a,b in(("p","1 coat on"),("n","2 coat off"),("c","3 close")):Image.open(f"{S}/{a}_{w}.png").convert("RGB").save(f"../renders v3/{w} {b}.jpg",quality=90)
    Image.open(f"{S}/{w}_poses_full.png").convert("RGB").save(f"../renders v3/{w} 4 poses.jpg",quality=88)
P
