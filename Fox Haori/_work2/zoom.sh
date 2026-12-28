#!/bin/bash
# zoom.sh <scratch>: close-ups of the risky places
B="/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"; S=$1; H="Fox Haori,+Fox Shirt,Tail guide"
z(){ "$B" -b $S/v_$2.blend -P render.py -- $S/z$1.png 640x640 $3 $4 $5 "$6" ${7:-0,0} 2>&1 | grep Error; }
z 1 miqote_running q2,left 1.18 .62 "Tail guide" 0,-.05 & z 2 miqote_running q2,left 1.18 .62 "$H" 0,-.05 & z 3 miqote_sitting q,left 1.02 .60 "Tail guide" 0,-.15 & z 4 miqote_sitting q,left 1.02 .60 "$H" 0,-.15 &
z 5 lalafell_running q2,left .53 .40 "Tail guide" 0,-.02 & z 6 lalafell_running q2,left .53 .40 "$H" 0,-.02 & z 7 lalafell_sitting q,left .45 .38 "Tail guide" 0,-.05 & z 8 lalafell_sitting q,left .45 .38 "$H" 0,-.05 & wait
cd $S; python -c "
from PIL import Image
o=Image.new('RGB',(2560,2560));[o.paste(Image.open(f'z{i+1}.png').convert('RGB'),(1280*(i%2),640*(i//2))) for i in range(8)];o.save('z.png')"
