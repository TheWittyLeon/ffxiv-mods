#!/bin/bash
# go.sh <scratch> [who..]: build and make contact sheets
B="/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"; S=$1; shift; WH=${@:-miqote lalafell}
one(){ w=$1; if [ $w = miqote ]; then F="../Edward v5 - Miqote TBSE-X.blend"; z=.90; s=1.95; c=1.25; d=.85; else F="../Edward v5 - Lalafell FluxHD2.blend"; z=.47; s=1.08; c=.55; d=.50; fi
"$B" -b scene_$w.blend -P build.py -- $w > $S/log_$w.txt 2>&1; grep -E "Error|line [0-9]+|TRIS|DONE" $S/log_$w.txt | tail -25; grep -q DONE $S/log_$w.txt || return
r(){ "$B" -b "$F" -P render.py -- "$@" 2>&1 | grep -E "Error"; }
r $S/${w}_a.png 640x960 front,q,left,qb $z $s & r $S/${w}_b.png 640x960 front,q,left,qb $z $s "Edward Coat,Edward Jacket under coat,Edward Top under coat,+Edward Jacket,+Edward Top" & r $S/${w}_c.png 640x640 front,q,left,back $c $d & wait
python - $S $w <<'P'
import sys
from PIL import Image
S,w=sys.argv[1:];o=Image.new("RGB",(2560,2560));y=0
for k in "abc":i=Image.open(f"{S}/{w}_{k}.png").convert("RGB");o.paste(i,(0,y));y+=i.size[1]
o.resize((1800,1800)).save(f"{S}/{w}_1.png")
P
}
for w in $WH; do one $w & done; wait
