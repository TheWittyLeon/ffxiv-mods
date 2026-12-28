#!/bin/bash
B="/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"; S=$1; SZ=${2:-650x850}
one(){ if [ $1 = miqote ]; then F="../Winter Prince v2 shape - Miqote TBSE-X.blend"; tz=.90; sc=1.95; else F="../Winter Prince v2 shape - Lalafell FluxHD2.blend"; tz=.47; sc=1.08; fi
"$B" -b "$F" -P poses.py -- $1 $S $2 2>&1 | grep -E "POKE.*worst|CROSS|Error|line [0-9]"; "$B" -b $S/v_$1_$2.blend -P render.py -- $S/v_$1_$2.png $SZ $3 $tz $sc >/dev/null 2>&1; }
for w in miqote lalafell; do one $w idle front,qb & one $w legup q,left & one $w sitting q,left & one $w running q2,qb & done; wait
cd $S; python -c "
from PIL import Image
for w in('miqote','lalafell'):
    a=[Image.open(f'v_{w}_{k}.png').convert('RGB') for k in('idle','running','sitting','legup')];W,H=a[0].size;o=Image.new('RGB',(2*W,2*H));[o.paste(x,(W*(i%2),H*(i//2))) for i,x in enumerate(a)];o.save(f'{w}_poses.png')"
