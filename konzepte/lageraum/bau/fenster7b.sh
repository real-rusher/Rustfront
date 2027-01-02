cd /home/claude/konzept/l5; while ! grep -q ENDE lauf7.log; do sleep 5; done
for x in fenster maske_fenster; do nice -n 8 python3 raum5.py $x 2>&1 | grep --line-buffered "tiefe\|gebaut\|fertig\|Error\|line [0-9]\|Ausschnitt" >> lauf7.log; done; nice -n 8 python3 panomaske.py 2>&1 | grep "fertig\|Error" >> lauf7.log; echo ENDE2 >> lauf7.log
