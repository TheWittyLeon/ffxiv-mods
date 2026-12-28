#!/bin/bash
# final.sh <scratch>: final renders into ../renders v1 shape (posed copies must be fresh from pose.sh)
B="/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"; S=$1; O="../renders v1 shape"; mkdir -p "$O"; OW=$(cygpath -m "$(cd "$O" && pwd)")
r(){ "$B" -b "$1" -P render.py -- "$OW/$2.png" $3 $4 $5 $6 "$7" $8 2>&1 | grep -E "Error"; }
H="Fox Haori,+Fox Shirt"
for w in ${2:-miqote lalafell}; do
if [ $w = miqote ]; then F="../Grunge Flannel v1 - Miqote TBSE-X.blend"; z=.90; s=1.95; c=1.22; d=.88; else F="../Grunge Flannel v1 - Lalafell FluxHD2.blend"; z=.47; s=1.08; c=.55; d=.50; fi
for L in haori shirt; do [ $L = haori ] && h="" || h="$H"
r "$F" ${w}_${L}_standing 800x1100 front,q,left,back $z $s "$h" & r "$F" ${w}_${L}_closeup 900x900 front,qb $c $d "${h:+$h,}Tail guide" &
for k in idle running sitting legup; do v=q,left; [ $k = idle ] && v=front,qb; [ $k = running ] && v=q2,left; r $S/v_${w}_$k.blend ${w}_${L}_$k 800x1000 $v $z $s "$h" & done; wait; done; done
