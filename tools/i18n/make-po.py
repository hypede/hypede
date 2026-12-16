#!/usr/bin/env python3
"""Собирает po/<язык>.po из po/hypede.pot и словарей tools/i18n/po_<язык>.py."""
import importlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(Path(__file__).parent))

# Язык → название, словарь и формы множественного числа
LANGUAGES = {
    "ru": ("Russian", "RU", "nplurals=3; plural=(n%10==1 && n%100!=11 ? 0 : n%10>=2 && n%10<=4 && (n%100<10 || n%100>=20) ? 1 : 2);"),
    "uk": ("Ukrainian", "UK", "nplurals=3; plural=(n%10==1 && n%100!=11 ? 0 : n%10>=2 && n%10<=4 && (n%100<10 || n%100>=20) ? 1 : 2);"),
    "de": ("German", "DE", "nplurals=2; plural=(n != 1);"),
}

HEADER = '''# {name} translation for HypeDE.
msgid ""
msgstr ""
"Project-Id-Version: hypede\\n"
"PO-Revision-Date: 2026-09-29 00:00+0000\\n"
"Last-Translator: HypeDE contributors\\n"
"Language-Team: {name}\\n"
"Language: {lang}\\n"
"MIME-Version: 1.0\\n"
"Content-Type: text/plain; charset=UTF-8\\n"
"Content-Transfer-Encoding: 8bit\\n"
"Plural-Forms: {plural}\\n"
'''


def unquote(block: str, key: str) -> str | None:
    match = re.search(rf'^{key} ((?:".*"\n?)+)', block + "\n", re.M)
    if not match:
        return None
    parts = re.findall(r'"(.*)"', match.group(1))
    return "".join(parts).encode().decode("unicode_escape").encode("latin-1").decode("utf-8")


def quote(text: str) -> str:
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def build(lang: str, entries: list[str]) -> list[str]:
    name, var, plural_rule = LANGUAGES[lang]
    module = importlib.import_module(f"po_{lang}")
    texts, plurals = getattr(module, var), module.PLURALS
    nforms = int(re.search(r"nplurals=(\d)", plural_rule).group(1))
    out = [HEADER.format(name=name, lang=lang, plural=plural_rule)]
    missing = []
    for entry in entries[1:]:
        entry = entry.strip()
        if not entry:
            continue
        msgid = unquote(entry, "msgid")
        plural = unquote(entry, "msgid_plural")
        comments = "\n".join(line for line in entry.splitlines() if line.startswith("#"))
        lines = [comments] if comments else []
        lines.append(f"msgid {quote(msgid)}")
        if plural is not None:
            forms = plurals.get(msgid)
            if forms is None:
                missing.append(msgid)
                forms = ("",) * nforms
            lines.append(f"msgid_plural {quote(plural)}")
            lines += [f"msgstr[{i}] {quote(form)}" for i, form in enumerate(forms)]
        else:
            text = texts.get(msgid)
            if text is None:
                missing.append(msgid)
                text = ""
            lines.append(f"msgstr {quote(text)}")
        out.append("\n".join(lines) + "\n")
    (ROOT / f"po/{lang}.po").write_text("\n".join(out), encoding="utf-8")
    return missing


entries = (ROOT / "po/hypede.pot").read_text(encoding="utf-8").split("\n\n")
failed = False
for lang in LANGUAGES:
    missing = build(lang, entries)
    if missing:
        failed = True
        print(f"po/{lang}.po — нет перевода:\n  " + "\n  ".join(missing))
    else:
        print(f"po/{lang}.po записан")
sys.exit(1 if failed else 0)
