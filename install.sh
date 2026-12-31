#!/usr/bin/env bash
# HypeDE for Arch Linux, CachyOS and Arch Linux ARM: install, update, change the version, remove.
#   curl -fsSL https://hypede.xyz/install.sh | bash
#   curl -fsSL https://hypede.xyz/install.sh | bash -s -- --help
set -euo pipefail

VERSIONS=${HYPEDE_RELEASES_REPO:-hypede/alpha-hypede}
ARCHIVE=${HYPEDE_ARCHIVE_INDEX:-https://archive.hypede.xyz/releases.json}
CONF=/etc/pacman.conf
ARCH=$(uname -m)
REPO='[hypede]
SigLevel = Optional TrustAll
Server = https://github.com/hypede/hypede/releases/download/repo-$arch'

usage() {
    cat <<'EOF'
Without options the script opens a menu.

  --release          install the release; pacman -Syu keeps it up to date
  --beta, --alpha    install the newest beta or alpha
  --version 1.0.0    install a version from --list
  --list             show all versions
  --update           update the system and HypeDE
  --reinstall        install the current version again
  --hold, --unhold   keep this version when you run pacman -Syu, or stop keeping it
  --uninstall        remove HypeDE
  --yes              answer yes to pacman
EOF
}

say() { printf '\033[1;34m==>\033[0m %s\n' "$*"; }
die() { printf '\033[1;31merror:\033[0m %s\n' "$*" >&2; exit 1; }
confirm() { local answer=""; read -r -p "$1 [y/N] " answer || true; [[ $answer == [yYдД]* ]]; }
root() { if [ "$(id -u)" -eq 0 ]; then "$@"; else sudo "$@"; fi; }
pac() { root pacman ${YES:+--noconfirm} "$@"; }
installed() { pacman -Q hypede-git 2>/dev/null | cut -d' ' -f2; }

# Versions for this computer, newest first: number, date, package, checksums
load_versions() {
    { curl -fsSL "https://api.github.com/repos/$VERSIONS/releases?per_page=100" 2>/dev/null || curl -fsSL "$ARCHIVE"; } |
        grep -oE '"(tag_name|published_at|browser_download_url)": *"[^"]*"' | awk -F'"' -v arch="$ARCH" '
            function flush() {
                if (pkg && sums && tag ~ /^v[0-9.]+(-(alpha|beta))?$/) {
                    sub(/^v/, "", tag); sub(/-/, "~", tag); print tag, date, pkg, sums
                }
                pkg = sums = ""
            }
            $2 == "tag_name" { flush(); tag = $4 }
            $2 == "published_at" { date = substr($4, 1, 10) }
            $4 ~ ("/hypede-git-[^/]*-" arch "\\.pkg\\.tar\\.[a-z]+$") { pkg = $4 }
            $4 ~ "/SHA256SUMS$" { sums = $4 }
            END { flush() }' | sort -rV | sed 's/~/-/'
}

# First version that matches: "^[0-9.]+ " is the release, "-beta " the beta
find_version() { grep -Em1 -e "$1" <<<"$ALL"; }

# Names of versions
title() {
    case $1 in
        *-alpha) echo "HypeDE_${1%-*}ALPHA" ;;
        *-beta) echo "HypeDE ${1%-*} Beta" ;;
        *) echo "HypeDE $1 Release" ;;
    esac
}
installed_title() {
    local version
    version=$(installed)
    version=${version#*:}
    version=${version%%.r*}
    version=${version/ALPHA/-alpha}
    title "${version/BETA/-beta}"
}

# Compare the installed package with a version
older_than() {
    local pkg
    read -r _ _ pkg _ <<<"$1"
    pkg=${pkg##*/hypede-git-}
    pkg=${pkg%-*.pkg.*}
    [ "$(vercmp "$(installed)" "${pkg/./:}")" -lt 0 ]
}

# HypeDE repository in pacman.conf
add_repo() {
    grep -qxF "${REPO##*$'\n'}" "$CONF" && return
    say "Adding the HypeDE repository to $CONF (the old file is $CONF.hypede-backup)."
    root cp "$CONF" "$CONF.hypede-backup"
    remove_repo
    printf '\n%s\n' "$REPO" | root tee -a "$CONF" >/dev/null
}
remove_repo() {
    local option='[ \t]*(SigLevel|Usage|CacheServer|Server|Include)[^\n]*\n' note='[ \t]*(#[^\n]*)?\n'
    root sed -Ezi "s/\n?\n\[hypede\]\n(($note)*$option)*/\n/" "$CONF"
}

# IgnorePkg in pacman.conf
hold() {
    root sed -i '/^IgnorePkg = hypede-git$/d' "$CONF"
    [ "$1" = off ] || root sed -i '/^\[options\]/a IgnorePkg = hypede-git' "$CONF"
}

done_message() {
    say "Done: $(installed_title). Log out and pick HypeDE on the login screen."
    systemctl is-enabled --quiet display-manager.service 2>/dev/null ||
        say "No login screen is enabled. Turn one on, for example: sudo systemctl enable --now gdm"
}

install_version() {
    local version date pkg sums release
    [ -n "$1" ] || die "there is no such version for $ARCH, see --list."
    read -r version date pkg sums <<<"$1"
    say "Downloading $(title "$version") ($date)."
    curl -fL --progress-bar -o "$TMP/${pkg##*/}" "$pkg"
    curl -fsSL -o "$TMP/SHA256SUMS" "$sums"
    (cd "$TMP" && sha256sum --check --ignore-missing --quiet SHA256SUMS) || die "wrong checksum, nothing is installed."
    grep -q '^\[hypede\]$' "$CONF" || add_repo
    [ -n "$(installed)" ] || pac -Syu
    pac -U "$TMP/${pkg##*/}"
    hold off
    release=$(find_version '^[0-9.]+ ') || true
    if [ -n "$release" ] && older_than "$release"; then
        hold on
        say "This version is older than the release, so pacman -Syu will keep it. Choose Update to get new versions again."
    fi
    done_message
}

update() {
    local before row=""
    before=$(installed)
    grep -q '^\[hypede\]$' "$CONF" || add_repo
    hold off
    pac -Syu
    case $before in
        *ALPHA*) row=$(find_version '^[0-9.]+-') || true ;;
        *BETA*) row=$(find_version '-beta ') || true ;;
    esac
    if [ -n "$row" ] && older_than "$row"; then install_version "$row"; else done_message; fi
}

