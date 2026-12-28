B="/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"; S=$1; T="Tail guide,Tail guide core"
z(){ "$B" -b "$1" -P render.py -- $S/$2.png 700x700 $3 $4 $5 "$6" 2>&1 | grep -E "Error"; }
M="../Winter Prince v3 - Miqote TBSE-X.blend"; L="../Winter Prince v3 - Lalafell FluxHD2.blend"
z "$M" z1 q,front 1.08 .42 "$T" & z "$L" z2 q,front .44 .32 "$T" & z "$M" z3 back,qb .62 .95 "$T" &
P(){ "$B" -b $S/v_$1.blend -P render.py -- $S/$2.png 700x700 $3 $4 $5 "$T" 2>&1 | grep Error; }
P lalafell_sitting z4 q,front .40 .42 & P miqote_sitting z5 q,front .92 .66 & P miqote_running z6 qb,left 1.1 1.1 & wait
cd $S; python -c "
from PIL import Image
o=Image.new('RGB',(2800,2100));[o.paste(Image.open(f'z{i+1}.png').convert('RGB'),(1400*(i//3),700*(i%3))) for i in range(6)];o.save('z.png')"
