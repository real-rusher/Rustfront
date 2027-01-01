#!/bin/bash
# vier.sh <ansicht> <js> : vier Tageszeiten nebeneinander nach roh/x1.png
cd /home/claude/konzept/l5; J="$2"
timeout 500 python3 foto5.py ${G:-1600x900} h1 "$1|Z.v.tag=0;${J}machen();await w(1500)" h2 "$1|Z.v.tag=3;machen();await w(1500)" h3 "$1|Z.v.tag=1;machen();await w(1500)" h4 "$1|Z.v.tag=2;machen();await w(1500)" 2>&1 | grep -v -E "stall|    at"
python3 - ${A:-560,0,1600,585} <<'P'
import sys
from PIL import Image
k=[int(x) for x in sys.argv[1].split(",")]; P="/home/claude/konzept/l5/roh/f_h"; w=897; h=round(w*(k[3]-k[1])/(k[2]-k[0])); C=Image.new("RGB",(1800,h*2+6))
for i in range(4): a=Image.open(P+f"{i+1}.png").crop(k).resize((w,h),Image.LANCZOS); C.paste(a,((i%2)*903,(i//2)*(h+6)))
C.save("/home/claude/konzept/l5/roh/x1.png")
P
