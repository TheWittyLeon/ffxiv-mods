#!/bin/bash
# go.sh <scratch> [who..]: build and make contact sheets
B="/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"; S=$1; shift; WH=${@:-miqote lalafell}
one(){ w=$1; if [ $w = miqote ]; then F="../Grunge Flannel v1 - Miqote TBSE-X.blend"; z=.90; s=1.95; c=1.25; d=.85; f=.22; g=.62; else F="../Grunge Flannel v1 - Lalafell FluxHD2.blend"; z=.47; s=1.08; c=.55; d=.50; f=.09; g=.32; fi
"$B" -b scene_$w.blend -P build.py -- $w > $S/log_$w.txt 2>&1; grep -E "Error|line [0-9]+|TRIS|DONE" $S/log_$w.txt | tail -25; grep -q DONE $S/log_$w.txt || return
r(){ "$B" -b "$F" -P render.py -- "$@" 2>&1 | grep -E "Error"; }
r $S/${w}_a.png 640x960 front,q,left,qb $z $s & r $S/${w}_b.png 640x960 front,q,left,qb $z $s "Fox Haori,+Fox Shirt" & r $S/${w}_c.png 640x640 front,q $c $d & r $S/${w}_d.png 640x640 front,q $c $d "Fox Haori,+Fox Shirt" & r $S/${w}_e.png 640x640 q,left $f $g & r $S/${w}_f.png 640x640 front,qb $c $d "Fox Haori" & wait
python - $S $w <<'P'
import sys
from PIL import Image
S,w=sys.argv[1:];I=lambda k:Image.open(f"{S}/{w}_{k}.png").convert("RGB");o=Image.new("RGB",(2560,1920));o.paste(I("a"),(0,0));o.paste(I("b"),(0,960));o.save(f"{S}/{w}_1.png");o=Image.new("RGB",(2560,1280));o.paste(I("c"),(0,0));o.paste(I("d"),(1280,0));o.paste(I("e"),(0,640));o.paste(I("f"),(1280,640));o.save(f"{S}/{w}_2.png")
P
}
for w in $WH; do one $w & done; wait
