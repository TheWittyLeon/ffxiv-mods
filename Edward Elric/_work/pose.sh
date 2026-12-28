#!/bin/bash
# pose.sh <scratch> [who..]
B="/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"; S=$1; shift; WH=${@:-miqote lalafell}
one(){ if [ $1 = miqote ]; then F="../Edward v5 - Miqote TBSE-X.blend"; tz=.90; sc=1.95; else F="../Edward v5 - Lalafell FluxHD2.blend"; tz=.47; sc=1.08; fi
"$B" -b "$F" -P poses.py -- $1 $S $2 2>&1 | grep -E "POKE.*worst|STRETCH|CROSS|Error|line [0-9]"
"$B" -b $S/v_$1_$2.blend -P render.py -- $S/v_$1_$2_a.png 700x1000 $3 $tz $sc >/dev/null 2>&1; }
for w in $WH; do for q in idle:q,left,qb running:q2,left,qb sitting:q,left,qb legup:q,left,qb armsup:q,left,qb; do one $w ${q%%:*} ${q##*:} & done; wait; done
cd $S; python -c "
import sys
from PIL import Image
for w in '$WH'.split():
    o=Image.new('RGB',(4200,3000),(143,145,150))
    for i,k in enumerate(('idle','running','sitting','legup','armsup')):o.paste(Image.open(f'v_{w}_{k}_a.png').convert('RGB'),(2100*(i%2),1000*(i//2)))
    o.save(f'{w}_poses_full.png');o.resize((2100,1500)).save(f'{w}_poses.png')"
