"""Школа Linux HypeOS."""

from __future__ import annotations

import gettext
import os
import shlex
import shutil
import sys
import tempfile

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("Gdk", "4.0")

from gi.repository import Adw, Gdk, Gio, GLib, Gtk  # noqa: E402

from . import lessons  # noqa: E402

APP_ID = "dev.hypede.School"
_ = gettext.gettext

# Команды, которые можно запустить из урока
SAFE = {"fastfetch", "clear", "pwd", "ls", "less", "free", "df", "lsblk", "ip", "ping", "uname", "man", "tldr",
        "btop", "htop", "tastgrtch", "find", "cat", "head", "tail", "grep"}

CSS = """
.school-hero { font-size: 24pt; font-weight: 800; }
.school-icon { border-radius: 999px; padding: 10px; background: alpha(@accent_bg_color, 0.15); color: @accent_color; }
.school-command { font-family: monospace; font-size: 13pt; padding: 14px 16px; border-radius: 14px;
  background: alpha(currentColor, 0.07); }
.school-good { color: @success_color; font-weight: 600; }
.school-bad { color: @error_color; font-weight: 600; }
.school-option { padding: 12px 16px; }
.school-option.right { background: alpha(@success_bg_color, 0.25); }
.school-option.wrong { background: alpha(@error_bg_color, 0.2); }
.school-done-icon { color: @accent_fg_color; background: @accent_bg_color; border-radius: 999px; padding: 18px; }
"""


def safe(command: str) -> bool:
    words = command.split()
    if not words or words[0] not in SAFE:
        return False
    return not (words[0] == "pacman" and "-Ss" not in words)


def terminal_argv(command: str) -> list[str] | None:
    """Открыть терминал HypeDE и выполнить в нём команду в оболочке пользователя."""
    terminal = shutil.which("hypede-terminal")
    if not terminal:
        return None
    shell = os.environ.get("SHELL") or "/bin/bash"
    name = os.path.basename(shell)
    if name == "fish":
        return [terminal, "--", shell, "-C", f"echo '$ {command}'; {command}"]
    if name == "bash":
        rc = tempfile.NamedTemporaryFile("w", prefix="hypede-school-", suffix=".bashrc", delete=False)
        rc.write('[[ -r ~/.bashrc ]] && . ~/.bashrc\n')
        rc.write('[[ -r /usr/share/hypede/typofix/hypede-did-you-mean.bash ]] && '
                 '. /usr/share/hypede/typofix/hypede-did-you-mean.bash\n')
        rc.write(f"echo {shlex.quote('$ ' + command)}\n{command}\nrm -f {shlex.quote(rc.name)}\n")
        rc.close()
        return [terminal, "--", shell, "--rcfile", rc.name, "-i"]
    return [terminal, "--", "sh", "-c", f'echo {shlex.quote("$ " + command)}; {command}; exec "$SHELL"']


def label(text: str, *classes: str, xalign: float = 0, **kw) -> Gtk.Label:
    return Gtk.Label(label=text, wrap=True, xalign=xalign, css_classes=list(classes), **kw)


