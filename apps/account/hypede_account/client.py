"""Аккаунт HypeDE: вход в api.extensions.hypede.xyz, токен и облачный помощник. Без GTK.

Токен лежит в связке ключей (Secret Service), а если её нет — в файле с
правами 0600. Профиль без секретов — в ~/.local/share/hypede/account.json:
по нему программы узнают, что вход выполнен, и следят за изменениями.
"""

from __future__ import annotations

import gettext
import json
import os
import secrets
import urllib.error
import urllib.request
from pathlib import Path

API = os.environ.get("HYPEDE_ACCOUNT_API", "https://api.extensions.hypede.xyz").rstrip("/")
SITE = "https://extensions.hypede.xyz/catalog/"
DIR = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "hypede"
PROFILE = DIR / "account.json"
TOKEN_FILE = DIR / "account-token"
_ = gettext.gettext


def N_(text):
    return text


# Ответы сервера, которые стоит показать человеку на его языке
MESSAGES = {
    "wrong email, nickname or password": N_("Wrong email, nickname or password."),
    "enter a valid email": N_("Enter a valid email."),
    "the password must be at least 10 characters": N_("The password must be at least 10 characters."),
    "the nickname must be 3–24 Latin letters, digits, _ or -":
        N_("The nickname must be 3–24 Latin letters, digits, _ or -."),
    "this email is already registered": N_("This email is already registered."),
    "this nickname is taken": N_("This nickname is taken."),
    "this account is blocked": N_("This account is blocked."),
    "confirm your email first": N_("Confirm your email first: open the link from the email."),
    "too many requests, try again later": N_("Too many attempts. Try again later."),
    "sign in first": N_("Sign in to your HypeDE account again."),
    "messages_day": N_("You have used today's messages. The limit resets at midnight UTC."),
    "messages_minute": N_("Too many messages in a minute. Wait a little."),
    "input_chars": N_("The message is too long."),
    "input_day": N_("You have used today's input limit. It resets at midnight UTC."),
    "tokens_day": N_("You have used today's answer limit. It resets at midnight UTC."),
    "server_day": N_("The assistant is overloaded today. Try again tomorrow."),
    "busy": N_("Wait for the previous answer."),
    "overloaded": N_("The assistant is overloaded right now. Try again in a minute."),
    "model": N_("The model did not answer. Try again."),
}


class ApiError(Exception):
    def __init__(self, status: int, detail):
        self.status, self.detail = status, detail
        self.code = detail.get("code", "") if isinstance(detail, dict) else str(detail)
        super().__init__(detail.get("message", "") if isinstance(detail, dict) else str(detail))

    def explain(self) -> str:
        if self.code in MESSAGES:
            return _(MESSAGES[self.code])
        if self.status == 503:
            return _("The cloud assistant is not available right now.")
        if self.status == 0:
            return _("No connection to the HypeDE server.")
        return str(self) or _("The HypeDE server returned an error ({code}).").format(code=self.status)


# Токен

def _secret():
    try:
        import gi
        gi.require_version("Secret", "1")
        from gi.repository import Secret
        schema = Secret.Schema.new("dev.hypede.Account", Secret.SchemaFlags.NONE,
                                   {"service": Secret.SchemaAttributeType.STRING})
        return Secret, schema
    except (ImportError, ValueError):
        return None, None


def token() -> str:
    Secret, schema = _secret()
    try:
        if Secret and (value := Secret.password_lookup_sync(schema, {"service": "hypede"}, None)):
            return value
    except Exception:  # нет связки ключей
        pass
    return TOKEN_FILE.read_text().strip() if TOKEN_FILE.is_file() else ""


