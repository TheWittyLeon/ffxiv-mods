S=$1; B="/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"
z(){ "$B" -b $S/p_$1.blend -P render.py -- $S/z$2.png 700x700 $3 $4 $5 >/dev/null 2>&1; }
z miqote_legup 1 q,left 1.0 .6 & z lalafell_legup 2 q,left .4 .4 & z miqote_sitting 3 front,q 1.0 .6 & z lalafell_sitting 4 front,q .4 .4 & wait
cd $S; python -c "
from PIL import Image
a=[Image.open(f).convert('RGB') for f in('3miqote_c.png','3lalafell_c.png')];o=Image.new('RGB',(2800,2100));o.paste(a[0],(0,0));o.paste(a[1],(1400,0));o.save('zc.png')
o=Image.new('RGB',(2800,1400));[o.paste(Image.open(f'z{i+1}.png').convert('RGB'),(1400*(i%2),700*(i//2))) for i in range(4)];o.save('zz.png')"
