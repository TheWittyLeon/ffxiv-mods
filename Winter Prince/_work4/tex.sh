#!/bin/bash
# tex.sh <scratch> [uv] : (uv+bake,) paint, preview scenes, contact sheets
B="/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"; S=$1; T="Tail guide,Tail guide core"
one(){ w=$1; n="$2"; [ $w = miqote ] && set -- "$1" "$2" .92 1.95 1.32 .72 1.0 .9 || set -- "$1" "$2" .485 1.05 .62 .46 .40 .46; F=$S/t_$w.blend
[ -n "$UV" ] && "$B" -b "../Winter Prince v3 - $n.blend" -P uvbake.py -- $w 2>&1 | grep -E "^UV [ml].*gloves|DONE|STRIP|Error|line [0-9]"
for k in coat pants,gloves,fur,circlet boots cape; do python paint.py $w $k 2>&1 | tail -4 & done; wait
"$B" -b "../Winter Prince v3 textured - $n.blend" -P tview.py -- $w $F 2>&1 | grep -E "Error|line [0-9]"
r(){ "$B" -b $F -P render.py -- "$@" 2>&1 | grep Error; }
r $S/${w}_a.png 800x1200 front,q $3 $4 & r $S/${w}_b.png 800x1200 left,back $3 $4 "$T" & r $S/${w}_c.png 800x800 front,q2 $5 $6 & r $S/${w}_d.png 800x800 front,qb $7 $8 "$T" & wait; }
one miqote "Miqote TBSE-X" .92 1.95 1.40 .60 .42 .80 & one lalafell "Lalafell FluxHD2" .485 1.05 .66 .40 .18 .42 & wait
cd $S; python -c "
from PIL import Image
for w in('miqote','lalafell'):
    a=[Image.open(f'{w}_{k}.png').convert('RGB') for k in 'abcd'];o=Image.new('RGB',(3200,2000));o.paste(a[0],(0,0));o.paste(a[1],(1600,0));o.paste(a[2],(0,1200));o.paste(a[3],(1600,1200));o.save(f'{w}_tsheet.png')"
