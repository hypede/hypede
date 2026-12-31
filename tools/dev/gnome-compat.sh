#!/bin/bash
# Проверка оболочки HypeDE на установленном GNOME: tools/dev/gnome-compat.sh [папка для снимка]
# Запускается от root в контейнере Arch с gnome-shell, gettext и make
set -euo pipefail
cd "$(dirname "$0")/../.."
OUT=${1:-/tmp/gnome-compat}
SHARE=/usr/share/hypede/shell/gnome-shell
mkdir -p "$OUT" && chmod 777 "$OUT"

make install-shell install-island install-data PREFIX=/usr BUILD=/tmp/hypede-build >/dev/null
cp -r tools/dev/hypede-devkit@hypede.dev "$SHARE/extensions/"
cp tools/dev/hypede-dev.json "$SHARE/modes/"
glib-compile-schemas /usr/share/glib-2.0/schemas
id ci >/dev/null 2>&1 || useradd -m ci
rm -rf /run/systemd && mkdir -p /run/dbus && { pgrep -x dbus-daemon >/dev/null || { rm -f /run/dbus/pid; dbus-daemon --system --fork; }; }
cp tools/dev/shell-headless.sh /tmp/shell-headless.sh && chmod 755 /tmp/shell-headless.sh

as_ci() { su ci -c "HYPEDE_DEV_STATE=/tmp/ci-dev $(printf '%q ' /tmp/shell-headless.sh "$@")"; }
gnome-shell --version | tee "$OUT/version.txt"
as_ci start 1600x900 || { cat /tmp/ci-dev/shell.log; exit 1; }
sleep 5
state=$(as_ci eval 'const e = Main.extensionManager.lookup("hypede-shell@hypede.dev"); const failed = e?.stateObj?._parts?.failed; e?.state === 1 && failed?.length === 0 ? "HYPEDE_OK" : JSON.stringify({state: e?.state, error: e?.error || null, failed})')
as_ci shot /tmp/ci-dev/desktop.png >/dev/null && cp /tmp/ci-dev/desktop.png "$OUT/" || true
cp /tmp/ci-dev/shell.log "$OUT/" || true
as_ci stop
echo "$state" | tee "$OUT/state.txt"
grep -q HYPEDE_OK <<<"$state"
