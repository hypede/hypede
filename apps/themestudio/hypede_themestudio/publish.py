"""Публикация темы в каталог extensions.hypede.xyz через аккаунт HypeDE. Без GTK."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

for path in (os.environ.get("HYPEDE_ACCOUNT_DIR"), "/usr/share/hypede/account",
             str(Path(__file__).resolve().parents[2] / "account")):
    if path and (Path(path) / "hypede_account").is_dir():
        sys.path.insert(0, path)
        break

from hypede_account import client as account  # noqa: E402

# Какие темы уже в каталоге: имя темы → id, чтобы следующая отправка стала новой версией
PUBLISHED = account.DIR / "published-themes.json"


def _published() -> dict:
    try:
        return json.loads(PUBLISHED.read_text())
    except (OSError, ValueError):
        return {}


def is_published(name: str) -> bool:
    return name in _published()


def send(doc) -> dict:
    name, done = doc.meta("name"), _published()
    summary = (doc.meta("description") or doc.meta("name"))[:140]
    try:
        result = account.publish_theme(doc.to_json().encode(), name, summary, done.get(name, ""))
    except account.ApiError as e:
        if e.status != 404 or name not in done:
            raise
        done.pop(name)
        result = account.publish_theme(doc.to_json().encode(), name, summary)
    if "item" in result:
        done[name] = result["item"]["id"]
        PUBLISHED.write_text(json.dumps(done, ensure_ascii=False))
    return result
