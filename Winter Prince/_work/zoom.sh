B="/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"; S=$1; T="Tail guide,Tail guide core"
z(){ "$B" -b "$1" -P render.py -- $S/$2.png 700x700 $3 $4 $5 "$6" >/dev/null 2>&1; }
M="../Winter Prince - Miqote TBSE-X.blend"; L="../Winter Prince - Lalafell FluxHD2.blend"
z "$M" z1 qb,back .47 .4 "$T" & z "$M" z2 front,left 1.42 .45 "$T" & z "$M" z3 front,low .85 .45 "Prince Coat,Prince Cape,$T" & z "$L" z4 qb,back .17 .26 "$T" & z "$L" z5 front,left .64 .32 "$T" & z "$L" z6 front,low .33 .30 "Prince Coat,Prince Cape,$T" & wait
cd $S; python -c "
from PIL import Image
o=Image.new('RGB',(2800,2100));[o.paste(Image.open(f'z{i+1}.png').convert('RGB'),(1400*(i//3),700*(i%3))) for i in range(6)];o.save('z.png')"
