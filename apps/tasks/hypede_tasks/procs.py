"""Процессы пользователя, собранные в задачи."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field

PAGE_SIZE = os.sysconf("SC_PAGE_SIZE")
CLOCK_TICKS = os.sysconf("SC_CLK_TCK")


@dataclass
class Proc:
    pid: int
    comm: str
    cmdline: list[str]
    unit: str | None
    ticks: int
    rss: int


@dataclass
class Task:
    key: str
    unit: str | None
    app_id: str | None
    program: str
    pids: list[int] = field(default_factory=list)
    cpu: float = 0.0
    memory: int = 0

    @property
    def can_stop_unit(self) -> bool:
        """Программу можно остановить целиком, остановив её юнит."""
        return bool(self.unit and self.unit.startswith("app-"))


def unescape(name: str) -> str:
    """Имя юнита systemd: «\\x2d» → «-» и т. п."""
    return re.sub(r"\\x([0-9a-fA-F]{2})", lambda m: chr(int(m.group(1), 16)), name)


def unit_from_cgroup(text: str) -> str | None:
    """Самый глубокий юнит (.scope или .service) из /proc/PID/cgroup."""
    for line in text.splitlines():
        path = line.split(":", 2)[-1]
        for part in reversed(path.split("/")):
            if part.endswith((".scope", ".service")):
                return part
    return None


def app_id_from_unit(unit: str | None) -> str | None:
    """Идентификатор программы по соглашению systemd о юнитах программ."""
    if not unit or not unit.startswith("app-"):
        return None
    if unit.endswith(".scope"):
        parts = unit[len("app-"):-len(".scope")].split("-")
        if len(parts) < 2:
            return None
        app = parts[-2]
    elif unit.endswith(".service"):
        body = unit[len("app-"):-len(".service")].split("@", 1)[0]
        app = body.split("-")[-1]
    else:
        return None
    app = unescape(app)
    return app or None


def program_name(comm: str, cmdline: list[str]) -> str:
    """Имя программы: у скриптов — имя скрипта, а не python3 или sh."""
    if cmdline:
        first = os.path.basename(cmdline[0])
        if re.fullmatch(r"(python[0-9.]*|perl|ruby|node|gjs|bash|sh)", first):
            for arg in cmdline[1:]:
                if arg.startswith("-"):
                    continue
                return os.path.basename(arg) or first
        if first:
            return first
    return comm


def parse_stat(text: str) -> tuple[str, int]:
    """пробелы и скобки, поэтому делим по последней «)»."""
    start, end = text.index("("), text.rindex(")")
    comm = text[start + 1:end]
    fields = text[end + 2:].split()
    return comm, int(fields[11]) + int(fields[12])


def _read(path: str) -> str:
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def read_procs(proc_dir: str = "/proc", uid: int | None = None) -> list[Proc]:
    """Процессы пользователя uid (по умолчанию — свои)."""
    uid = os.getuid() if uid is None else uid
    result = []
    for entry in os.listdir(proc_dir):
        if not entry.isdigit():
            continue
        base = os.path.join(proc_dir, entry)
        try:
            if os.stat(base).st_uid != uid:
                continue
            comm, ticks = parse_stat(_read(os.path.join(base, "stat")))
            rss = int(_read(os.path.join(base, "statm")).split()[1]) * PAGE_SIZE
            try:
                unit = unit_from_cgroup(_read(os.path.join(base, "cgroup")))
            except OSError:
                unit = None
            cmdline = [a for a in _read(os.path.join(base, "cmdline")).split("\0") if a]
        except (OSError, ValueError, IndexError):
            continue
        if not cmdline and rss == 0:
            continue
        result.append(Proc(int(entry), comm, cmdline, unit, ticks, rss))
    return result


def group(procs: list[Proc], previous: dict[int, int], seconds: float, cpus: int) -> list[Task]:
    """Задачи с загрузкой процессора за последние seconds секунд."""
    tasks: dict[str, Task] = {}
    capacity = max(seconds, 1e-6) * CLOCK_TICKS * max(cpus, 1)
    for proc in procs:
        program = program_name(proc.comm, proc.cmdline)
        if proc.unit and proc.unit.startswith("app-"):
            key = f"unit:{proc.unit}"
            app_id = app_id_from_unit(proc.unit)
        else:
            key = f"program:{proc.unit or ''}:{program}"
            app_id = None
        task = tasks.get(key)
        if task is None:
            task = tasks[key] = Task(key, proc.unit if key.startswith("unit:") else None, app_id, program)
        task.pids.append(proc.pid)
        task.memory += proc.rss
        if proc.pid in previous:
            task.cpu += max(0, proc.ticks - previous[proc.pid]) * 100 / capacity
    return sorted(tasks.values(), key=lambda t: (-t.cpu, -t.memory))


def cpu_count() -> int:
    try:
        return len(os.sched_getaffinity(0))
    except (AttributeError, OSError):
        return os.cpu_count() or 1


def memory_info(path: str = "/proc/meminfo") -> tuple[int, int]:
    """(занято, всего) в байтах."""
    values = {}
    for line in _read(path).splitlines():
        key, _, rest = line.partition(":")
        values[key] = int(rest.split()[0]) * 1024 if rest.split() else 0
    total = values.get("MemTotal", 0)
    return total - values.get("MemAvailable", total), total


def cpu_times(path: str = "/proc/stat") -> tuple[int, int]:
    """(занято, всего) тиков всех ядер с загрузки — для общей загрузки."""
    fields = [int(v) for v in _read(path).splitlines()[0].split()[1:]]
    idle = fields[3] + (fields[4] if len(fields) > 4 else 0)
    total = sum(fields[:8])
    return total - idle, total
