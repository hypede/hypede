#!/bin/bash
# Достаёт «Настройки» из готовых пакетов и выкладывает их для make
set -euo pipefail

names=()
for arch in x86_64 aarch64; do
    name=$(tools/settings-prebuilt.sh --name $arch)
    tar -xOf "$(ls "$1/repo-$arch"/hypede-git-*.pkg.tar.{zst,xz} 2>/dev/null)" usr/bin/hypede-settings > "$name"
    names+=("$name")
done
grep -q " ${names[0]}$" packaging/settings.sha256 && exit  # эти исходники уже выложены

gh release view settings -R "$GITHUB_REPOSITORY" >/dev/null 2>&1 ||
    gh release create settings -R "$GITHUB_REPOSITORY" --target "$GITHUB_SHA" --prerelease --latest=false \
        --title "Prebuilt Settings" --notes "Used by make, see docs/ru/building.md in the repository."
gh release upload settings -R "$GITHUB_REPOSITORY" --clobber "${names[@]}"

sha256sum "${names[@]}" > packaging/settings.sha256
git config user.name 'github-actions[bot]'
git config user.email '41898282+github-actions[bot]@users.noreply.github.com'
git commit -m "Update the prebuilt Settings checksums" packaging/settings.sha256
git push origin HEAD:main
