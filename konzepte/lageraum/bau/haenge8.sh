# Lampe, Ketten, Fahnen und Kabel einzeln rechnen, dazu den Raum ohne sie, und alles in Browsergroesse bringen. Rund fuenf Minuten auf zwei Kernen.
cd /home/claude/konzept/l5
for x in start karte; do nice -n 6 python3 haenge8.py $x dinge grund; nice -n 6 python3 haenge8.py $x maske tiefe; nice -n 6 python3 haenge8.py $x vorn; done 2>&1 | grep --line-buffered "tiefe\|gebaut\|fertig\|vorn\|Error\|line [0-9]"
python3 haenge_web.py && python3 raus5l.py raum
