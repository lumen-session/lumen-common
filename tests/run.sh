#!/bin/bash
# All of this repository's tests: tests/run.sh PREFIX (where it and what it
# needs are installed; see lumen-session/test.sh).
set -u
PREFIX=$(cd "${1:?usage: tests/run.sh PREFIX}" && pwd)
HERE=$(cd "$(dirname "$0")" && pwd)
export LUMEN_PREFIX=$PREFIX
cd "$HERE/.."
fail=0
t() { echo "== $*"; timeout 900 "$@" || { echo "FAILED: $*"; fail=1; }; }
t python3 -B tests/settings/config_test.py
t python3 -B tests/settings/system_test.py
t python3 -B tests/settings/session_test.py
t /usr/bin/python3 -B tests/settings/transition_test.py
t /usr/bin/python3 -B tests/settings/wallpapers_test.py
t /usr/bin/python3 -B tests/settings/busy_test.py
t python3 -B tests/settings/autostart_test.py
t env PYTHONPATH=$PREFIX/share/lumen-wm python3 -B -m unittest discover -s tests/files -p store_test.py
t env PYTHONPATH=$PREFIX/share/lumen-wm python3 -B tests/edit/textio_test.py
t /usr/bin/python3 -B tests/setup/distro_test.py "$PREFIX"
t tests/keep/run.sh "$PREFIX"
t tests/usage/run.sh
exit $fail
