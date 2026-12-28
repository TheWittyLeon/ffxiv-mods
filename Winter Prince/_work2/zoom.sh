B="/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"; S=$1; T="Tail guide,Tail guide core"
z(){ "$B" -b "$1" -P render.py -- $S/$2.png 700x700 $3 $4 $5 "$6" 2>&1 | grep -E "Error"; }
M="../Winter Prince v0.1 - Miqote TBSE-X.blend"; L="../Winter Prince v0.1 - Lalafell FluxHD2.blend"
z "$M" z1 q,left .27 .62 "$T" & z "$M" z2 q,left 1.66 .34 "$T" & z "$M" z3 front,low .85 .45 "Prince Coat,Prince Cape,$T" & z "$L" z4 q,left .10 .30 "$T" & z "$L" z5 q,left .82 .36 "$T" & z "$L" z6 back,qb .60 .42 "$T" & wait
cd $S; python -c "
from PIL import Image
o=Image.new('RGB',(2800,2100));[o.paste(Image.open(f'z{i+1}.png').convert('RGB'),(1400*(i//3),700*(i%3))) for i in range(6)];o.save('z.png')"
