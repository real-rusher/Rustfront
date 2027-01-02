cd /home/claude/konzept/l5; rm -f lauf7.log
for x in start karte term_a pano bank term_b maske_start maske_karte maske_term_a maske_bank maske_term_b; do nice -n 8 python3 raum5.py $x f 2>&1 | grep --line-buffered "tiefe\|gebaut\|fertig\|Error\|line [0-9]\|Ausschnitt" >> lauf7.log; done; echo ENDE >> lauf7.log