class Lesson(Adw.NavigationPage):
    """Один урок: шаги по очереди, внизу «Назад» и «Дальше»."""

    def __init__(self, window: "School", lesson: dict, number: int):
        super().__init__(title=lesson["title"], tag=lesson["id"])
        self.window = window
        self.lesson = lesson
        self.number = number
        self.steps = lesson["steps"]
        self.index = min(window.progress.step(lesson["id"]), len(self.steps) - 1)

        view = Adw.ToolbarView()
        view.add_top_bar(Adw.HeaderBar())
        self.bar = Gtk.ProgressBar(margin_start=24, margin_end=24, margin_top=4)
        view.add_top_bar(self.bar)
        self.scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True)
        view.set_content(self.scroll)

        bottom = Gtk.Box(spacing=12, halign=Gtk.Align.CENTER, margin_top=12, margin_bottom=20)
        self.back = Gtk.Button(label=_("Back"), css_classes=["pill"], width_request=140)
        self.back.connect("clicked", lambda *_a: self.show(self.index - 1))
        self.next = Gtk.Button(label=_("Continue"), css_classes=["pill", "suggested-action"], width_request=200)
        self.next.connect("clicked", self._next)
        bottom.append(self.back)
        bottom.append(self.next)
        view.add_bottom_bar(bottom)
        self.set_child(view)
        self.show(self.index)

    def show(self, index: int):
        self.index = max(0, min(index, len(self.steps) - 1))
        self.window.progress.set_step(self.lesson["id"], self.index)
        self.bar.set_fraction((self.index + 1) / len(self.steps))
        step = self.steps[self.index]
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        box.append(label(_("Lesson %d · step %d of %d") % (self.number, self.index + 1, len(self.steps)),
                         "dim-label", "caption"))
        build = {"text": self._text, "command": self._command, "task": self._task, "quiz": self._quiz}[step["type"]]
        self.next.set_sensitive(True)
        build(box, step)
        last = self.index == len(self.steps) - 1
        self.next.set_label(_("Finish lesson") if last else _("Continue"))
        self.back.set_visible(self.index > 0)
        self.scroll.set_child(Adw.Clamp(maximum_size=620, child=box, margin_top=24, margin_bottom=24,
                                        margin_start=24, margin_end=24))

    # Виды шагов

    def _text(self, box, step):
        box.append(label(step["title"], "title-1"))
        box.append(label(step["body"], selectable=False))

    def _command(self, box, step):
        box.append(label(_("Command"), "title-2"))
        cmd = Gtk.Box(spacing=8, css_classes=["school-command"])
        cmd.append(Gtk.Label(label=step["command"], selectable=True, xalign=0, hexpand=True, wrap=True))
        copy = Gtk.Button(icon_name="edit-copy-symbolic", css_classes=["flat", "circular"],
                          tooltip_text=_("Copy"), valign=Gtk.Align.CENTER)
        copy.connect("clicked", lambda *_a: self._copy(step["command"]))
        cmd.append(copy)
        box.append(cmd)
        box.append(label(step["explain"]))
        if safe(step["command"]) and terminal_argv("true"):
            run = Gtk.Button(label=_("Try in Terminal"), css_classes=["pill"], halign=Gtk.Align.START)
            run.connect("clicked", lambda *_a: self._run(step["command"]))
            box.append(run)
        else:
            box.append(label(_("This command changes files or the system, so try it only when you need it."),
                             "dim-label", "caption"))

    def _task(self, box, step):
        box.append(label(_("Your turn"), "title-2"))
        box.append(label(step["prompt"], "title-4"))
        entry = Gtk.Entry(placeholder_text=_("Type the command"), css_classes=["school-command"])
        feedback = label("")
        hint_button = Gtk.Button(label=_("Show the answer"), css_classes=["flat"], halign=Gtk.Align.START,
                                 visible=False)
        check = Gtk.Button(label=_("Check"), css_classes=["pill"], halign=Gtk.Align.START)
        tries = {"n": 0}

        def verify(*_a):
            if lessons.check(entry.get_text(), step["answers"]):
                feedback.set_label(_("Correct! 🎉"))
                feedback.set_css_classes(["school-good"])
                self.next.set_sensitive(True)
                self.next.grab_focus()
            else:
                tries["n"] += 1
                feedback.set_label(_("Not quite. Hint: %s") % step["hint"])
                feedback.set_css_classes(["school-bad"])
                hint_button.set_visible(tries["n"] >= 2)

        def reveal(*_a):
            entry.set_text(step["answers"][0])
            verify()

        entry.connect("activate", verify)
        check.connect("clicked", verify)
        hint_button.connect("clicked", reveal)
        box.append(entry)
        row = Gtk.Box(spacing=12)
        row.append(check)
        row.append(hint_button)
        box.append(row)
        box.append(feedback)
        self.next.set_sensitive(False)
        GLib.idle_add(lambda: entry.grab_focus() and False)

    def _quiz(self, box, step):
        box.append(label(_("Question"), "title-2"))
        box.append(label(step["question"], "title-4"))
        group = Gtk.ListBox(css_classes=["boxed-list"], selection_mode=Gtk.SelectionMode.NONE)
        explain = label("")
        rows = []

        def picked(_list, row):
            right = row.get_index() == step["answer"]
            for i, r in enumerate(rows):
                r.remove_css_class("right")
                r.remove_css_class("wrong")
                if i == step["answer"]:
                    r.add_css_class("right")
            if not right:
                row.add_css_class("wrong")
            explain.set_label((_("Right! ") if right else _("Not this one. ")) + step["explain"])
            explain.set_css_classes([] if right else [])
            self.next.set_sensitive(True)

        for option in step["options"]:
            row = Gtk.ListBoxRow(child=label(option, "school-option"), activatable=True)
            rows.append(row)
            group.append(row)
        group.connect("row-activated", picked)
        box.append(group)
        box.append(explain)
        self.next.set_sensitive(False)

    # Действия

    def _copy(self, text: str):
        Gdk.Display.get_default().get_clipboard().set(text)
        self.window.toast(_("Copied"))

    def _run(self, command: str):
        argv = terminal_argv(command)
        if argv:
            Gio.Subprocess.new(argv, Gio.SubprocessFlags.NONE)

    def _next(self, *_a):
        if self.index < len(self.steps) - 1:
            self.show(self.index + 1)
            return
        self.window.progress.finish(self.lesson["id"])
        self.window.refresh()
        self.window.nav.push(self.window.done_page(self.lesson, self.number))


