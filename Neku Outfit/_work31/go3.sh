#!/bin/bash
B="/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"; w=$1; S=$2
if [ $w = miqote ]; then F="../Neku v3.1 - Miqote TBSE-X.blend"; tz=.93; sc=1.95; hz=1.60; hs=.55; bz=.86; bs=.75; fz=.12; fs=.5; else F="../Neku v3.1 - Lalafell FluxHD2.blend"; tz=.48; sc=1.05; hz=.78; hs=.42; bz=.33; bs=.48; fz=.07; fs=.33; fi
"$B" -b stage_$w.blend -P build3.py -- $3 $w > $S/log3_$w.txt 2>&1; grep -E "Error|error|line |TRIS|SCULPT|DONE" $S/log3_$w.txt
grep -q DONE $S/log3_$w.txt || exit 1
r(){ "$B" -b "$F" -P render.py -- "$@" >/dev/null 2>&1; }
r $S/3${w}_a.png 640x1000 front,q $tz $sc & r $S/3${w}_b.png 640x1000 left,back $tz $sc &
(r $S/3${w}_c1.png 700x700 q,qb $hz $hs; r $S/3${w}_c2.png 700x700 q2,qb $bz $bs) & r $S/3${w}_c3.png 700x700 q,left $fz $fs & wait
cd $S; python -c "
from PIL import Image
w='$w';o=Image.new('RGB',(2560,1000))
for i in (0,1):o.paste(Image.open(f'3{w}_{\"ab\"[i]}.png').convert('RGB'),(1280*i,0))
o.save(f'3{w}_ab.png');o=Image.new('RGB',(1400,2100))
for i in (0,1,2):o.paste(Image.open(f'3{w}_c{i+1}.png').convert('RGB'),(0,700*i))
o.save(f'3{w}_c.png')"
