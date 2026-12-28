#!/bin/bash
# pose.sh <scratch>: pose tests of both bodies, all poses at once, contact sheets
B="/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"; S=$1
one(){ if [ $1 = miqote ]; then F="../Grunge Flannel v1 - Miqote TBSE-X.blend"; tz=.90; sc=1.95; else F="../Grunge Flannel v1 - Lalafell FluxHD2.blend"; tz=.47; sc=1.08; fi
"$B" -b "$F" -P poses.py -- $1 $S $2 2>&1 | grep -E "POKE.*worst|BURY.*worst|STRETCH|CROSS.* [1-9][0-9]* pairs|Error|line [0-9]"
"$B" -b $S/v_$1_$2.blend -P render.py -- $S/v_$1_$2_a.png 500x700 $3 $tz $sc >/dev/null 2>&1; "$B" -b $S/v_$1_$2.blend -P render.py -- $S/v_$1_$2_b.png 500x700 $3 $tz $sc "Fox Haori,+Fox Shirt" >/dev/null 2>&1; }
for w in ${2:-miqote lalafell}; do one $w idle front,qb & one $w legup q,left & one $w sitting q,left & one $w running q2,left & done; wait
cd $S; python -c "
from PIL import Image
for w in '${2:-miqote lalafell}'.split():
    o=Image.new('RGB',(2000,2800))
    for i,k in enumerate(('idle','running','sitting','legup')):
        for j,l in enumerate('ab'):o.paste(Image.open(f'v_{w}_{k}_{l}.png').convert('RGB'),(1000*j,700*i))
    o.save(f'{w}_poses.png')"
