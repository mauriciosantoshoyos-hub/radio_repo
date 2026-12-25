#!/bin/sh
# ID check (spec: Tests, Shell): run Aerial with the Simulated Device and every sidebar card open,
# and fail if two widgets share an ID in a frame (Dear ImGui's "conflicting ID" error).
# Uses Xvfb when there is no display, and throwaway settings so your own are never touched.
# Usage: tools/check_ids.sh path/to/aerial
set -eu
app="$1"
tmp="$(mktemp -d)"
export XDG_CONFIG_HOME="$tmp/config" XDG_STATE_HOME="$tmp/state"
xvfb_pid=""
if [ -z "${DISPLAY:-}" ]; then
    Xvfb :88 -screen 0 1600x1000x24 >/dev/null 2>&1 &
    xvfb_pid=$!
    export DISPLAY=:88
    sleep 1
fi
status=0
"$app" --check-ids || status=$?
[ -n "$xvfb_pid" ] && kill "$xvfb_pid"
rm -rf "$tmp"
if [ "$status" -ne 0 ]; then echo "FAIL: exit status $status"; exit 1; fi
