S="C:/Users/TheWi/AppData/Local/Temp/claude/s/935004673531/scratchpad"; B="/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"; w=$1; n="Miqote TBSE-X"; [ $w = lalafell ] && n="Lalafell FluxHD2"
"$B" -b "../Neku v3 - $n.blend" -P uvbake.py -- $w 2>&1 | grep -E "DONE|Error|line [0-9]|UV .*(shorts)"
for k in top shorts shoes belt,phones,player,band; do python paint.py $w $k 2>&1 | grep -E "Error|line" & done
"$B" -b "../Neku v3 textured - $n.blend" -P export3.py -- $w 2>&1 | grep -E "PIECE|OLD|SKIN|skin|none|  \{|DONE|Error|line [0-9]" & wait
"$B" -b "../Neku v3 textured - $n.blend" -P tview.py -- $w $S/t_$w.blend 2>&1 | grep -E "Error|line [0-9]"
