#!/bin/bash
# Готовые «Настройки» с GitHub, собранные CI ровно из этих исходников.
#   settings-prebuilt.sh файл        скачать и проверить
#   settings-prebuilt.sh --check     есть ли они для этих исходников
#   settings-prebuilt.sh --name [x86_64|aarch64]
# Контрольные суммы лежат в git, поэтому подмена файла на GitHub не пройдёт.
set -euo pipefail
cd "$(dirname "$0")/.."

url=${PREBUILT_URL:-https://github.com/hypede/hypede/releases/download/settings}
sources=$(find apps/settings/{src,qml,translations,build.rs,Cargo.toml,Cargo.lock} -type f | LC_ALL=C sort | xargs sha256sum | sha256sum)
name=hypede-settings-${sources:0:16}-$(uname -m)
[[ $1 == --name ]] && { echo "${name%-*}-${2:-$(uname -m)}"; exit; }
sum=$(awk -v name="$name" '$2 == name { print $1 }' packaging/settings.sha256)
[[ ${PREBUILT:-1} == 1 && -n $sum ]]
[[ $1 == --check ]] && exit

check() { sha256sum --check --status <<<"$sum  $1"; }
if ! check "$1" 2>/dev/null; then
    mkdir -p "$(dirname "$1")"
    trap 'rm -f "$1.part"' EXIT
    curl -fL --progress-bar --retry 2 --connect-timeout 10 -o "$1.part" "$url/$name"
    check "$1.part" || { echo "Контрольная сумма $name не совпала" >&2; exit 1; }
    chmod 755 "$1.part"
    mv "$1.part" "$1"
fi
# Старая Qt эту программу не запустит
QT_QPA_PLATFORM=offscreen "$1" --version
