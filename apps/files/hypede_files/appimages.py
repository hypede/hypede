"""AppImage."""

from __future__ import annotations

import glob
import hashlib
import os
import re
import subprocess
import tempfile

PREFIX = "hypede-appimage-"
LIBFUSE2 = "/usr/lib/libfuse.so.2"
# Ключи из .desktop-файла внутри AppImage, которые переносим в свою запись
_KEEP = re.compile(r"^(Name|GenericName|Comment|Keywords|Categories|StartupWMClass|MimeType)(\[[^\]]+\])?$")


def is_type2(path: str) -> bool:
    """AppImage второго типа."""
    try:
        with open(path, "rb") as f:
            head = f.read(11)
    except OSError:
        return False
    return head[:4] == b"\x7fELF" and head[8:11] == b"AI\x02"


def entry_id(path: str) -> str:
    digest = hashlib.sha1(os.path.realpath(path).encode()).hexdigest()[:12]
    return f"{PREFIX}{digest}.desktop"


def app_name(filename: str) -> str:
    """Имя из имени файла."""
    stem = re.sub(r"\.appimage$", "", os.path.basename(filename), flags=re.I)
    cut = re.search(r"[-_ .](?:v?\d|x86|amd64|aarch64|arm64|armhf|i[36]86|linux\b)", stem, re.I)
    name = stem[:cut.start()] if cut else stem
    name = " ".join(w for w in re.split(r"[-_ ]+", name) if w)
    return name if re.search(r"[^\W\d_]", name) else stem


def exec_quote(arg: str) -> str:
    """Аргумент для ключа Exec по спецификации Desktop Entry."""
    arg = arg.replace("%", "%%")
    if re.fullmatch(r"[A-Za-z0-9_@%+=:,./-]+", arg):
        return arg
    return '"' + re.sub(r'(["`$\\])', r"\\\1", arg) + '"'


def keyfile_escape(value: str) -> str:
    return (value.replace("\\", "\\\\").replace("\n", "\\n").replace("\t", "\\t")
            .replace("\r", "\\r"))


def read_entry(text: str) -> dict[str, str]:
    """Ключи группы [Desktop Entry] (значения — как в файле, без разбора)."""
    entry: dict[str, str] = {}
    group = None
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            group = line[1:-1]
            continue
        if group == "Desktop Entry" and "=" in line:
            key, value = line.split("=", 1)
            entry.setdefault(key.strip(), value.strip())
    return entry


def compose(path: str, meta: dict[str, str], icon: str, extract_and_run: bool, stamp: str) -> str:
    """Текст записи программы для AppImage по пути path."""
    lines = ["[Desktop Entry]", "Type=Application"]
    kept = {k: v for k, v in meta.items() if _KEEP.match(k)}
    if "Name" not in kept:
        kept["Name"] = keyfile_escape(app_name(path))
    for key in sorted(kept, key=lambda k: (k.split("[")[0], k)):
        lines.append(f"{key}={kept[key]}")
    command = [exec_quote(path), "%U"]
    if extract_and_run:
        command = ["env", "APPIMAGE_EXTRACT_AND_RUN=1", *command]
    lines += [
        "Exec=" + keyfile_escape(" ".join(command)),
        "TryExec=" + keyfile_escape(path),
        "Path=" + keyfile_escape(os.path.dirname(path) or "/"),
        "Icon=" + keyfile_escape(icon or "application-x-executable"),
        "Terminal=false",
        "X-HypeDE-AppImage=" + keyfile_escape(path),
        "X-HypeDE-AppImage-Stamp=" + stamp,
    ]
    return "\n".join(lines) + "\n"


def _stamp(path: str) -> str:
    st = os.stat(path)
    return f"{st.st_size}-{int(st.st_mtime)}"


def _extract(path: str, pattern: str, cwd: str) -> None:
    env = {k: v for k, v in os.environ.items() if k != "APPIMAGE_EXTRACT_AND_RUN"}
    try:
        subprocess.run([path, "--appimage-extract", pattern], cwd=cwd, env=env, timeout=20,
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       check=False)
    except (OSError, subprocess.SubprocessError):
        pass


def _inside(root: str, path: str) -> str | None:
    real = os.path.realpath(path)
    return real if real.startswith(os.path.realpath(root) + os.sep) and os.path.isfile(real) else None