def _store(value: str) -> None:
    Secret, schema = _secret()
    TOKEN_FILE.unlink(missing_ok=True)
    try:
        if Secret:
            if value:
                Secret.password_store_sync(schema, {"service": "hypede"}, Secret.COLLECTION_DEFAULT,
                                           _("HypeDE account"), value, None)
            else:
                Secret.password_clear_sync(schema, {"service": "hypede"}, None)
            return
    except Exception:
        pass
    if value:
        DIR.mkdir(parents=True, exist_ok=True)
        fd = os.open(TOKEN_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(value)


def profile() -> dict:
    try:
        return json.loads(PROFILE.read_text())
    except (OSError, ValueError):
        return {}


def _save_profile(data: dict) -> dict:
    data = {k: data.get(k) for k in ("handle", "displayName", "email", "emailVerified", "avatar")}
    DIR.mkdir(parents=True, exist_ok=True)
    PROFILE.write_text(json.dumps(data, ensure_ascii=False))
    return data


def signed_in() -> bool:
    return bool(profile()) and bool(token())


# Запросы

def _open(method: str, path: str, data: bytes | None = None, ctype: str = "application/json",
          auth: bool = True, timeout: int = 30):
    headers = {"X-HypeDE": "1", "Accept": "application/json", "User-Agent": "HypeDE"}
    if data is not None:
        headers["Content-Type"] = ctype
    if auth and (value := token()):
        headers["Authorization"] = f"Bearer {value}"
    request = urllib.request.Request(API + path, data=data, method=method, headers=headers)
    try:
        return urllib.request.urlopen(request, timeout=timeout)
    except urllib.error.HTTPError as e:
        try:
            body = json.loads(e.read())
        except ValueError:
            body = {}
        if e.code == 401 and auth:
            sign_out()
        raise ApiError(e.code, body.get("detail") or body.get("error") or e.reason) from None
    except OSError as e:
        raise ApiError(0, str(e)) from None


def call(method: str, path: str, body: dict | None = None, auth: bool = True) -> dict:
    data = None if body is None else json.dumps(body).encode()
    with _open(method, path, data, auth=auth) as response:
        return json.loads(response.read() or b"{}")


def _signed(data: dict) -> dict:
    _store(data.pop("token"))
    return _save_profile(data)


def sign_in(login: str, password: str) -> dict:
    return _signed(call("POST", "/api/auth/login", {"login": login, "password": password, "device": True}, False))


def register(email: str, password: str, handle: str, display: str, lang: str = "en") -> dict:
    return _signed(call("POST", "/api/auth/register", {
        "email": email, "password": password, "handle": handle, "displayName": display,
        "lang": lang, "device": True}, False))


def sign_out() -> None:
    """Забыть вход на этом компьютере; на сайте и других компьютерах он остаётся."""
    _store("")
    PROFILE.unlink(missing_ok=True)


def refresh() -> dict:
    data = call("GET", "/api/me")
    return _save_profile(data) if data.get("handle") else {}


def resend() -> dict:
    return call("POST", "/api/auth/resend")


def limits() -> dict:
    return call("GET", "/api/ai/limits")


def chat(messages: list[dict]):
    """Ответ облачного помощника по кусочкам: {"delta"}, затем {"done"} или {"error"}."""
    with _open("POST", "/api/ai/chat", json.dumps({"messages": messages}).encode(), timeout=180) as response:
        for raw in response:
            line = raw.decode("utf-8", "replace").strip()
            if line.startswith("data: "):
                event = json.loads(line[6:])
                if "error" in event:
                    raise ApiError(502, event)
                yield event


def _multipart(fields: dict, files: dict) -> tuple[bytes, str]:
    boundary = "hypede" + secrets.token_hex(12)
    out = []
    for name, value in fields.items():
        out.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode())
    for name, (filename, data, ctype) in files.items():
        out.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"; filename="{filename}"\r\n'
                   f'Content-Type: {ctype}\r\n\r\n'.encode() + data + b"\r\n")
    out.append(f"--{boundary}--\r\n".encode())
    return b"".join(out), f"multipart/form-data; boundary={boundary}"


def publish_theme(data: bytes, name: str, summary: str, item_id: str = "", preview: bytes | None = None) -> dict:
    """Тема на проверку в каталог: новая или новая версия уже опубликованной."""
    files = {"file": ("theme.json", data, "application/json")}
    if item_id:
        body, ctype = _multipart({"accept_terms": "true"}, files)
        path = f"/api/items/{item_id}/versions"
    else:
        if preview:
            files["preview"] = ("preview.png", preview, "image/png")
        body, ctype = _multipart({"kind": "theme", "name": name[:60], "summary": summary[:140],
                                  "accept_terms": "true"}, files)
        path = "/api/items"
    with _open("POST", path, body, ctype, timeout=120) as response:
        return json.loads(response.read())
