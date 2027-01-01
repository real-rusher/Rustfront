cd /home/claude/konzept/l5
for x in start karte term_a bank funk schott pano licht probe_globus probe_bank probe_vorn term_b; do python3 raum5.py $x 2>&1 | grep --line-buffered "tiefe\|gebaut\|fertig\|Error\|line \|licht_" >> lauf5.log; done; echo ENDE >> lauf5.log
