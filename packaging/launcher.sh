#!/bin/sh
# SnitchZero launcher for APPLaunch (installed as /usr/share/APPLaunch/bin/snitchzero).
# The CM0 image runs a labwc Wayland compositor, so prefer Wayland, then KMS/DRM,
# the same order the official SDL2 example uses. APPLaunch runs apps as user pi.
LOG=/tmp/snitchzero.log
: >"$LOG" 2>/dev/null || LOG=/dev/null

if [ -z "${XDG_RUNTIME_DIR:-}" ]; then
    _uid=$(id -u 2>/dev/null || echo 1000)
    if [ -d "/run/user/$_uid" ]; then
        XDG_RUNTIME_DIR="/run/user/$_uid"
    elif [ -d "/run/user/1000" ]; then
        XDG_RUNTIME_DIR="/run/user/1000"
    fi
    [ -n "${XDG_RUNTIME_DIR:-}" ] && export XDG_RUNTIME_DIR
fi

_wl_ok=0
if [ -n "${WAYLAND_DISPLAY:-}" ] && [ -n "${XDG_RUNTIME_DIR:-}" ] && \
   [ -S "$XDG_RUNTIME_DIR/$WAYLAND_DISPLAY" ]; then
    _wl_ok=1
elif [ -n "${XDG_RUNTIME_DIR:-}" ]; then
    for _c in wayland-0 wayland-1; do
        if [ -S "$XDG_RUNTIME_DIR/$_c" ]; then
            WAYLAND_DISPLAY=$_c; export WAYLAND_DISPLAY; _wl_ok=1; break
        fi
    done
fi

if [ -z "${SDL_VIDEODRIVER:-}" ]; then
    if [ "$_wl_ok" = 1 ]; then
        SDL_VIDEODRIVER=wayland
    elif [ -e /dev/dri/card0 ]; then
        SDL_VIDEODRIVER=kmsdrm
    else
        SDL_VIDEODRIVER=fbcon
    fi
    export SDL_VIDEODRIVER
fi

export PYTHONPATH="/usr/share/APPLaunch/apps/snitchzero${PYTHONPATH:+:$PYTHONPATH}"
export PYGAME_HIDE_SUPPORT_PROMPT=1
echo "[snitchzero] driver=$SDL_VIDEODRIVER WAYLAND_DISPLAY=${WAYLAND_DISPLAY:-} uid=$(id -u)" >>"$LOG" 2>&1
exec python3 -m snitchzero --fullscreen "$@" >>"$LOG" 2>&1
