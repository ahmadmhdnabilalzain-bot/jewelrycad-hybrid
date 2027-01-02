# runs a look beside the signing; my look is stopped, never the signing, when memory runs short
cd /home/user/jewelrycad-hybrid; "$@" & p=$!
while kill -0 $p 2>/dev/null; do a=$(awk '/MemAvailable/{print int($2/1000)}' /proc/meminfo); [ $a -lt 2800 ] && { echo "stopped for memory: $a MB left"; kill $p; break; }; sleep 1; done; wait $p; echo "exit $?"
