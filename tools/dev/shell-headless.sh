#!/bin/bash
# Запускает GNOME Shell с HypeDE без экрана
set -euo pipefail

STATE=${HYPEDE_DEV_STATE:-/tmp/hypede-dev}
mkdir -p "$STATE"
export XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-$STATE/run}
mkdir -p "$XDG_RUNTIME_DIR" && chmod 700 "$XDG_RUNTIME_DIR"

bus() {
    DBUS_SESSION_BUS_ADDRESS=$(cat "$STATE/bus") "$@"
}

case "${1:-}" in
start)
    size=${2:-1600x900}
    rm -f "$XDG_RUNTIME_DIR/gnome-shell-disable-extensions"
    dbus-daemon --session --fork --print-address=1 --print-pid=1 > "$STATE/dbus.out"
    head -1 "$STATE/dbus.out" > "$STATE/bus"
    export DBUS_SESSION_BUS_ADDRESS=$(cat "$STATE/bus")
    export XDG_CURRENT_DESKTOP=HypeDE:GNOME XDG_SESSION_TYPE=wayland
    export DCONF_PROFILE=hypede HYPEDE_SESSION=1
    export XDG_DATA_DIRS=/usr/share/hypede/shell:/usr/local/share:/usr/share
    dbus-update-activation-environment DCONF_PROFILE HYPEDE_SESSION XDG_CURRENT_DESKTOP XDG_DATA_DIRS
    monitors=()
    for one in ${size//,/ }; do
        monitors+=(--virtual-monitor "$one")
    done
    nohup gnome-shell --headless --wayland --no-x11 "${monitors[@]}" \
        --mode="${HYPEDE_MODE:-hypede-dev}" > "$STATE/shell.log" 2>&1 &
    echo $! > "$STATE/shell.pid"
    for _ in $(seq 60); do
        if bus gdbus call --session --dest org.gnome.Shell --object-path /org/gnome/Shell \
            --method org.freedesktop.DBus.Peer.Ping >/dev/null 2>&1; then
            sleep 3
            echo "оболочка запущена, WAYLAND_DISPLAY=wayland-0"
            exit 0
        fi
        sleep 1
    done
    echo "оболочка не ответила, см. $STATE/shell.log" >&2
    exit 1
    ;;
shot)
    bus gdbus call --session --dest org.gnome.Shell --object-path /org/gnome/Shell \
        --method org.gnome.Shell.Eval "(async () => {
            const file = imports.gi.Gio.File.new_for_path('$2');
            const stream = file.replace(null, false, 0, null);
            await new imports.gi.Shell.Screenshot().screenshot(false, stream);
            stream.close(null);
        })(); '$2'"
    sleep 1
    ;;
eval)
    bus gdbus call --session --dest org.gnome.Shell --object-path /org/gnome/Shell \
        --method org.gnome.Shell.Eval "$2"
    ;;
run)
    shift
    export DBUS_SESSION_BUS_ADDRESS=$(cat "$STATE/bus") WAYLAND_DISPLAY=wayland-0
    export XDG_CURRENT_DESKTOP=HypeDE:GNOME XDG_SESSION_TYPE=wayland GDK_BACKEND=wayland QT_QPA_PLATFORM=wayland
    export QT_FORCE_STDERR_LOGGING=1
    export DCONF_PROFILE=hypede HYPEDE_SESSION=1
    nohup "$@" > "$STATE/app-$(basename "$1").log" 2>&1 &
    ;;
stop)
    kill "$(cat "$STATE/shell.pid")" 2>/dev/null || true
    kill "$(sed -n 2p "$STATE/dbus.out")" 2>/dev/null || true
    ;;
*)
    sed -n '2,9p' "$0"
    exit 1
    ;;
esac
