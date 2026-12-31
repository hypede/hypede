"""Облачный помощник HypeDE: чат ходит к серверу через аккаунт HypeDE."""

from __future__ import annotations

import os
import sys
import threading
from pathlib import Path

for path in (os.environ.get("HYPEDE_ACCOUNT_DIR"), "/usr/share/hypede/account",
             str(Path(__file__).resolve().parents[2] / "account")):
    if path and (Path(path) / "hypede_account").is_dir():
        sys.path.insert(0, path)
        break

from hypede_account import client  # noqa: E402


def state() -> dict:
    me = client.profile()
    return {"signedIn": client.signed_in(), "name": me.get("displayName") or me.get("handle"),
            "emailVerified": me.get("emailVerified", False)}


def limits() -> dict:
    try:
        return client.limits()
    except client.ApiError as e:
        return {"error": e.explain()}


def ask(messages: list, push) -> None:
    """Ответ по кусочкам в push(событие) — из отдельного потока."""
    def run():
        try:
            for event in client.chat(messages):
                push(event)
        except client.ApiError as e:
            push({"error": e.explain()})
        except ValueError:
            push({"error": client.ApiError(502, "").explain()})
    threading.Thread(target=run, daemon=True).start()
