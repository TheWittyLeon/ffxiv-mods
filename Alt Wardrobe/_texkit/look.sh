#!/bin/bash
# look.sh <project _work> <scratch> <hide for coat off>: textured check pictures, two sheets
TK="$(cygpath -m "$(cd "$(dirname "$0")" && pwd)")"; P=$1; S=$2; H="$3"; B="/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"
r(){ "$B" -b $1 -P "$P/render.py" -- "${@:2}" 2>&1 | grep Error; }
for w in miqote lalafell; do F=$S/t_$w.blend; if [ $w = miqote ]; then z=.90; s=1.95; c=1.25; d=.80; else z=.47; s=1.08; c=.55; d=.46; fi
r $F $S/${w}_ta.png 700x1000 front,qb $z $s & r $F $S/${w}_tb.png 700x1000 front,qb $z $s "$H" & r $F $S/${w}_tc.png 1000x1000 q,back $c $d "Tail guide" & done; wait
python - $S <<'P'
import sys
from PIL import Image
S=sys.argv[1]
for w in("miqote","lalafell"):
    o=Image.new("RGB",(2800,2000))
    for k,p in(("a",(0,0)),("b",(1400,0)),("c",(0,1000))):o.paste(Image.open(f"{S}/{w}_t{k}.png").convert("RGB"),p)
    o.crop((0,0,2800,2000)).save(f"{S}/{w}_t.png")
P
