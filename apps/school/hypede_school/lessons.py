"""Уроки Школы Linux и прогресс ученика, без интерфейса."""

from __future__ import annotations

import json
import locale
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
STEP_TYPES = {"text", "command", "task", "quiz"}


# Код языка → файл уроков; белорусскому ближе русские уроки
LANGUAGES = {"ru": "ru", "be": "ru", "uk": "uk", "de": "de"}


def language() -> str:
    """Язык уроков по окружению: ru, uk, de или en."""
    for var in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        value = os.environ.get(var, "")
        if value:
            return LANGUAGES.get(value.split(":")[0][:2].lower(), "en")
    try:
        code = (locale.getlocale()[0] or "")[:2].lower()
    except ValueError:
        code = ""
    return LANGUAGES.get(code, "en")


def load(lang: str | None = None) -> list[dict]:
    lang = lang or language()
    path = os.path.join(HERE, "lessons", f"{lang}.json")
    if not os.path.exists(path):
        path = os.path.join(HERE, "lessons", "en.json")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def normalize(command: str) -> str:
    """Лишние пробелы, «$ » в начале и одинарные кавычки не важны."""
    text = command.strip()
    text = re.sub(r"^\$\s*", "", text)
    text = text.replace("'", '"')
    return re.sub(r"\s+", " ", text)


def check(answer: str, accepted: list[str]) -> bool:
    given = normalize(answer)
    return bool(given) and any(given == normalize(a) for a in accepted)


class Progress:
    """Пройденные уроки и шаг, на котором остановились: ~/.local/share/hypede/school.json."""

    def __init__(self, path: str | None = None):
        base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
        self.path = path or os.path.join(base, "hypede", "school.json")
        self.done: set[str] = set()
        self.steps: dict[str, int] = {}
        try:
            with open(self.path, encoding="utf-8") as f:
                data = json.load(f)
            self.done = set(data.get("done", []))
            self.steps = {k: int(v) for k, v in data.get("steps", {}).items()}
        except (OSError, ValueError, AttributeError):
            pass

    def save(self) -> None:
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"done": sorted(self.done), "steps": self.steps}, f, ensure_ascii=False, indent=1)
        os.replace(tmp, self.path)

    def step(self, lesson_id: str) -> int:
        return self.steps.get(lesson_id, 0)

    def set_step(self, lesson_id: str, step: int) -> None:
        self.steps[lesson_id] = step
        self.save()

    def finish(self, lesson_id: str) -> None:
        self.done.add(lesson_id)
        self.steps.pop(lesson_id, None)
        self.save()

    def reset(self) -> None:
        self.done.clear()
        self.steps.clear()
        self.save()
