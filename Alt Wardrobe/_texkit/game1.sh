#!/bin/bash
# game1.sh <project _work> <blend stem> <scratch>: geometry dump and game textures, both bodies at once (the .mdl step is mkgame.py, one at a time)
TK="$(cygpath -m "$(cd "$(dirname "$0")" && pwd)")"; P="$(cygpath -m "$(cd "$1" && pwd)")"; N="$2"; S=$3; B="/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"; rm -f "$P"/game/*/skin_*.npz
for q in "miqote:Miqote TBSE-X" "lalafell:Lalafell FluxHD2"; do w=${q%%:*}; "$B" -b "$P/../$N textured - ${q#*:}.blend" -P "$TK/export3.py" -- "$P" $w 2>&1 | grep -E "PIECE|SKIN|skin|none left|Error|line [0-9]|DONE" | cut -c1-230 & python "$TK/mktex.py" "$P" $w 2>&1 | tail -9 & done; wait
