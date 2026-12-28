#!/bin/bash
# ears2.sh <who> <hair> <normal|xl> <scratch>
B="/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"; w=$1; h=$2; k=$3; S=$4; t=${w}_${h}_$k
if [ $w = miqote ]; then F="../Neku v2 - Miqote TBSE-X.blend"; z=1.68; s=.46; tz=.92; sc=2.08; else F="../Neku v2 - Lalafell FluxHD2.blend"; z=.85; s=.42; tz=.485; sc=1.08; fi
"$B" -b "$F" -P earscene.py -- $w $h $k $S/e_$t.blend 2>&1 | grep -E "TRY|CLASH|COWL|Error|line "
r(){ "$B" -b $S/e_$t.blend -P render.py -- $S/$1 "${@:2}" >/dev/null 2>&1; }
r e_${t}_head.png 1000x1000 front,q,left $z $s & r e_${t}_old.png 1000x1000 front,q $z $s "Neku Headphones (cat ears),+Neku Headphones" &
[ $h$k = 0107normal ] && r e_${t}_full.png 1300x2000 front,q,left,back $tz $sc & wait
