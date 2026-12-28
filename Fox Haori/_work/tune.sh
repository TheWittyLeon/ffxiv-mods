#!/bin/bash
# tune.sh <scratch> <who> <name> <pose..>: one variant, settings from the environment
B="/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"; S=$1; w=$2; n=$3; shift 3; mkdir -p $S/t_$n; export OUTB=$S/t_$n/b.blend
"$B" -b scene_$w.blend -P build.py -- $w 2>&1 | grep -E "Error"
for q in "$@"; do "$B" -b $OUTB -P poses.py -- $w $S/t_$n $q 2>&1 | grep -E "BURY.*worst|STRETCH|Trousers through (Haori|Shirt).*worst|through Trousers.*worst|Error" | sed "s/^/$n /" & done; wait