reinstall() {
    local current row
    current=$(installed)
    row=$(find_version "/hypede-git-${current/:/.}-") || true
    if [ -n "$row" ]; then install_version "$row"; else pac -Syu hypede-git; done_message; fi
}

uninstall() {
    local gone others splash path data=() home=${XDG_CONFIG_HOME:-$HOME/.config}
    gone=$(pacman -Rsp --print-format %n hypede-git)
    others=$(pacman -Qqo /usr/share/{wayland-,x}sessions/*.desktop 2>/dev/null | grep -vxF "$gone") || true
    if [ -z "$others" ]; then
        say "HypeDE is the only desktop here. Install another one first, for example: sudo pacman -S gnome"
        confirm "Remove HypeDE anyway?" || exit 0
    fi
    splash=$(plymouth-set-default-theme 2>/dev/null) || true
    pac -Rns hypede-git
    hold off
    remove_repo
    root rm -f "$CONF.hypede-backup" /etc/sddm.conf.d/hypede-autologin.conf
    [ "$splash" != hypede ] || root plymouth-set-default-theme -R bgrt
    for path in "$home"/{hypede,dconf/hypede,systemd/user/hypede-ai.service} \
        "${XDG_DATA_HOME:-$HOME/.local/share}/hypede" "${XDG_CACHE_HOME:-$HOME/.cache}/hypede"; do
        [ ! -e "$path" ] || data+=("$path")
    done
    if [ ${#data[@]} -gt 0 ]; then
        say "Your HypeDE settings and files are still here:"
        du -sh "${data[@]}"
        if confirm "Delete them too?"; then
            rm -rf "${data[@]}"
            sed -i '/^gtk-decoration-layout=/d' "$home"/gtk-{3,4}.0/settings.ini 2>/dev/null || true
        fi
    fi
    say "HypeDE is removed. Log out and pick another desktop on the login screen."
}

# Numbered list of "action|title|note"
choose() {
    local n=0 row name note
    for row in "$@"; do
        IFS='|' read -r _ name note <<<"$row"
        printf '  \033[1m%2d\033[0m  %-24s \033[2m%s\033[0m\n' $((n += 1)) "$name" "$note" >&2
    done
    read -r -p $'\n'"  Choose 1-$# or press Enter to quit: " n || true
    [[ $n =~ ^[1-9][0-9]?$ && $n -le $# ]] && printf '%s' "${!n%%|*}"
}

menu() {
    local rows=() row channel version date release status="HypeDE is not installed yet"
    ! installed >/dev/null || status="$(installed_title) is installed"
    printf '\n  \033[1;34m%s\033[0m\n\n' "$status" >&2
    release=$(find_version '^[0-9.]+ ') || true
    read -r version date _ <<<"$release"
    rows=("release|Release|$version  $date")
    for channel in Beta Alpha; do
        row=$(find_version "-${channel,} ") || continue
        read -r version date _ <<<"$row"
        [[ $ALL == *"$row"*"$release"* ]] || date+=", older than the release"
        rows+=("${channel,}|$channel|${version%-*}  $date")
    done
    [ -z "$ALL" ] || rows+=("archive|Another version|every release, beta and alpha")
    if installed >/dev/null; then
        rows+=("update|Update|the system and HypeDE" "reinstall|Reinstall|the same version again")
        if grep -q '^IgnorePkg = hypede-git$' "$CONF"; then
            rows+=("unhold|Allow updates|pacman -Syu updates HypeDE again")
        else
            rows+=("hold|Keep this version|pacman -Syu leaves HypeDE alone")
        fi
        rows+=("uninstall|Remove HypeDE|with the packages only it needs")
    fi
    choose "${rows[@]}"
}

archive() {
    local rows=() version date
    while read -r version date _; do rows+=("$version|$(title "$version")|$date"); done <<<"$ALL"
    choose "${rows[@]}"
}

run() {
    local version date
    case $1 in
        release) add_repo; hold off; pac -Syu --needed hypede-git; done_message ;;
        beta|alpha) install_version "$(find_version "-$1 ")" ;;
        archive) version=$(archive) || exit 0; run "$version" ;;
        update|reinstall|uninstall) installed >/dev/null || die "the hypede-git package is not installed."; "$1" ;;
        hold) hold on; say "pacman -Syu keeps this version of HypeDE." ;;
        unhold) hold off; say "pacman -Syu updates HypeDE again." ;;
        list) while read -r version date _; do printf '%-24s %s\n' "$(title "$version")" "$date"; done <<<"$ALL" ;;
        *) install_version "$(find_version "^${1//./\\.}[ -]")" ;;
    esac
}

main() {
    local actions=() action
    YES=""
    while [ $# -gt 0 ]; do
        case $1 in
            --release|--beta|--alpha|--list|--update|--reinstall|--hold|--unhold|--uninstall) actions+=("${1#--}") ;;
            --version) [ $# -gt 1 ] || die "--version needs a number, see --list."; actions+=("${2#v}"); shift ;;
            --yes) YES=1 ;;
            -h|--help) usage; return ;;
            *) die "unknown option $1, see --help." ;;
        esac
        shift
    done
    command -v pacman >/dev/null || die "HypeDE needs Arch Linux, CachyOS or Arch Linux ARM."
    TMP=$(mktemp -d)
    trap 'rm -rf "$TMP"' EXIT
    ALL=""
    [[ "${actions[*]}" =~ ^(release|hold|unhold|uninstall)$ ]] || ALL=$(load_versions) || true
    if [ ${#actions[@]} -eq 0 ]; then
        action=$(menu) || return 0
        actions=("$action")
    fi
    for action in "${actions[@]}"; do run "$action"; done
}

# Answers come from the terminal, even with curl | bash
{ : </dev/tty; } 2>/dev/null && tty=/dev/tty || tty=/dev/null
main "$@" <"$tty"
