#!/bin/bash
# tex.sh <scratch> : preview scenes with the painted textures, contact sheets
B="/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"; S=$1; H="Fox Haori,+Fox Shirt"
one(){ w=$1; n="$2"; F=$S/t_$w.blend; if [ $w = miqote ]; then z=.90; s=1.95; c=1.22; d=.80; e=.98; else z=.47; s=1.08; c=.55; d=.46; e=.42; fi
"$B" -b "../Grunge Flannel v1 textured - $n.blend" -P tview.py -- $w $F 2>&1 | grep -E "Error|line [0-9]"
r(){ "$B" -b $F -P render.py -- "$@" 2>&1 | grep Error; }
r $S/${w}_ta.png 640x960 front,q,left,qb $z $s "Tail guide" & r $S/${w}_tb.png 640x960 front,q,left,qb $z $s "$H,Tail guide" & r $S/${w}_tc.png 1280x1100 front,back $c $d "Tail guide" & r $S/${w}_td.png 1280x1100 front,q $c $d "$H,Tail guide" & wait; }
one miqote "Miqote TBSE-X" & one lalafell "Lalafell FluxHD2" & wait
cd $S; python -c "
from PIL import Image
for w in('miqote','lalafell'):
    o=Image.new('RGB',(2560,1920))
    for i,k in enumerate('ab'):o.paste(Image.open(f'{w}_t{k}.png').convert('RGB'),(0,960*i))
    o.save(f'{w}_t1.png')"
