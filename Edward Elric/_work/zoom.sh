#!/bin/bash
# zoom.sh <scratch> <file> <out> views z scale hide tx,ty
B="/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"; "$B" -b "$2" -P render.py -- $1/$3 700x700 "${@:4}" 2>&1 | grep Error
