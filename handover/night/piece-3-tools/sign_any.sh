cd /home/user/jewelrycad-hybrid; export MALLOC_ARENA_MAX=2 MALLOC_MMAP_THRESHOLD_=1048576 MALLOC_TRIM_THRESHOLD_=1048576
: > /tmp/met/w/sign_${1%%=*}.log
for t in 1 2 3 4 5; do echo "run $t $(date +%H:%M:%S)" >> /tmp/met/w/sign_${1%%=*}.log
 .venv/bin/python tools/sign_record.py sign ${1} > /tmp/met/arm/one.log 2>&1; e=$?; cat /tmp/met/arm/one.log >> /tmp/met/w/sign_${1%%=*}.log
 grep -q "exit -9" /tmp/met/arm/one.log || break; done; echo "exit $e" >> /tmp/met/w/sign_${1%%=*}.log; date >> /tmp/met/w/sign_${1%%=*}.log
