#!/bin/bash
B="/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"; w=$1; S=$2; if [ $w = miqote ]; then F="../Neku v3.2 - Miqote TBSE-X.blend"; tz=.88; sc=1.95; else F="../Neku v3.2 - Lalafell FluxHD2.blend"; tz=.45; sc=1.05; fi
one(){ "$B" -b "$F" -P poses3.py -- $w $S $1 2>&1 | grep -E "POKE|CHECKED|Error|line "; "$B" -b $S/p_${w}_$1.blend -P render.py -- $S/p_${w}_$1.png ${3:-900x1100} $2 $tz $sc >/dev/null 2>&1; }
one idle front,q $3 & one armsdown front,qb $3 & one legup front,q2 $3 & wait
one sitting q,left $3 & one running q2,left $3 & wait