class School(Adw.ApplicationWindow):
    def __init__(self, app: Adw.Application):
        super().__init__(application=app, title=_("Linux School"), default_width=820, default_height=680)
        self.lessons = lessons.load()
        self.progress = lessons.Progress()
        self.toasts = Adw.ToastOverlay()
        self.nav = Adw.NavigationView()
        self.toasts.set_child(self.nav)
        self.set_content(self.toasts)
        self.nav.add(self._home())

    def toast(self, text: str):
        self.toasts.add_toast(Adw.Toast(title=text, timeout=2))

    # Главная

    def _home(self) -> Adw.NavigationPage:
        view = Adw.ToolbarView()
        header = Adw.HeaderBar()
        menu = Gio.Menu()
        menu.append(_("Start over"), "win.reset")
        header.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu, tooltip_text=_("Menu")))
        action = Gio.SimpleAction.new("reset", None)
        action.connect("activate", self._confirm_reset)
        self.add_action(action)
        view.add_top_bar(header)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        top = Gtk.Box(spacing=18)
        top.append(Gtk.Image(icon_name="utilities-terminal-symbolic", pixel_size=40, css_classes=["school-icon"],
                             valign=Gtk.Align.START))
        intro = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, hexpand=True)
        intro.append(label(_("Linux School"), "school-hero"))
        intro.append(label(_("Short lessons about the terminal: moving around folders, files, installing "
                             "programs and getting help. About five minutes each."), "dim-label"))
        top.append(intro)
        box.append(top)
        self.total = Gtk.ProgressBar(show_text=True)
        box.append(self.total)
        self.list = Adw.PreferencesGroup()
        box.append(self.list)
        self.rows: list[Gtk.Widget] = []
        self.refresh()

        scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True)
        scroll.set_child(Adw.Clamp(maximum_size=660, child=box, margin_top=24, margin_bottom=24,
                                   margin_start=24, margin_end=24))
        view.set_content(scroll)
        return Adw.NavigationPage(title=_("Linux School"), tag="home", child=view)

    def refresh(self):
        for row in self.rows:
            self.list.remove(row)
        self.rows = []
        done = sum(1 for l in self.lessons if l["id"] in self.progress.done)
        self.total.set_fraction(done / len(self.lessons))
        self.total.set_text(_("%d of %d lessons done") % (done, len(self.lessons)))
        for n, lesson in enumerate(self.lessons, 1):
            row = Adw.ActionRow(title=f"{n}. {lesson['title']}", subtitle=lesson["summary"], activatable=True)
            row.add_prefix(Gtk.Image(icon_name=lesson["icon"], css_classes=["school-icon"]))
            if lesson["id"] in self.progress.done:
                row.add_suffix(Gtk.Image(icon_name="object-select-symbolic", css_classes=["school-good"],
                                         tooltip_text=_("Done")))
            elif self.progress.step(lesson["id"]):
                row.add_suffix(Gtk.Label(label=_("Step %d of %d") % (self.progress.step(lesson["id"]) + 1,
                                                                     len(lesson["steps"])),
                                         css_classes=["dim-label", "caption"]))
            row.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
            row.connect("activated", lambda _r, l=lesson, i=n: self.open(l, i))
            self.list.add(row)
            self.rows.append(row)

    def open(self, lesson: dict, number: int):
        self.nav.push(Lesson(self, lesson, number))

    def _confirm_reset(self, *_a):
        dialog = Adw.AlertDialog(heading=_("Start over?"),
                                 body=_("Your progress in every lesson will be cleared."))
        dialog.add_response("cancel", _("Cancel"))
        dialog.add_response("reset", _("Start over"))
        dialog.set_response_appearance("reset", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.connect("response", lambda _d, r: r == "reset" and (self.progress.reset(), self.refresh()))
        dialog.present(self)

    # Урок пройден

    def done_page(self, lesson: dict, number: int) -> Adw.NavigationPage:
        view = Adw.ToolbarView()
        view.add_top_bar(Adw.HeaderBar(show_title=False))
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16, valign=Gtk.Align.CENTER, vexpand=True)
        box.append(Gtk.Image(icon_name="starred-symbolic", pixel_size=48, css_classes=["school-done-icon"],
                             halign=Gtk.Align.CENTER))
        box.append(label(_("Lesson complete!"), "title-1", xalign=0.5))
        box.append(label(lesson["title"], "dim-label", xalign=0.5))
        buttons = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, halign=Gtk.Align.CENTER, margin_top=12)
        if number < len(self.lessons):
            nxt = self.lessons[number]
            go = Gtk.Button(label=_("Next lesson: %s") % nxt["title"], css_classes=["pill", "suggested-action"])
            go.connect("clicked", lambda *_a: (self.nav.pop_to_tag("home"), self.open(nxt, number + 1)))
            buttons.append(go)
        else:
            box.append(label(_("That was the last lesson. You know the basics of the Linux terminal!"), xalign=0.5))
        home = Gtk.Button(label=_("All lessons"), css_classes=["pill"])
        home.connect("clicked", lambda *_a: self.nav.pop_to_tag("home"))
        buttons.append(home)
        box.append(buttons)
        view.set_content(Adw.Clamp(maximum_size=560, child=box))
        return Adw.NavigationPage(title=_("Lesson complete!"), tag="done", child=view, can_pop=False)


class App(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)

    def do_activate(self):
        window = self.get_active_window()
        if not window:
            provider = Gtk.CssProvider()
            provider.load_from_string(CSS)
            Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), provider,
                                                      Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
            window = School(self)
        window.present()


def main() -> int:
    localedir = os.environ.get("HYPEDE_LOCALEDIR", "/usr/share/locale")
    try:
        import locale
        locale.setlocale(locale.LC_ALL, "")
    except Exception:  # noqa: BLE001 — без локали работаем по-английски
        pass
    gettext.bindtextdomain("hypede", localedir)
    gettext.textdomain("hypede")
    return App().run(sys.argv)
