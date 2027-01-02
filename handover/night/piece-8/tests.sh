# tests.sh OUT name... : e:/b:/t: prefix
cd /home/user/jewelrycad-hybrid; o=$1; shift; : > $o
for t in "$@"; do k=${t%%:*}; n=${t#*:}
case $k in e) cd engine; PYTHONPATH=$PWD timeout 3000 ../.venv/bin/python -P $n.py >$o.log 2>&1;; b) cd engine/bench; PYTHONPATH=.. timeout 3000 ../../.venv/bin/python -P $n.py >$o.log 2>&1;; t) cd tools; PYTHONPATH=../engine timeout 3000 ../.venv/bin/python $n.py >$o.log 2>&1;; esac
r=$?; echo "$n $r $([ $r = 0 ] || tail -3 $o.log | tr '\n' ' ')" >> $o; cd /home/user/jewelrycad-hybrid; done; echo DONE >> $o
