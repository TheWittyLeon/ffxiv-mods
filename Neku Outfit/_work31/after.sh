# after.sh <who> : skin fix + shirt repaint -> textured scene in game shape
S="C:/Users/TheWi/AppData/Local/Temp/claude/s/935004673531/scratchpad/n"; B="/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"; w=$1; n="Miqote TBSE-X"; [ $w = lalafell ] && n="Lalafell FluxHD2"
"$B" -b "../Neku v3.1 - $n.blend" -P skinfix.py -- $w 2>&1 | grep -E "SKIN|SEAMS|DONE|Error|line [0-9]"; [ -n "$PAINT" ] && python paint.py $w top
"$B" -b "../Neku v3.1 textured - $n.blend" -P export3.py -- $w 2>&1 | grep -E "SKIN|skin|DONE|Error|line [0-9]" &
"$B" -b "../Neku v3.1 textured - $n.blend" -P tview.py -- $w $S/t_$w.blend 2>&1 | grep -E "Error|line [0-9]" & wait
if [ $w = miqote ]; then "$B" -b $S/t_miqote.blend -P gameshape.py -- $S/g_miqote.blend 2>&1 | grep -E "RES|Error"; else cp -f $S/t_lalafell.blend $S/g_lalafell.blend; fi
