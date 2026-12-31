#!/bin/bash
# Собирает живой ISO HypeOS для x86_64
set -euo pipefail

repo=$(realpath "$1")
out=$(realpath -m "$2")
here=$(dirname "$(realpath "$0")")
work=${WORK:-/var/tmp/hypede-iso}
profile=$work/profile

PACKAGES=(
    linux mkinitcpio mkinitcpio-archiso syslinux grub efibootmgr
    arch-install-scripts rsync dosfstools sudo nano less man-db
    gdm gnome-shell gnome-session gnome-keyring gnome-control-center
    xdg-user-dirs-gtk xdg-desktop-portal-gnome ptyxis
    gnome-text-editor gnome-calculator gnome-weather loupe papers firefox
    noto-fonts noto-fonts-emoji
    pipewire pipewire-pulse pipewire-alsa wireplumber gst-plugins-good gst-libav
    plasma-nm plasma-pa bluedevil bluez kde-cli-tools kinfocenter plasma-desktop
    power-profiles-daemon webkitgtk-6.0
    virtualbox-guest-utils
    networkmanager openssh git base-devel
    hypede-git
)

[[ -f /.dockerenv ]] && ! grep -q '^DisableSandbox' /etc/pacman.conf &&
    sed -i '/^\[options\]/a DisableSandbox' /etc/pacman.conf
pacman-key --init >/dev/null
pacman-key --populate >/dev/null
pacman -Syu --noconfirm --needed archiso grub

rm -rf "$work"
mkdir -p "$work" "$out"
cp -r /usr/share/archiso/configs/baseline "$profile"

# Пакеты
printf '%s\n' "${PACKAGES[@]}" >> "$profile/packages.x86_64"
# Консольный вариант гостевых утилит VirtualBox заменяем полным
sed -i '/^virtualbox-guest-utils-nox$/d; /^cloud-init$/d' "$profile/packages.x86_64"

# Сборка берёт HypeDE из локального репозитория
sed -i '/^\[core\]/i [hypede]\nSigLevel = Optional TrustAll\nServer = file://'"$repo"'\n' "$profile/pacman.conf"
mkdir -p "$profile/airootfs/etc"
# Адрес — тот репозиторий, где идёт сборка. Последним, чтобы не подменял пакеты системы
{ sed '/^DisableSandbox/d' /etc/pacman.conf
  printf '\n[hypede]\nSigLevel = Optional TrustAll\nServer = https://github.com/%s/releases/download/repo-$arch\n' "${GITHUB_REPOSITORY:-hypede/hypede}"
} > "$profile/airootfs/etc/pacman.conf"

# Сеть в baseline
a=$profile/airootfs
rm -rf "$a/etc/systemd/system/cloud-init.target.wants" "$a/etc/systemd/network" \
    "$a/etc/systemd/networkd.conf.d" "$a/etc/systemd/resolved.conf.d" \
    "$a/etc/systemd/system/network-online.target.wants" "$a/etc/systemd/system/sockets.target.wants" \
    "$a/etc/systemd/system/systemd-networkd-wait-online.service.d" "$a/etc/ssh/sshd_config.d/10-archiso.conf"
rm -f "$a"/etc/systemd/system/multi-user.target.wants/{systemd-networkd,systemd-resolved,sshd}.service
# Его включает и сам пакет systemd
ln -s /dev/null "$a/etc/systemd/system/systemd-networkd.service"
ln -s /dev/null "$a/etc/systemd/system/systemd-networkd.socket"
cp -r "$here/airootfs/." "$a/"
# Имя системы — HypeOS
version=$(grep -m1 -o 'HYPEDE_RELEASE.*"[^"]*"' "$here/../../apps/settings/src/main.rs" | cut -d'"' -f2)
cat > "$a/etc/os-release" <<OSRELEASE
NAME="HypeOS"
PRETTY_NAME="HypeOS ${version}"
ID=hypeos
ID_LIKE=arch
BUILD_ID=rolling
VERSION_ID=${version,,}
ANSI_COLOR="38;2;124;77;255"
HOME_URL="https://hypede.xyz/"
DOCUMENTATION_URL="https://hypede.xyz/wiki/"
SUPPORT_URL="https://t.me/hypede_dev"
BUG_REPORT_URL="https://github.com/${GITHUB_REPOSITORY:-hypede/hypede}/issues"
LOGO=hypede
OSRELEASE
ln -s /usr/lib/systemd/system/graphical.target "$a/etc/systemd/system/default.target"
ln -s /usr/lib/systemd/system/gdm.service "$a/etc/systemd/system/display-manager.service"
for unit in /usr/lib/systemd/system/NetworkManager.service /etc/systemd/system/hypede-live.service; do
    ln -s "$unit" "$a/etc/systemd/system/multi-user.target.wants/"
done

# Имя образа и пункты меню загрузки
sed -i 's/^iso_name=.*/iso_name="hypeos"/;
        s/^iso_label=.*/iso_label="HYPEOS_$(date --date="@${SOURCE_DATE_EPOCH:-$(date +%s)}" +%Y%m)"/;
        s|^iso_publisher=.*|iso_publisher="HypeOS <https://hypede.xyz>"|;
        s/^iso_application=.*/iso_application="HypeOS Live"/' "$profile/profiledef.sh"
sed -i '/^file_permissions=(/a\  ["/usr/local/bin/hypede-install"]="0:0:755"\n  ["/usr/local/bin/hypede-live-setup"]="0:0:755"' "$profile/profiledef.sh"
sed -i 's/Arch Linux (/HypeOS (/; s/^timeout=.*/timeout=3/' "$profile/grub/grub.cfg"
sed -i 's/Arch Linux (/HypeOS (/' "$profile/syslinux/syslinux-linux.cfg" "$profile/efiboot/loader/entries/01-archiso-linux.conf"
sed -i 's/^TIMEOUT .*/TIMEOUT 30/' "$profile/syslinux/syslinux.cfg"
sed -i 's/^timeout .*/timeout 3/' "$profile/efiboot/loader/loader.conf"

mkarchiso -v -w "$work/work" -o "$out" "$profile"
rm -rf "$work"
ls -lh "$out"
