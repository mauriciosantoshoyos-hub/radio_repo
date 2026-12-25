#!/bin/sh
# Smoke test (spec: Tests, Shell): start Aerial with the Simulated Device, let it run, close it with a
# signal, and check it exited cleanly and logged the stop. Uses Xvfb when there is no display.
# Usage: tools/smoke.sh path/to/aerial
set -eu
app="$1"
tmp="$(mktemp -d)"
export XDG_CONFIG_HOME="$tmp/config" XDG_STATE_HOME="$tmp/state"
xvfb_pid=""
if [ -z "${DISPLAY:-}" ]; then
    Xvfb :87 -screen 0 1600x1000x24 >/dev/null 2>&1 &
    xvfb_pid=$!
    export DISPLAY=:87
    sleep 1
fi
"$app" --sim &
pid=$!
sleep 5
kill -TERM "$pid"
status=0
wait "$pid" || status=$?
[ -n "$xvfb_pid" ] && kill "$xvfb_pid"
if [ "$status" -ne 0 ]; then echo "FAIL: exit status $status"; exit 1; fi
grep -q '"ev":"app.stop"' "$tmp/state/aerial/aerial.log" || { echo "FAIL: no app.stop in the log"; exit 1; }
echo "ok: started, ran 5 s, closed cleanly"
rm -rf "$tmp"