def extract_metadata(path: str) -> tuple[dict[str, str], bytes | None, str]:
    """(ключи .desktop, значок, расширение значка) из AppImage второго типа."""
    if not is_type2(path):
        return {}, None, ""
    with tempfile.TemporaryDirectory(prefix="hypede-appimage-") as work:
        _extract(path, "*.desktop", work)
        root = os.path.join(work, "squashfs-root")
        desktops = sorted(glob.glob(os.path.join(root, "*.desktop"))) or \
            sorted(glob.glob(os.path.join(root, "usr/share/applications/*.desktop")))
        meta: dict[str, str] = {}
        if desktops:
            try:
                with open(desktops[0], encoding="utf-8", errors="replace") as f:
                    meta = read_entry(f.read())
            except OSError:
                meta = {}
        icon_name = meta.get("Icon", "")
        names = [".DirIcon"]
        if icon_name and "/" not in icon_name:
            names += [f"{icon_name}.png", f"{icon_name}.svg"]
        for name in names:
            _extract(path, name, work)
        dir_icon = os.path.join(root, ".DirIcon")
        if os.path.islink(dir_icon) and not os.path.exists(dir_icon):
            target = os.path.normpath(os.path.join(root, os.readlink(dir_icon)))
            if target.startswith(root + os.sep):
                _extract(path, os.path.relpath(target, root), work)
        for candidate in [os.path.join(root, n) for n in names[1:]] + [dir_icon]:
            real = _inside(root, candidate)
            if not real:
                continue
            with open(real, "rb") as f:
                data = f.read(4 * 1024 * 1024)
            if data.startswith(b"\x89PNG"):
                return meta, data, ".png"
            if b"<svg" in data[:4096]:
                return meta, data, ".svg"
        return meta, None, ""


# Классы окон, общие для многих программ
_GENERIC_CLASSES = {"", "apprun", "electron", "python", "python3", "java", "wine", "chromium",
                    "chrome", "google-chrome", "qt", "qtwebengine", "zenity"}


def integrate(path: str, extract_and_run: bool, data_dir: str, wm_class: str = "") -> str | None:
    """Создать или обновить запись программы для AppImage."""
    try:
        stamp = _stamp(path)
    except OSError:
        return None
    apps = os.path.join(data_dir, "applications")
    icons = os.path.join(data_dir, "hypede", "appimages")
    desktop = os.path.join(apps, entry_id(path))
    old: dict[str, str] = {}
    try:
        with open(desktop, encoding="utf-8") as f:
            old = read_entry(f.read())
    except OSError:
        pass
    if old.get("X-HypeDE-AppImage-Stamp") == stamp:
        meta = {k: v for k, v in old.items() if _KEEP.match(k)}
        icon = old.get("Icon", "")
    else:
        meta, data, ext = extract_metadata(path)
        icon = ""
        if data:
            os.makedirs(icons, exist_ok=True)
            base = os.path.join(icons, entry_id(path)[:-len(".desktop")])
            for stale in glob.glob(base + ".*"):
                os.unlink(stale)
            icon = base + ext
            with open(icon, "wb") as f:
                f.write(data)
    if not meta.get("StartupWMClass") and wm_class.lower() not in _GENERIC_CLASSES:
        meta["StartupWMClass"] = keyfile_escape(wm_class)
    text = compose(path, meta, icon, extract_and_run, stamp)
    try:
        os.makedirs(apps, exist_ok=True)
        current = None
        if os.path.exists(desktop):
            with open(desktop, encoding="utf-8") as f:
                current = f.read()
        if current != text:
            tmp = desktop + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(text)
            os.replace(tmp, desktop)
    except OSError:
        return None
    return desktop


def main(argv: list[str]) -> int:
    """hypede-files --integrate-appimage ПУТЬ [--wm-class КЛАСС]"""
    import argparse
    parser = argparse.ArgumentParser(prog="hypede-files --integrate-appimage")
    parser.add_argument("path")
    parser.add_argument("--wm-class", default="")
    args = parser.parse_args(argv)
    data_dir = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
    fuse2 = os.path.exists(LIBFUSE2)
    return 0 if integrate(os.path.abspath(args.path), not fuse2, data_dir, args.wm_class) else 1
