#!/bin/bash
# final.sh <scratch> : pose copies + final pictures into ../renders
B="/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"; S=$1; O="../renders v2 shape"; mkdir -p "$O"; T="Tail guide,Tail guide core"
who(){ w=$1; if [ $w = miqote ]; then F="../Winter Prince v2 shape - Miqote TBSE-X.blend"; n=miqote; tz=.90; sc=1.95; cz=1.44; cs=.62; hz=1.70; else F="../Winter Prince v2 shape - Lalafell FluxHD2.blend"; n=lalafell; tz=.47; sc=1.08; cz=.655; cs=.40; hz=.84; fi
r(){ "$B" -b "$1" -P render.py -- "$2" $3 $4 $5 $6 2>&1 | grep -E "Error|SAVED"; }
r "$F" "$O/$n 1 front.png" 1200x1600 front $tz $sc
r "$F" "$O/$n 2 side.png" 1200x1600 left $tz $sc
r "$F" "$O/$n 3 back.png" 1200x1600 back $tz $sc
r "$F" "$O/$n 4 collar and clasp.png" 1400x1400 front $cz $cs
"$B" -b "$F" --python-expr "import bpy;bpy.data.objects['Optional circlet'].hide_render=False" -P render.py -- "$O/$n 9 optional circlet.png" 1400x1000 q,left $hz $cs "$T" 2>&1 | grep -E "Error|SAVED"
i=5; for k in "idle q,qb" "running q2,qb" "sitting q,left" "legup q,left"; do set -- $k; "$B" -b "$F" -P poses.py -- $w $S $1 2>&1 | grep -E "Error|POKE.*worst|CROSS.* [1-9][0-9]* pairs"; r $S/v_${w}_$1.blend "$O/$n $i $1.png" 1100x1450 $2 $tz $sc; i=$((i+1)); done; }
who miqote & who lalafell & wait
