S=$1; r(){ "/c/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b "$1" -P render.py -- "${@:2}" 2>&1 | grep "Error:"; }
r $S/t_miqote.blend $S/a1.png 1000x800 front,q 1.70 .36 "Tail guide" & r $S/t_lalafell.blend $S/b1.png 1000x800 front,q .86 .42 "Tail guide" & wait
