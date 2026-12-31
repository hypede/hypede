#!/bin/bash
# Собирает пакет HypeDE и pacman-репозиторий «hypede» из него
set -euo pipefail

out=$(realpath -m "${1:-repo}")
src=$(pwd)

[[ -f /.dockerenv ]] && ! grep -q '^DisableSandbox' /etc/pacman.conf &&
    sed -i '/^\[options\]/a DisableSandbox' /etc/pacman.conf
pacman-key --init >/dev/null
pacman-key --populate >/dev/null
pacman -Syu --noconfirm --needed base-devel git sudo

id builder >/dev/null 2>&1 || useradd -m builder
echo 'builder ALL=(ALL) NOPASSWD: ALL' > /etc/sudoers.d/builder
owner=$(stat -c %u:%g "$src")
trap 'chown -R "$owner" "$src"' EXIT
chown -R builder "$src"
mkdir -p "$out"
chown builder "$out"
as_builder() { sudo -u builder -H "$@"; }
as_builder git config --global --add safe.directory '*'

sign=()
if [[ -n ${REPO_GPG_KEY:-} ]]; then
    as_builder gpg --batch --import <<<"$REPO_GPG_KEY"
    key=$(as_builder gpg --batch --list-secret-keys --with-colons | awk -F: '/^fpr/ { print $10; exit }')
    sign=(--sign --key "$key")
fi

cd "$src/packaging"
as_builder env PKGDEST="$out" PREBUILT=0 makepkg --syncdeps --noconfirm --cleanbuild "${sign[@]}"

cd "$out"
# С epoch имя пакета
for file in ./*:*; do
    [[ -e $file ]] && mv "$file" "${file//:/.}"
done
# Arch Linux ARM сжимает пакеты в .pkg.tar.xz, Arch Linux
mapfile -t pkgs < <(find . -maxdepth 1 -name '*.pkg.tar.*' ! -name '*.sig')
as_builder repo-add "${sign[@]}" --remove hypede.db.tar.gz "${pkgs[@]}"
for name in hypede.db hypede.files; do
    for ext in "" .sig; do
        [[ -L $name$ext ]] && cp --remove-destination "$(readlink -f "$name$ext")" "$name$ext"
    done
done
rm -f ./*.tar.gz ./*.tar.gz.sig ./*.old ./*.old.sig
ls -l
