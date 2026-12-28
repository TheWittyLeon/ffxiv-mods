#!/bin/bash
# shape.sh <project _work> <blend stem> <scratch> [hide]: build both bodies, contact sheets <who>_1.png
B="/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"; cd "$1"; N="$2"; S=$3; H="${4:-none}"
one(){ w=$1; if [ $w = miqote ]; then F="../$N - Miqote TBSE-X.blend"; z=.93; s=2.0; c=1.35; d=.95; e=.30; f=.75; else F="../$N - Lalafell FluxHD2.blend"; z=.50; s=1.14; c=.68; d=.68; e=.17; f=.42; fi
"$B" -b scene_$w.blend -P build.py -- $w > $S/log_$w.txt 2>&1; grep -E "Error|line [0-9]+|TRIS|DONE" $S/log_$w.txt | tail -25; grep -q DONE $S/log_$w.txt || { echo FAILED $w; rm -f $S/${w}_1.png; return; }
r(){ "$B" -b "$F" -P render.py -- "$@" 2>&1 | grep -E "Error"; }
r $S/${w}_a.png 640x960 front,q,left,qb $z $s $H & r $S/${w}_b.png 640x640 front,q2,left,back $c $d $H & r $S/${w}_c.png 640x640 front,q2,left,back $e $f $H & wait
python - $S $w <<'P'
import sys
from PIL import Image
S,w=sys.argv[1:];o=Image.new("RGB",(2560,2240));y=0
for k in "abc":i=Image.open(f"{S}/{w}_{k}.png").convert("RGB");o.paste(i,(0,y));y+=i.size[1]
o.save(f"{S}/{w}_1.png")
P
}
for w in ${WH:-miqote lalafell}; do one $w & done; wait
! grep -L DONE $(for w in ${WH:-miqote lalafell}; do echo $S/log_$w.txt; done) | grep -q .
