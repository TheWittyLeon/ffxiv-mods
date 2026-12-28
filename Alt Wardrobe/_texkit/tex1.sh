#!/bin/bash
# tex1.sh <project _work> <blend stem> <scratch>: unwrap, shade, paint, preview scene; both bodies at once
TK="$(cygpath -m "$(cd "$(dirname "$0")" && pwd)")"; P="$(cygpath -m "$(cd "$1" && pwd)")"; N="$2"; S=$3; B="/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"
one(){ w=$1; n="$2"; [ -z "$PAINTONLY" ] && { "$B" -b "$P/../$N - $n.blend" -P "$TK/uvbake.py" -- "$P" $w > $S/uv_$w.txt 2>&1; grep -E "^UV|TURNED|Error|line [0-9]|assert|DONE" $S/uv_$w.txt; }
for k in $PIECES; do python "$TK/paint.py" "$P" $w $k > $S/paint_${w}_$k.txt 2>&1 & done; wait
for k in $PIECES; do grep -q MemoryError $S/paint_${w}_$k.txt && { echo "again $w $k"; python "$TK/paint.py" "$P" $w $k > $S/paint_${w}_$k.txt 2>&1; }; tail -4 $S/paint_${w}_$k.txt; done
"$B" -b "$P/../$N textured - $n.blend" -P "$TK/tview.py" -- "$P" $w $S/t_$w.blend 2>&1 | grep -E "Error|line [0-9]"; }
one miqote "Miqote TBSE-X" & one lalafell "Lalafell FluxHD2" & wait
