#!/bin/bash
B="/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"; w=$1; S=$2; O="../renders v3"; mkdir -p "$O"
bash go3.sh $w $S sculpt; if [ $w = miqote ]; then F="../Neku v3.2 - Miqote TBSE-X.blend"; n=Miqote; tz=.92; sc=2.08; else F="../Neku v3.2 - Lalafell FluxHD2.blend"; n=Lalafell; tz=.475; sc=1.05; fi
bash pose3.sh $w $S & "$B" -b "$F" -P poses3.py -- $w $S rest,a=22,a=28 2>&1 | grep -E "POKE|CHECKED|Error|line " &
i(){ "$B" -b "$F" -P render.py -- "$O/$n - $1.png" 1300x2000 $2 $tz $sc >/dev/null 2>&1; }
i front front & wait; i side left & i back back & wait; i three-quarter q & i "three-quarter back" qb & wait
