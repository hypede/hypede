#!/bin/bash
# Настройка HypeDE Touch внутри chroot
set -euo pipefail

echo hypede-touch > /etc/hostname
ln -sf /usr/share/zoneinfo/UTC /etc/localtime
sed -i 's/^#\(en_US.UTF-8\|ru_RU.UTF-8\|uk_UA.UTF-8\|de_DE.UTF-8\)/\1/' /etc/locale.gen
locale-gen >/dev/null
echo LANG=en_US.UTF-8 > /etc/locale.conf

cat > /etc/fstab <<'FSTAB'
LABEL=hypede-root  /           ext4  rw,relatime                                    0 1
LABEL=HYPEDE-ESP   /boot       vfat  rw,relatime,fmask=0077,dmask=0077              0 2
# Общая папка UTM
share              /mnt/share  9p    trans=virtio,version=9p2000.L,rw,nofail,x-systemd.automount  0 0
FSTAB
mkdir -p /mnt/share

sed -i 's/^MODULES=.*/MODULES=(virtio_pci virtio_blk virtio_net virtio_gpu virtio_input 9p 9pnet_virtio)/;
        s/ autodetect / /; s/ kms / /; /^COMPRESSION=/d' /etc/mkinitcpio.conf
echo 'COMPRESSION="cat"' >> /etc/mkinitcpio.conf
mkinitcpio -P

useradd -m -G wheel -c 'HypeDE' -s /bin/bash hypede
echo hypede:hypede | chpasswd
passwd -l root >/dev/null
echo '%wheel ALL=(ALL:ALL) ALL' > /etc/sudoers.d/wheel
chmod 440 /etc/sudoers.d/wheel

# Вход без пароля прямо в сеанс HypeDE
cat > /etc/gdm/custom.conf <<'GDM'
[daemon]
AutomaticLoginEnable=True
AutomaticLogin=hypede
GDM
mkdir -p /var/lib/AccountsService/users
printf '[User]\nSession=hypede\nSystemAccount=false\n' > /var/lib/AccountsService/users/hypede

# HypeDE Touch — сразу в режиме планшета
cat > /usr/share/glib-2.0/schemas/95_hypede-touch.gschema.override <<'OVERRIDE'
[dev.hypede.shell]
tablet-mode='on'
OVERRIDE
glib-compile-schemas /usr/share/glib-2.0/schemas

systemctl enable gdm NetworkManager sshd systemd-timesyncd
# Ждать сеть при загрузке незачем
systemctl disable NetworkManager-wait-online
# Разовую работу первой загрузки делаем здесь
ldconfig
journalctl --update-catalog
systemd-hwdb update
touch /etc/.updated /var/.updated

if [[ ${VARIANT:-full} == lite ]]; then
    cat > /usr/share/glib-2.0/schemas/96_hypede-touch-lite.gschema.override <<'OVERRIDE'
[dev.hypede.shell]
lite-mode=true
desktop-widgets='[{"type":"clock"}]'

[org.gnome.desktop.interface:HypeDE]
enable-animations=false
OVERRIDE
    glib-compile-schemas /usr/share/glib-2.0/schemas
    printf '[zram0]\nzram-size = ram / 2\ncompression-algorithm = lz4\n' > /etc/systemd/zram-generator.conf
    systemctl --global mask localsearch-3.service \
        org.freedesktop.IBus.session.GNOME.service xdg-desktop-portal-gtk.service \
        org.gnome.SettingsDaemon.{Color,Housekeeping,PrintNotifications,Rfkill,ScreensaverProxy,Sharing,Smartcard,UsbProtection,Wacom}.service
    systemctl mask wpa_supplicant.service colord.service
fi

# Служебные значки, которые зависимости кладут в лаунчер
mkdir -p /usr/local/share/applications
for app in org.gnome.Nautilus avahi-discover bssh bvnc lstopo qv4l2 qvidcap; do
    src=/usr/share/applications/$app.desktop
    if [[ -f $src ]]; then
        sed '/^\[Desktop Entry\]/a NoDisplay=true' "$src" > /usr/local/share/applications/$app.desktop
    fi
done

# Свой machine-id каждой копии машины
: > /etc/machine-id
rm -f /var/lib/dbus/machine-id
