#!/bin/bash
R=/home/z/kobra/scratch/review/fable-walk1; mkdir -p $R/work/sheets
s() { /home/z/venv-design/bin/python $R/harness/sheet.py "$@"; }
s a 01 03 05 12; s b 13 16 18 19; s c 20 21 22 23; s d 24 25 27 30; s e 31 32 33 34; s f 36 37 39 40
s g 46 48 50 51; s h 52 53 55 56; s i 58 59 61 62; s j 65 66 68 70; s k 71 76 77 80; s l 82 83 84 85
s m 87 89 90 91; s n 92 94 96 101; s o 103 104 112 113; s p 114 117 119 122; s q 124 125 126 128; s r 131 132 134 41
