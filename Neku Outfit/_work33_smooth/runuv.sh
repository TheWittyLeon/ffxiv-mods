S="C:/Users/TheWi/AppData/Local/Temp/claude/s/935004673531/scratchpad"; B="/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"; w=$1; n="Miqote TBSE-X"; [ $w = lalafell ] && n="Lalafell FluxHD2"
"$B" -b "../Neku v3.2 - $n.blend" -P uvbake.py -- $w > $S/uv_$w.txt 2>&1; grep -E "Error|line [0-9]|UV|SHOE|GPU|BAKE|DONE|cpu" $S/uv_$w.txt | head -40
