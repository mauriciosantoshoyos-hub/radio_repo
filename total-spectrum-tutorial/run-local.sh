#!/usr/bin/env bash
# Build and run Total Spectrum Tutorial on this computer, outside a container
# (see spec.md, "Start script"). start.scm runs this inside `guix shell -m
# manifest.scm`; it also works anywhere Go, gcc, Node and npm are installed.
#
#   ./run-local.sh            build if needed, start rtl_tcp if a dongle is
#                             plugged in, and serve on http://localhost:8087
#
# Settings (environment): TST_PORT (8087), TST_DATA (database folder),
# SDR_ADDR (rtl_tcp address, default 127.0.0.1:1234), TST_NO_RTL_TCP=1 to
# leave rtl_tcp alone (for example when it already runs elsewhere).
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

port=${TST_PORT:-8087}
data=${TST_DATA:-${XDG_DATA_HOME:-$HOME/.local/share}/total-spectrum-tutorial}
conf=${XDG_CONFIG_HOME:-$HOME/.config}/total-spectrum-tutorial
tags=-tags=netgo,osusergo,sqlite_omit_load_extension
say() { echo "run-local: $*"; }

# Guix shells have no /etc/ssl by default; Go and npm need certificates to
# download their modules the first time.
if [ -n "${GUIX_ENVIRONMENT:-}" ] && [ -z "${SSL_CERT_FILE:-}" ]; then
	export SSL_CERT_FILE=$GUIX_ENVIRONMENT/etc/ssl/certs/ca-certificates.crt
	export SSL_CERT_DIR=$GUIX_ENVIRONMENT/etc/ssl/certs
fi

# 1. The web UI: install packages when the lock file changed, then build.
stamp=web/node_modules/.lock-sum
want=$(sha256sum web/package-lock.json | cut -d' ' -f1)
if [ "$(cat "$stamp" 2>/dev/null || true)" != "$want" ]; then
	say "installing web packages (first run takes a minute)"
	(cd web && npm ci --no-audit --no-fund --silent)
	echo "$want" >"$stamp"
fi
say "building the web UI"
(cd web && npm run build --silent >/dev/null)

# 2. The Go server, with the UI embedded.
say "building the server"
mkdir -p bin
go build "$tags" -o bin/total-spectrum-tutorial .

# 3. A first admin password, made once and kept private.
mkdir -p "$data" "$conf"
if [ ! -s "$conf/admin-password" ]; then
	(umask 077; head -c 18 /dev/urandom | base64 | tr -d '/+=' >"$conf/admin-password")
fi
password=$(cat "$conf/admin-password")

# 4. rtl_tcp, when a dongle is plugged in and nothing else serves it.
rtl_pid=
if [ -z "${TST_NO_RTL_TCP:-}" ] && command -v rtl_tcp >/dev/null && rtl_test -t >/dev/null 2>&1; then
	say "RTL-SDR found: starting rtl_tcp on 127.0.0.1:1234"
	rtl_tcp -a 127.0.0.1 -p 1234 >"$data/rtl_tcp.log" 2>&1 &
	rtl_pid=$!
else
	say "no RTL-SDR found (or rtl_tcp missing): the Spectrum Lab's demo band still works"
fi
trap '[ -n "$rtl_pid" ] && kill "$rtl_pid" 2>/dev/null || true' EXIT

# 5. Serve. The admin account is made from ADMIN_PASSWORD only while the
# database has no users; after that the saved password is the one to use.
say "open http://localhost:$port and sign in as admin"
say "the first admin password is in $conf/admin-password"
APP_URL=http://localhost:$port LISTEN=127.0.0.1:$port DATA_DIR=$data SMTP_HOST='' \
	ADMIN_USERNAME=admin ADMIN_PASSWORD=$password bin/total-spectrum-tutorial serve
