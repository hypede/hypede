"""Логика установщика без интерфейса."""

from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass, field

MIN_DISK = 8 * 1024 ** 3
BOOT_MOUNT = "/run/archiso/bootmnt"

# Доли общего хода установки
STEPS = {
    "partition": (0, 3),
    "copy": (3, 75),
    "configure": (75, 80),
    "desktops": (80, 95),
    "bootloader": (95, 99),
    "done": (100, 100),
}


@dataclass(frozen=True)
class Desktop:
    """Рабочий стол на выбор."""
    id: str
    name: str
    session: str
    packages: tuple[str, ...] = ()
    size_mb: int = 0
    included: bool = False
    expert: bool = False
    x11: bool = False
    aur: bool = False


DESKTOPS = (
    Desktop("hypede", "HypeDE", "hypede", included=True),
    Desktop("gnome", "GNOME", "gnome", included=True),
    Desktop("plasma", "KDE Plasma", "plasma", ("plasma-meta", "konsole", "dolphin", "ark", "spectacle"), 900),
    Desktop("cosmic", "COSMIC", "cosmic", ("cosmic",), 400),
    Desktop("cinnamon", "Cinnamon", "cinnamon", ("cinnamon", "gnome-terminal", "xorg-server"), 350, x11=True),
    Desktop("xfce", "Xfce", "xfce", ("xfce4", "xfce4-goodies", "xorg-server"), 300, x11=True),
    Desktop("hyprland", "Hyprland", "hyprland", ("hyprland", "kitty", "wofi", "waybar", "xdg-desktop-portal-hyprland"),
            150, expert=True),
    Desktop("niri", "Niri", "niri", ("niri", "alacritty", "fuzzel", "waybar", "xwayland-satellite"), 120, expert=True),
    Desktop("mango", "MangoWC", "mango", ("mangowc", "foot", "wofi", "waybar"), 80, expert=True, aur=True),
    Desktop("openbox", "Openbox", "openbox", ("openbox", "obconf-qt", "tint2", "xterm", "xorg-server"), 60,
            expert=True, x11=True),
)
BY_ID = {d.id: d for d in DESKTOPS}


def packages_for(ids) -> list[str]:
    """Пакеты для выбранных рабочих столов, без повторов, по порядку."""
    out: list[str] = []
    for i in ids:
        if BY_ID[i].aur:
            continue
        for pkg in BY_ID[i].packages:
            if pkg not in out:
                out.append(pkg)
    return out


def download_mb(ids) -> int:
    return sum(BY_ID[i].size_mb for i in ids if not BY_ID[i].included)

USER_RE = re.compile(r"^[a-z_][a-z0-9_-]{0,31}$")
HOST_RE = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?$")

# Кириллица → латиница для имени пользователя
_TRANSLIT = dict(zip(
    "абвгдеёжзийклмнопрстуфхцчшщъыьэюяіїєґ",
    ["a", "b", "v", "g", "d", "e", "e", "zh", "z", "i", "y", "k", "l", "m", "n", "o", "p",
     "r", "s", "t", "u", "f", "kh", "ts", "ch", "sh", "shch", "", "y", "", "e", "yu", "ya",
     "i", "yi", "ye", "g"],
))


@dataclass
class Disk:
    path: str
    size: int
    model: str = ""
    transport: str = ""
    removable: bool = False
    systems: list[str] = field(default_factory=list)


def username_from(fullname: str) -> str:
    """Первое слово полного имени латиницей: «Анна Петрова» → «anna»."""
    word = (fullname.strip().split() or [""])[0].lower()
    latin = "".join(_TRANSLIT.get(c, c) for c in word)
    latin = re.sub(r"[^a-z0-9_-]", "", latin)
    if latin and not re.match(r"[a-z_]", latin):
        latin = "u" + latin
    latin = latin[:32]
    return latin if latin and latin != "root" else ""


def hostname_from(username: str) -> str:
    return f"{username}-pc" if username else "hypede"


def valid_username(name: str) -> bool:
    return bool(USER_RE.match(name)) and name != "root"


def valid_hostname(name: str) -> bool:
    return bool(HOST_RE.match(name))


def _systems(node: dict) -> list[str]:
    """Какие системы уже есть на диске — по файловым системам разделов."""
    found: list[str] = []
    for child in node.get("children") or []:
        fs = (child.get("fstype") or "").lower()
        label = (child.get("label") or "").lower()
        if fs in ("ntfs", "bitlocker") or "windows" in label:
            name = "Windows"
        elif fs in ("ext4", "btrfs", "xfs", "f2fs", "ext3", "ext2"):
            name = "Linux"
        elif fs == "apfs" or fs == "hfsplus":
            name = "macOS"
        else:
            name = ""
        if name and name not in found:
            found.append(name)
        found.extend(s for s in _systems(child) if s not in found)
    return found


def parse_disks(lsblk_json: str, boot_disk: str = "") -> list[Disk]:
    """Диски для установки из вывода `lsblk -J -b -o …`."""
    disks = []
    for node in json.loads(lsblk_json).get("blockdevices", []):
        path = node.get("path") or "/dev/" + node.get("name", "")
        if node.get("type") != "disk" or node.get("ro") in (True, "1", 1):
            continue
        if "zram" in path or path == boot_disk:
            continue
        size = int(node.get("size") or 0)
        if size < MIN_DISK:
            continue
        disks.append(Disk(
            path=path,
            size=size,
            model=(node.get("model") or "").strip(),
            transport=(node.get("tran") or "").strip(),
            removable=node.get("rm") in (True, "1", 1),
            systems=_systems(node),
        ))
    return disks


def boot_disk() -> str:
    """Диск, с которого загружен ISO, — его не предлагаем."""
    try:
        src = subprocess.run(["findmnt", "-no", "SOURCE", BOOT_MOUNT],
                             capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return ""
    if not src:
        return ""
    try:
        parent = subprocess.run(["lsblk", "-no", "PKNAME", src],
                                capture_output=True, text=True, check=True).stdout.split()
    except (OSError, subprocess.CalledProcessError):
        parent = []
    return "/dev/" + parent[0] if parent else src


def list_disks() -> list[Disk]:
    try:
        out = subprocess.run(
            ["lsblk", "-J", "-b", "-o", "NAME,PATH,TYPE,RO,SIZE,MODEL,TRAN,RM,FSTYPE,LABEL"],
            capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return []
    return parse_disks(out, boot_disk())


def overall(step: str, copy_percent: int = 0) -> float:
    """Общий ход установки 0…1 по текущему шагу и проценту копирования."""
    start, end = STEPS.get(step, (0, 0))
    if step == "copy":
        return (start + (end - start) * max(0, min(100, copy_percent)) / 100) / 100
    return start / 100


def parse_line(line: str) -> tuple[str, str] | None:
    """Строка движка установки → (вид, значение): STEP, PROGRESS, WARN или ERROR."""
    for kind in ("STEP", "PROGRESS", "WARN", "ERROR"):
        if line.startswith(kind + " "):
            return kind, line[len(kind) + 1:].strip()
    return None
