# full.sh NAME [light]: the whole ring and every check on it. From the repository's root, SUN_W set. About 60 to 75 min: run nothing beside it.
n=$1; D=agent/pieces/sunflower/measure; P=.venv/bin/python; O=$SUN_W/w; rm -f $O/$n.done; mkdir -p $O
$P -u $D/hz.py $n $2 > $O/$n.log 2>&1 || { echo fail > $O/$n.done; exit 1; }
for k in pegs2 prn tw wide band wax cutlist; do $P -u $D/$k.py $n > $O/$n.$k 2>&1; done; $P $D/waxfill.py $n > $O/$n.waxsum 2>&1
$P $D/sunpic.py $n front=480,30,960,1020,1.3 lattice=620,690,420,300,2.6 seed=790,55,330,230,3.2 leaf=990,380,330,260,3.2 petal=850,320,230,140,4.5 > $O/$n.pic 2>&1
echo done > $O/$n.done
