#!/bin/bash
# lumen-keep: a program that crashes is started again, later each time and not for ever; one that ends on purpose,
# or whose session is over, is left alone.
#
#   tests/keep/run.sh PREFIX
set -u
PREFIX=${1:-/usr/local}
KEEP=$PREFIX/bin/lumen-keep
WORK=$(mktemp -d) || exit 1
trap 'kill $(jobs -p) 2>/dev/null; wait 2>/dev/null; rm -rf "$WORK"' EXIT
export LUMEN_KEEP_DELAY=0 LUMEN_KEEP_TRIES=3 COUNT=$WORK/count PIDFILE=$WORK/pid
unset DISPLAY WAYLAND_DISPLAY LUMEN_BACKEND
n=0 fails=0
ok() { n=$((n + 1)); if [ "$1" = 0 ]; then echo "ok $n - $2"; else fails=$((fails + 1)); echo "not ok $n - $2"; fi; }
until_() { local i; for i in $(seq 60); do "$@" && return 0; sleep 0.1; done; return 1; }
runs() { wc -l <"$COUNT"; }
# keep SCRIPT: lumen-keep on a program that notes each start and then does SCRIPT
keep() { : >"$COUNT"; timeout 30 "$KEEP" sh -c 'echo >>"$COUNT"; '"$1" 2>"$WORK/err"; }

keep 'exit 0'; [ $? = 0 ] && [ "$(runs)" = 1 ]; ok $? "a program that ends well is not started again"
keep 'exit 69'; [ $? = 69 ] && [ "$(runs)" = 1 ]; ok $? "nor one that says another does its work"
keep '[ $(wc -l <"$COUNT") -ge 3 ]'; [ $? = 0 ] && [ "$(runs)" = 3 ]; ok $? "one that fails is started again"
for sig in SEGV ABRT KILL; do
    keep '[ $(wc -l <"$COUNT") -ge 2 ] || kill -'$sig' $$'; [ "$(runs)" = 2 ]; ok $? "and one that dies of SIG$sig"
done
for sig in TERM INT HUP; do
    : >"$COUNT"; timeout 30 "$KEEP" python3 -c '
import os, signal
open(os.environ["COUNT"], "a").write("\n")
signal.signal(signal.SIG'$sig', signal.SIG_DFL)
os.kill(os.getpid(), signal.SIG'$sig')' 2>/dev/null
    [ "$(runs)" = 1 ]; ok $? "but not one ended with SIG$sig"
done
keep 'exit 1'; [ $? = 1 ] && [ "$(runs)" = 4 ] && grep -q 'giving up' "$WORK/err"
ok $? "it gives up after as many tries, and says so"
start=$(date +%s%N); LUMEN_KEEP_DELAY=1 LUMEN_KEEP_TRIES=2 keep 'exit 1'
[ $((($(date +%s%N) - start) / 1000000)) -ge 2900 ]; ok $? "waiting longer each time"
LUMEN_KEEP_TRIES=1 LUMEN_KEEP_HEALTHY=1 keep 'n=$(wc -l <"$COUNT"); [ $n -ge 4 ] && exit 0; sleep 1.2; exit 1'
[ $? = 0 ] && [ "$(runs)" = 4 ]; ok $? "the tries start over after a good long run"
timeout 30 "$KEEP" "$WORK/nothing" 2>/dev/null; [ $? = 127 ]; ok $? "a program that is not there is not tried again"
"$KEEP" 2>/dev/null; [ $? = 2 ]; ok $? "with no program it says how it is used"

mkdir "$WORK/bin"; printf '#!/bin/sh\n[ ! -e "%s/gone" ]\n' "$WORK" >"$WORK/bin/xset"; chmod +x "$WORK/bin/xset"
PATH=$WORK/bin:$PATH DISPLAY=:0 keep 'touch "'"$WORK"'/gone"; exit 1'
[ $? = 0 ] && [ "$(runs)" = 1 ]; ok $? "when the display is gone the session is over: it leaves quietly"
rm "$WORK/gone"
PATH=$WORK/bin:$PATH DISPLAY=:0 keep '[ $(wc -l <"$COUNT") -ge 2 ]'; [ "$(runs)" = 2 ]; ok $? "with the display there it goes on"

# On Wayland it is the compositor that counts, whatever the X server does: here one that listens and holds its lock
mkdir -m700 "$WORK/run"; : >"$WORK/gone"
export XDG_RUNTIME_DIR=$WORK/run
python3 -c '
import fcntl, os, socket, time
p = os.environ["XDG_RUNTIME_DIR"] + "/wayland-0"
lock = open(p + ".lock", "w"); fcntl.flock(lock, fcntl.LOCK_EX)
s = socket.socket(socket.AF_UNIX); s.bind(p); s.listen()
time.sleep(60)' & comp=$!
until_ test -S "$WORK/run/wayland-0"
PATH=$WORK/bin:$PATH DISPLAY=:0 WAYLAND_DISPLAY=wayland-0 keep '[ $(wc -l <"$COUNT") -ge 2 ]'
[ "$(runs)" = 2 ]; ok $? "on Wayland a program goes on without the X server"
PATH=$WORK/bin:$PATH DISPLAY=:0 WAYLAND_DISPLAY=$WORK/run/wayland-0 keep '[ $(wc -l <"$COUNT") -ge 2 ]'
[ "$(runs)" = 2 ]; ok $? "also with the socket's whole path"
PATH=$WORK/bin:$PATH DISPLAY=:0 WAYLAND_DISPLAY=wayland-0 LUMEN_BACKEND=x11 keep 'exit 1'
[ $? = 0 ] && [ "$(runs)" = 1 ]; ok $? "Lumen on X11 inside a Wayland one still asks the X server"
kill $comp; wait $comp 2>/dev/null
WAYLAND_DISPLAY=wayland-0 keep 'exit 1'
[ $? = 0 ] && [ "$(runs)" = 1 ]; ok $? "a compositor that was killed leaves its socket, but the session is over"
rm "$WORK/run/wayland-0"; rm "$WORK/gone"
PATH=$WORK/bin:$PATH DISPLAY=:0 WAYLAND_DISPLAY=wayland-0 keep 'exit 1'
[ $? = 0 ] && [ "$(runs)" = 1 ]; ok $? "and so it is without the socket, though there is an X server"

: >"$COUNT"; "$KEEP" sh -c 'echo >>"$COUNT"; echo $$ >"$PIDFILE"; exec sleep 30' & k=$!
until_ test -s "$PIDFILE"; kill $k; wait $k; st=$?; p=$(cat "$PIDFILE")
[ $st = 0 ] && ! kill -0 "$p" 2>/dev/null && [ "$(runs)" = 1 ]; ok $? "ending lumen-keep ends its program"
: >"$COUNT"; LUMEN_KEEP_DELAY=20 "$KEEP" sh -c 'echo >>"$COUNT"; exit 1' 2>/dev/null & k=$!
until_ test -s "$COUNT"; sleep 0.3; start=$(date +%s); kill $k; wait $k
[ $(($(date +%s) - start)) -lt 5 ] && [ "$(runs)" = 1 ]; ok $? "also while it waits to start it again"
echo "1..$n"
[ "$fails" = 0 ]
