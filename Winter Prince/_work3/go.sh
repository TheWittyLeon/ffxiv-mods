#!/bin/bash
# go.sh <scratch> : build both bodies and make contact sheets
B="/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"; S=$1
one(){ w=$1; F=$2; "$B" -b scene_$w.blend -P build.py -- $w > $S/log_$w.txt 2>&1; grep -E "Error|line [0-9]+|TRIS|DONE" $S/log_$w.txt | tail -${LINES_:-25}; grep -q DONE $S/log_$w.txt || return
r(){ "$B" -b "$F" -P render.py -- "$@" >/dev/null 2>&1; }
r $S/${w}_a.png 800x1200 front,q $3 $4 & r $S/${w}_b.png 800x1200 left,back $3 $4 & r $S/${w}_c.png 800x800 front,q2 $5 $6 & r $S/${w}_d.png 800x800 q,qb $7 $8 & wait; }
one miqote "../Winter Prince v2 shape - Miqote TBSE-X.blend" .92 1.95 1.50 .60 .80 .95 &
one lalafell "../Winter Prince v2 shape - Lalafell FluxHD2.blend" .485 1.05 .74 .46 .33 .52 & wait
cd $S; python -c "
from PIL import Image
for w in('miqote','lalafell'):
    try:
        a=[Image.open(f'{w}_{k}.png').convert('RGB') for k in 'abcd'];o=Image.new('RGB',(3200,2000));o.paste(a[0],(0,0));o.paste(a[1],(1600,0));o.paste(a[2],(0,1200));o.paste(a[3],(1600,1200));o.save(f'{w}_sheet.png')
    except Exception as e:print(e)"
