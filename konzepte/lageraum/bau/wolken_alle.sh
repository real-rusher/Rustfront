#!/bin/bash
cd /home/claude/konzept/l5
nice -n 4 python3 wolken7.py 3072 roh/W_ta.npz 1 40; nice -n 4 python3 wolken7.py 3072 roh/W_fa.npz 0 0; nice -n 4 python3 wolken7.py 3072 roh/W_fb.npz 0 23; nice -n 4 python3 wolken7.py 3072 roh/W_tb.npz 1 150; echo ENDE
