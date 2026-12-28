#!/bin/bash
# full.sh <scratch>: everything, shape to mod file and textured renders
B="/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"; S=$1; export PYTHONUNBUFFERED=1
bash all.sh $S > $S/all.txt 2>&1; rm -f game/*/skin_*.npz
"$B" -b "../Grunge Flannel v1 textured - Miqote TBSE-X.blend" -P export3.py -- miqote > $S/e1.txt 2>&1 & "$B" -b "../Grunge Flannel v1 textured - Lalafell FluxHD2.blend" -P export3.py -- lalafell > $S/e2.txt 2>&1 & python mktex.py miqote > $S/m1.txt 2>&1 & python mktex.py lalafell > $S/m2.txt 2>&1 & bash finaltex.sh $S > $S/ft.txt 2>&1 & bash pose.sh $S > $S/pose_all.txt 2>&1 & wait
export MSYS_NO_PATHCONV=1 MSYS2_ARG_CONV_EXCL="*"; python mkgame.py miqote && python mkgame.py lalafell && python pack.py
