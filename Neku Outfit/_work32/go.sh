#!/bin/bash
# go.sh <who> <outdir> : build, then render sheets, close-ups and checks at the same time
B="/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"; w=$1; S=$2
if [ $w = miqote ]; then F="../Neku blockout - Miqote TBSE-X.blend"; tz=.93; sc=1.95; hz=1.62; hs=.55; bz=.85; bs=.8; fz=.13; fs=.5; else F="../Neku blockout - Lalafell FluxHD2.blend"; tz=.48; sc=1.05; hz=.80; hs=.42; bz=.33; bs=.5; fz=.075; fs=.33; fi
"$B" -b stage_$w.blend -P build.py -- $w > $S/log_$w.txt 2>&1; grep -E "Error|error|line |TRIS total|DONE" $S/log_$w.txt
grep -q DONE $S/log_$w.txt || exit 1
r(){ "$B" -b "$F" -P render.py -- "$@" >/dev/null 2>&1; }
r $S/${w}_a.png 640x1000 front,q $tz $sc & r $S/${w}_b.png 640x1000 left,back $tz $sc &
(r $S/${w}_c1.png 600x600 q,left $hz $hs; r $S/${w}_c2.png 600x600 q2,low $bz $bs) & (r $S/${w}_c3.png 600x600 q,left $fz $fs; "$B" -b "$F" -P check.py -- rest 2>&1 | grep POKE) & wait
