#!/bin/bash
# land6_alle.sh [v]   alle Motive der Landschaft
cd /home/claude/konzept/l5
for m in ${MOTIVE:-koloss krabbe bulle kopf raff stadt block bunker mast mastk bahn panzer rohr radar kran fern}; do timeout 280 python3 land6.py $m $1 2>&1 | grep -E "Error|error|fertig|Traceback|line [0-9]+" | cut -c1-240; done
