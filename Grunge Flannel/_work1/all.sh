#!/bin/bash
# all.sh <scratch> : shape -> unwrap and shading -> painting -> preview sheets
B="/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"; S=$1
bash go.sh $S | grep -E "Error|line|with"
uv(){ "$B" -b "../Grunge Flannel v1 - $2.blend" -P uvbake.py -- $1 2>&1 | grep -E "Error|line [0-9]|DONE"; }
uv miqote "Miqote TBSE-X" & uv lalafell "Lalafell FluxHD2" & wait
for w in miqote lalafell; do for k in haori shirt,tee pants,shoes,socks,pend; do python paint.py $w $k 2>&1 | tail -4 & done; done; wait
bash tex.sh $S
