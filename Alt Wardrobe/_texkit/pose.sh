#!/bin/bash
# pose.sh <project _work> <blend stem> <scratch>: five poses, both bodies; sheets <who>_poses.png
TK="$(cygpath -m "$(cd "$(dirname "$0")" && pwd)")"; B="/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"; cd "$1"; P="$(cygpath -m "$PWD")"; N="$2"; S=$3
one(){ if [ $1 = miqote ]; then F="../$N - Miqote TBSE-X.blend"; tz=.92; sc=2.0; else F="../$N - Lalafell FluxHD2.blend"; tz=.49; sc=1.12; fi
"$B" -b "$F" -P "$TK/poses.py" -- "$P" $1 $S $2 2>&1 | grep -E "POKE.*worst|STRETCH|CROSS|Error|line [0-9]" | cut -c1-230
"$B" -b $S/v_$1_$2.blend -P render.py -- $S/v_$1_$2_a.png 700x1000 $3 $tz $sc >/dev/null 2>&1; }
for w in miqote lalafell; do for q in idle:q,left,qb running:q2,left,qb sitting:q,left,qb legup:q,left,qb armsup:q,left,qb; do one $w ${q%%:*} ${q##*:} & done; wait; done
cd $S; python -c "
from PIL import Image
for w in ('miqote','lalafell'):
    o=Image.new('RGB',(4200,3000),(143,145,150))
    for i,k in enumerate(('idle','running','sitting','legup','armsup')):o.paste(Image.open(f'v_{w}_{k}_a.png').convert('RGB'),(2100*(i%2),1000*(i//2)))
    o.save(f'{w}_poses_full.png');o.resize((2100,1500)).save(f'{w}_poses.png')"
