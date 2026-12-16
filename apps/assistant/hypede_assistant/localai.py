"""Локальный ИИ HypeDE: llama.cpp и маленькая модель Gemma на этом компьютере.

    hypede-ai install [--model small|large]   поставить движок и модель, включить
    hypede-ai serve                           запустить llama-server (так его
                                              запускает служба hypede-ai.service)
    hypede-ai status                          что установлено и работает ли
    hypede-ai remove                          удалить модель и выключить службу

Движок — пакет llama-cpp (его ставит pacman после пароля администратора),
модель — файл GGUF с Hugging Face в ~/.local/share/hypede/ai. Сервер слушает
только 127.0.0.1, наружу ничего не уходит. Ход установки install печатает
строками JSON: {"step": "engine"|"model"|"service"|"done"|"error", ...} — их
читает тур «Добро пожаловать».
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import urllib.request

if "HypeDE" in os.environ.get("XDG_CURRENT_DESKTOP", "").split(":"):
    os.environ["DCONF_PROFILE"] = "hypede"

from gi.repository import Gio, GLib  # noqa: E402

SCHEMA = "dev.hypede.assistant"
SERVICE = "hypede-ai.service"
PORT = 8765

# Модели
MODELS = {
    "small": {
        "name": "Gemma 3 270M",
        "file": "gemma-3-270m-it-Q8_0.gguf",
        "url": "https://huggingface.co/ggml-org/gemma-3-270m-it-GGUF/resolve/main/gemma-3-270m-it-Q8_0.gguf",
        "size": 291545600,
    },
    "large": {
        "name": "Gemma 3 1B",
        "file": "gemma-3-1b-it-Q4_K_M.gguf",
        "url": "https://huggingface.co/ggml-org/gemma-3-1b-it-GGUF/resolve/main/gemma-3-1b-it-Q4_K_M.gguf",
        "size": 806058240,
    },
}


def data_dir() -> str:
    return os.path.join(GLib.get_user_data_dir(), "hypede", "ai")


def settings() -> Gio.Settings | None:
    source = Gio.SettingsSchemaSource.get_default()
    if source and source.lookup(SCHEMA, True):
        return Gio.Settings(schema_id=SCHEMA)
    return None


def chosen_model() -> str:
    s = settings()
    model = s.get_string("local-model") if s else "small"
    return model if model in MODELS else "small"


def model_path(model: str | None = None) -> str:
    return os.path.join(data_dir(), MODELS[model or chosen_model()]["file"])


def engine() -> str | None:
    return shutil.which("llama-server")


def engine_problem() -> str | None:
    """Почему llama-server не запускается, или None."""
    server = engine()
    if not server:
        return "llama-server is not installed"
    try:
        result = subprocess.run([server, "--version"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.PIPE, text=True, timeout=20,
                                env={**os.environ, "LC_ALL": "C.UTF-8"})
    except (OSError, subprocess.TimeoutExpired) as error:
        return str(error)
    if result.returncode == 0:
        return None
    lines = [line.strip() for line in result.stderr.splitlines() if line.strip()]
    return next((line for line in lines if "error while loading shared libraries" in line),
                lines[-1] if lines else f"llama-server exited with code {result.returncode}")


def report(step: str, **fields) -> None:
    print(json.dumps({"step": step, **fields}), flush=True)


# Почему pacman не поставил пакет
PACMAN_PROBLEMS = (
    ("locked", ("unable to lock database",)),
    ("missing", ("target not found",)),
    ("outdated", ("signature", "unknown trust", "keyring", "invalid or corrupted package", "error: 404",
                  "could not satisfy dependencies", "breaks dependency", "conflicting files", "are in conflict")),
    ("download", ("failed retrieving file", "failed to retrieve", "could not resolve host",
                  "download library error")),
)


def pacman_problem(stderr: str) -> tuple[str, str]:
    """Код причины и строка, которая её называет."""
    lines = [line.strip() for line in stderr.splitlines() if line.strip()]
    text = stderr.lower()
    code = next((code for code, needles in PACMAN_PROBLEMS if any(n in text for n in needles)), "other")
    reasons = [line for line in lines if line.startswith(("error:", "::")) and
               "failed to commit transaction" not in line and "failed to prepare transaction" not in line]
    return code, (reasons or lines or ["llama-cpp was not installed"])[0]


def install_engine() -> bool:
    if engine():
        problem = engine_problem()
        if problem:
            report("error", code="outdated", message=problem)
            return False
        return True
    report("engine")
    if not shutil.which("pacman"):
        report("error", code="missing", message="llama.cpp is not installed and pacman is missing")
        return False
    result = subprocess.run(["pkexec", "pacman", "-S", "--needed", "--noconfirm", "llama-cpp"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
                            env={**os.environ, "LC_ALL": "C.UTF-8"})
    if result.returncode in (126, 127):
        report("error", code="cancelled", message="authentication was cancelled")
        return False
    if result.returncode != 0 or not engine():
        code, message = pacman_problem(result.stderr)
        report("error", code=code, message=message)
        return False
    problem = engine_problem()
    if problem:
        report("error", code="outdated", message=problem)
        return False
    return True


def download_model(model: str) -> bool:
    info = MODELS[model]
    path = model_path(model)
    if os.path.exists(path) and os.path.getsize(path) == info["size"]:
        return True
    os.makedirs(data_dir(), exist_ok=True)
    partial = path + ".part"
    done = os.path.getsize(partial) if os.path.exists(partial) else 0
    request = urllib.request.Request(info["url"], headers={"User-Agent": "HypeDE"})
    if done:
        request.add_header("Range", f"bytes={done}-")
    try:
        with urllib.request.urlopen(request, timeout=60) as response, open(partial, "ab" if done else "wb") as out:
            if done and response.status != 206:
                out.truncate(0)
                done = 0
            last = -1
            while chunk := response.read(1 << 20):
                out.write(chunk)
                done += len(chunk)
                percent = int(done * 100 / info["size"])
                if percent != last:
                    report("model", done=done, total=info["size"], percent=percent)
                    last = percent
    except OSError as error:
        report("error", code="download", message=str(error))
        return False
    if os.path.getsize(partial) != info["size"]:
        report("error", code="download", message="the download is incomplete, try again")
        return False
    os.replace(partial, path)
    return True


def service_text() -> str:
    program = shutil.which("hypede-ai") or os.path.abspath(sys.argv[0])
    return f"""[Unit]
