#!/bin/bash
# look.sh <scratch>: build, pose tests, close-ups of the shoulders -> z.png
S=$1; bash go.sh $S | grep -v TRIS
bash pose.sh $S miqote | grep "Coat" & bash pose.sh $S lalafell | grep "Coat" & wait
bash zoom.sh $S "$S/v_miqote_idle.blend" z1.png q,left,qb 1.2 .75 & bash zoom.sh $S "$S/v_miqote_running.blend" z2.png q2,left,qb 1.2 .75 & bash zoom.sh $S "$S/v_lalafell_idle.blend" z3.png q,left,qb .53 .45 & bash zoom.sh $S "$S/v_lalafell_running.blend" z4.png q2,left,qb .53 .45 & wait
python -c "
from PIL import Image
o=Image.new('RGB',(2100,2800))
for i in range(4):o.paste(Image.open(f'$S/z{i+1}.png').convert('RGB'),(0,700*i))
o.resize((1500,2000)).save('$S/z.png')"
