# try.sh <tag> [opts] : weights -> poses -> cuts -> sheet
S="C:/Users/TheWi/AppData/Local/Temp/claude/s/935004673531/scratchpad"; B="/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"; T=$S/x/$1; mkdir -p $T; shift
one(){ w=$1; shift; "$B" -b $S/w/g_$w.blend -P rigfix.py -- $w $T/r_$w.npz "$@" 2>&1 | grep -E "RIG|Error|line [0-9]"; "$B" -b $T/r_$w.blend -P poses3.py -- $w $T idle,legup,sitting,running 2>&1 | grep -E "POKE.*Shorts|Error|line [0-9]"; t=".95 .95"; [ $w = lalafell ] && t=".42 .62"
for p in idle legup sitting running; do ("$B" -b $T/p_${w}_$p.blend -P cut.py 2>&1 | grep CUT; [ -z "$FAST" ] && "$B" -b $T/p_${w}_$p.blend -P render.py -- $T/${w}_$p.png 600x600 front,left,q2,back $t >/dev/null 2>&1) & done; wait; }
one miqote $M "$@" & one lalafell $L "$@" & wait
[ -z "$FAST" ] && python -c "
import sys
from PIL import Image
for w in('miqote','lalafell'):
    o=Image.new('RGB',(2400,1800));[o.paste(Image.open(f'$T/{w}_{p}.png').convert('RGB'),(0,600*j)) for j,p in enumerate(('legup','sitting','running'))];o.resize((2000,1500)).save(f'$T/{w}.png')"
