#!/bin/bash
# Test lumen-claude-usage: what it prints and keeps of what Claude Code tells a status line.
#
#   tests/usage/run.sh
set -u
TOOL=$(cd "$(dirname "$0")/../.." && pwd)/src/lumen-claude-usage
WORK=$(mktemp -d) || exit 1
trap 'rm -rf "$WORK"' EXIT
n=0 fails=0
is() { n=$((n + 1)); if [ "$1" = "$2" ]; then echo "ok $n - $3"; else echo "not ok $n - $3: '$1', not '$2'"; fails=1; fi; }
say() { printf '%s' "$1" | python3 -I "$TOOL" "$WORK/u"; }
kept() { sed 1d "$WORK/u" | tr '\n' ' '; }
lim() { echo "{\"model\":{\"id\":\"x\"},\"cwd\":\"/secret\",\"rate_limits\":{\"five_hour\":{\"used_percentage\":$1,\"resets_at\":$2},\"seven_day\":{\"used_percentage\":$3,\"resets_at\":$4}}}"; }

is "$(say '{"cwd":"/x"}')" "" "nothing to say before the first answer"
[ -e "$WORK/u" ]; is $? 1 "nor to keep"
is "$(say 'not json')" "" "what isn't JSON is left"
is "$(say "$(lim 42.4 10000 78 90000)")" "5 h 42% · 7 d 78%" "both limits are printed"
is "$(kept)" "5 h|42.4|10000 7 d|78|90000 " "and kept"
is "$(stat -c %a "$WORK/u")" 644 "for every user"
[ $(($(date +%s) - $(head -1 "$WORK/u"))) -lt 5 ]; is $? 0 "with when it was told"
grep -q secret "$WORK/u"; is $? 1 "and nothing else of the session"
say "$(lim 30 10000 80 90001)" >/dev/null
is "$(kept)" "5 h|42.4|10000 7 d|80|90001 " "a session that knows less doesn't take it back"
say "$(lim 3 28000 81 90000)" >/dev/null
is "$(kept)" "5 h|3|28000 7 d|81|90000 " "it starts again"
say "$(lim 99 10000 81 90000)" >/dev/null
is "$(kept)" "5 h|3|28000 7 d|81|90000 " "what is over stays over"
say '{"rate_limits":{"seven_day":{"used_percentage":82,"resets_at":90000}}}' >/dev/null
is "$(kept)" "5 h|3|28000 7 d|82|90000 " "a limit that isn't told is kept"
say '{"rate_limits":{"five_hour":{"used_percentage":null},"seven_day":"x"}}'; is "$(kept)" "5 h|3|28000 7 d|82|90000 " "odd values are left"
is "$(printf '%s' "$(lim 1 2 3 4)" | python3 -I "$TOOL" /nonexistent/u)" "5 h 1% · 7 d 3%" "it prints where it can't write"
is "$(ls -A "$WORK")" u "no other file is left"

# ---- the default file, and --setup
CMD="$(readlink -f "$TOOL")"
home() { H=$WORK/$1; mkdir -p "$H"; }
run() { env -u CLAUDE_CONFIG_DIR -u XDG_STATE_HOME HOME="$H" /usr/bin/python3 -I "$CMD" "$@"; }
at() { python3 -c 'import json,sys; d=json.load(open(sys.argv[1]))
for k in sys.argv[2].split("."): d=d[k]
print(d)' "$H/.claude/settings.json" "$1" 2>&1; }

home default; printf '%s' "$(lim 5 10000 6 90000)" | run >/dev/null
is "$(sed 1d "$H/.local/state/lumen/claude-usage" 2>/dev/null | tr '\n' ' ')" "5 h|5|10000 7 d|6|90000 " "without a file, the user's own is kept"
home state; printf '%s' "$(lim 5 10000 6 90000)" | env HOME="$H" XDG_STATE_HOME="$H/st" /usr/bin/python3 -I "$CMD" >/dev/null
[ -f "$H/st/lumen/claude-usage" ]; is $? 0 "XDG_STATE_HOME is where the taskbar looks"

home none; run --setup; is "$?:$(ls -A "$H")" "0:" "without Claude Code nothing is made"
home new; mkdir "$H/.claude"; is "$(run --setup)" "" "setup says nothing"
is "$(at statusLine.command)" "$CMD" "it becomes the status line"
is "$(at statusLine.type)" command "as a command"
is "$(stat -c %a "$H/.claude/settings.json")" 600 "a new file is private"
before=$(stat -c %Y%i "$H/.claude/settings.json"); run --setup
is "$(stat -c %Y%i "$H/.claude/settings.json")" "$before" "a second time changes nothing"

home keys; mkdir "$H/.claude"; S=$H/.claude/settings.json; echo '{"theme":"auto","permissions":{"ask":["x"]}}' >"$S"; chmod 640 "$S"; run --setup
is "$(at theme) $(at permissions.ask) $(stat -c %a "$S")" "auto ['x'] 640" "the rest and the mode are kept"

untouched() { home "$1"; mkdir "$H/.claude"; S=$H/.claude/settings.json; printf '%s' "$2" >"$S"; cp "$S" "$H/was"
    run --setup; st=$?; cmp -s "$S" "$H/was"; is "$st:$?" "0:0" "$3"; }
untouched other '{"statusLine":{"type":"command","command":"my-line"}}' "another status line is left"
untouched broken '{"theme":' "broken JSON is left"
untouched list '[]' "what isn't an object is left"
untouched odd '{"statusLine":"x"}' "an odd status line is left"
untouched quote '{"statusLine":{"command":"a \"b"}}' "a command that can't be split is left"
untouched alive "{\"statusLine\":{\"command\":\"$CMD /some/file\"}}" "ours with a file argument is left"

home gone; mkdir "$H/.claude"; echo '{"statusLine":{"type":"command","command":"/gone/lumen-claude-usage /x"}}' >"$H/.claude/settings.json"; run --setup
is "$(at statusLine.command)" "$CMD" "ours from an install that is gone is replaced"
home tilde; mkdir -p "$H/.claude" "$H/bin"; : >"$H/bin/lumen-claude-usage"; S=$H/.claude/settings.json
for c in '~/bin/lumen-claude-usage /x' '$HOME/bin/lumen-claude-usage /x' '$NOWHERE/lumen-claude-usage' './lumen-claude-usage'; do
    printf '{"statusLine":{"command":"%s"}}' "$c" >"$S"; run --setup; is "$(at statusLine.command)" "$c" "left, as a shell would read it: $c"; done
home link; mkdir "$H/.claude" "$H/dot"; echo '{}' >"$H/dot/s.json"; ln -s "$H/dot/s.json" "$H/.claude/settings.json"; run --setup
is "$([ -L "$H/.claude/settings.json" ] && echo link) $(at statusLine.command)" "link $CMD" "a link stays a link"
home dir; mkdir "$H/cc"; env HOME="$H" CLAUDE_CONFIG_DIR="$H/cc" /usr/bin/python3 -I "$CMD" --setup
grep -q lumen-claude-usage "$H/cc/settings.json" 2>/dev/null; is $? 0 "CLAUDE_CONFIG_DIR is honoured"
python3 -I "$(dirname "$0")/fetch.py" >/dev/null 2>&1; is $? 0 "--fetch (fetch.py)"
echo "1..$n"
exit $fails
