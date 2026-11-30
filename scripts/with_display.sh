#!/usr/bin/env bash
# Run a command against a display: the real one where DISPLAY answers, else a private Xvfb.
#
#   scripts/with_display.sh .venv/bin/python -m imfeel.demo --screenshot build/demo.png
#
# Each link is here because the plainer one fails in a sandbox (measured in the session that
# wrote this: DISPLAY=:1 was set and `xdpyinfo` could not open it; `xvfb-run` hangs):
#
#   unshare -rm    Xvfb wants a lock file in /tmp and a sandbox may not allow it. A user and
#                  mount namespace gives it a tmpfs of its own. That tmpfs SHADOWS the caller's
#                  /tmp, $TMPDIR included, so output must land under the repository.
#   TCP, not unix  a sandbox that refuses socket(AF_UNIX) leaves Xvfb nothing to listen on
#                  (which is also why xvfb-run hangs). The display is named with a host, so Xlib
#                  reads it as TCP port 6000+N; `-nolisten unix -nolisten local` keep it off the
#                  abstract socket a host server may hold.
#   llvmpipe       Xvfb has no GPU; Mesa's software rasteriser gives the 3.3 core context.
#   a probed N     the network is not unshared, so a number already answering is skipped.
#
# Modelled on imscribe's scripts/shot.sh and pptmstr's scripts/xvfb_shot.sh. WITH_DISPLAY_FORCE_XVFB=1
# uses the private server even where DISPLAY answers. WITH_DISPLAY_SCREEN sets its size.
set -euo pipefail

[ $# -gt 0 ] || { echo "usage: $0 COMMAND [ARG...]" >&2; exit 2; }

if [ -n "${DISPLAY:-}" ] && [ -z "${WITH_DISPLAY_FORCE_XVFB:-}" ] \
   && command -v xdpyinfo >/dev/null 2>&1 && xdpyinfo >/dev/null 2>&1; then
  exec "$@"
fi

for tool in unshare Xvfb; do
  command -v "$tool" >/dev/null 2>&1 || { echo "$0: $tool is not installed and no display answers" >&2; exit 1; }
done

SCREEN="${WITH_DISPLAY_SCREEN:-1400x1000x24}"
N="${WITH_DISPLAY_NUMBER:-77}"
while (exec 3<>"/dev/tcp/127.0.0.1/$((6000 + N))") 2>/dev/null; do N=$((N + 1)); done

HOME_DIR="$(mktemp -d "${TMPDIR:-/tmp}/with-display-home.XXXXXX")"
trap 'rm -rf "$HOME_DIR"' EXIT

CMD="$(printf '%q ' "$@")"
exec unshare -rm sh -e -c "
mount -t tmpfs tmpfs /tmp
mkdir -p /tmp/.X11-unix /tmp/cache /tmp/home
Xvfb :$N -screen 0 $SCREEN -listen tcp -nolisten unix -nolisten local >/tmp/xvfb.log 2>&1 &
XVFB=\$!
trap 'kill \$XVFB 2>/dev/null || true' EXIT
export DISPLAY=127.0.0.1:$N TMPDIR=/tmp HOME=/tmp/home
export LIBGL_ALWAYS_SOFTWARE=1 GALLIUM_DRIVER=llvmpipe
export XDG_CACHE_HOME=/tmp/cache XDG_CONFIG_HOME=/tmp/cache
sleep 1.2
STATUS=0
$CMD || STATUS=\$?
kill -0 \$XVFB 2>/dev/null || { echo 'Xvfb is not running:'; cat /tmp/xvfb.log; }
exit \$STATUS
"