Description=HypeDE local AI (llama.cpp)
After=graphical-session.target
PartOf=graphical-session.target
# Не перезапускать без конца, если сервер не может запуститься.
StartLimitIntervalSec=60
StartLimitBurst=3
# Запускает и останавливает помощник (hypede-assistant): модель держится
# в памяти, только пока окно помощника открыто.

[Service]
ExecStart={program} serve
Restart=on-failure
RestartSec=5
# 1 — нет модели, 127 — llama-server не находит библиотек: перезапуск не поможет.
RestartPreventExitStatus=1 127
Nice=10

"""


def write_service() -> bool:
    """Записать службу; True, если файл изменился."""
    unit_dir = os.path.join(GLib.get_user_config_dir(), "systemd", "user")
    os.makedirs(unit_dir, exist_ok=True)
    path = os.path.join(unit_dir, SERVICE)
    text = service_text()
    try:
        with open(path) as unit:
            if unit.read() == text:
                return False
    except OSError:
        pass
    with open(path, "w") as unit:
        unit.write(text)
    return True


def systemctl(*args: str) -> bool:
    return subprocess.run(["systemctl", "--user", *args], stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL).returncode == 0


def install(model: str) -> int:
    s = settings()
    if s:
        s.set_string("local-model", model)
    if not install_engine() or not download_model(model):
        return 1
    report("service")
    write_service()
    systemctl("daemon-reload")
    systemctl("disable", SERVICE)
    systemctl("restart", SERVICE)
    if s:
        s.set_string("provider", "local")
        s.set_boolean("enabled", True)
    report("done", model=MODELS[model]["name"])
    return 0


def start_for_assistant() -> None:
    """Помощник открылся с локальным ИИ."""
    if not os.path.exists(os.path.join(GLib.get_user_config_dir(), "systemd", "user", SERVICE)):
        return
    if write_service():
        systemctl("daemon-reload")
    if systemctl("is-enabled", "--quiet", SERVICE):
        systemctl("disable", SERVICE)
    systemctl("reset-failed", SERVICE)
    systemctl("start", "--no-block", SERVICE)


def stop_for_assistant() -> None:
    systemctl("stop", "--no-block", SERVICE)


def serve() -> int:
    server = engine()
    path = model_path()
    if not server or not os.path.exists(path):
        print("hypede-ai: run «hypede-ai install» first", file=sys.stderr)
        return 1
    threads = max(1, min(os.cpu_count() or 2, 8) - 1)
    os.execv(server, [server, "-m", path, "--host", "127.0.0.1", "--port", str(PORT), "-c", "8192",
                      "-t", str(threads), "--jinja", "--no-webui"])
    return 0


def status() -> int:
    model = chosen_model()
    installed = os.path.exists(model_path(model))
    running = systemctl("is-active", "--quiet", SERVICE)
    print(json.dumps({"engine": bool(engine()), "engine_error": engine_problem() if engine() else None,
                      "model": MODELS[model]["name"], "installed": installed, "running": running, "port": PORT}))
    return 0


def remove() -> int:
    systemctl("disable", "--now", SERVICE)
    for info in MODELS.values():
        for suffix in ("", ".part"):
            try:
                os.remove(os.path.join(data_dir(), info["file"] + suffix))
            except FileNotFoundError:
                pass
    s = settings()
    if s and s.get_string("provider") == "local":
        s.reset("provider")
    return 0


def main() -> int:
    args = sys.argv[1:]
    command = args[0] if args else "status"
    if command == "install":
        model = args[args.index("--model") + 1] if "--model" in args else "small"
        return install(model if model in MODELS else "small")
    if command == "serve":
        return serve()
    if command == "remove":
        return remove()
    if command == "status":
        return status()
    print(__doc__)
    return 2
