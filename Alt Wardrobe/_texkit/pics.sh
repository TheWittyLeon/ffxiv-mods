#!/bin/bash
# pics.sh <project _work> <scratch> <hide list for coat off> <out folder>: textured pictures, all poses, both bodies
P="$1"; S=$2; H="$3"; O="$4"; mkdir -p "$O" $S/tx; B="/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"; TK="$(cygpath -m "$(cd "$(dirname "$0")" && pwd)")"; cd "$P"; if [ -f poses.py ]; then PO=poses.py; PA=; else PO="$TK/poses.py"; PA="$(cygpath -m "$PWD")"; fi      # newer projects use the shared poses with their check.py
r(){ "$B" -b "$1" -P render.py -- "${@:2}" 2>&1 | grep Error; }
for w in miqote lalafell; do for k in idle running sitting legup armsup; do "$B" -b $S/t_$w.blend -P "$PO" -- $PA $w $S/tx $k 2>&1 | grep -E "POKE.*worst|Error|line [0-9]" | cut -c1-120 & done; wait; done
for w in miqote lalafell; do F=$S/t_$w.blend; if [ $w = miqote ]; then z=.90; s=1.95; c=1.30; d=.62; else z=.47; s=1.08; c=.58; d=.42; fi
r $F $S/tx/p_$w.png 800x1150 front,q,left,back $z $s & r $F $S/tx/n_$w.png 800x1150 front,q,left,back $z $s "$H" & r $F $S/tx/c_$w.png 1100x1100 front,q,back $c $d "Tail guide" & wait
for k in idle running sitting legup armsup; do v=q,left,qb; [ $k = running ] && v=q2,left,qb; r $S/tx/v_${w}_$k.blend $S/tx/v_${w}_$k.png 700x1000 $v $z $s & done; wait; done
python - "$S/tx" "$O" <<'Q'
import sys
from PIL import Image
S,O=sys.argv[1:]
for w in("miqote","lalafell"):
    for a,b in(("p","1 coat on"),("n","2 coat off"),("c","3 close")):Image.open(f"{S}/{a}_{w}.png").convert("RGB").save(f"{O}/{w} {b}.jpg",quality=92)
    o=Image.new("RGB",(4200,3000),(143,145,150))
    for i,k in enumerate(("idle","running","sitting","legup","armsup")):o.paste(Image.open(f"{S}/v_{w}_{k}.png").convert("RGB"),(2100*(i%2),1000*(i//2)))
    o.save(f"{O}/{w} 4 poses.jpg",quality=90)
Q
