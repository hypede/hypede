"""Окно «Аккаунт HypeDE»: вход, регистрация, почта и лимиты облачного помощника."""

from __future__ import annotations

import gettext
import json
import locale
import os
import sys
import threading

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Adw, Gio, GLib, Gtk  # noqa: E402

from . import client, look  # noqa: E402

APP_ID = "dev.hypede.Account"
_ = gettext.gettext


def background(work, done):
    """work() в потоке, done(результат, ошибка) — в главном."""
    def run():
        try:
            result, error = work(), None
        except client.ApiError as e:
            result, error = None, e
        GLib.idle_add(lambda: done(result, error) and False)
    threading.Thread(target=run, daemon=True).start()


def group(title="", description=""):
    return Adw.PreferencesGroup(title=title, description=description)


def wide_button(label, css="suggested-action"):
    button = Gtk.Button(label=label, halign=Gtk.Align.CENTER, margin_top=12)
    button.add_css_class("pill")
    button.add_css_class(css)
    return button


class Window(Adw.ApplicationWindow):
    def __init__(self, app, page="signin"):
        super().__init__(application=app, title=_("HypeDE account"), default_width=520, default_height=640)
        self.toasts = Adw.ToastOverlay()
        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        view = Adw.ToolbarView(content=self.toasts)
        view.add_top_bar(Adw.HeaderBar())
        self.toasts.set_child(self.stack)
        self.set_content(view)
        self.stack.add_named(self._signin_page(), "signin")
        self.stack.add_named(self._register_page(), "register")
        self.account = Adw.PreferencesPage()
        self.stack.add_named(self.account, "account")
        if client.signed_in():
            self.show_account()
        else:
            self.stack.set_visible_child_name(page)

    def say(self, text):
        self.toasts.add_toast(Adw.Toast(title=text, timeout=4))

    def _page(self, title, description, *groups):
        page = Adw.PreferencesPage()
        head = Adw.StatusPage(icon_name="avatar-default-symbolic", title=title, description=description)
        head.add_css_class("compact")
        top = group()
        top.add(head)
        page.add(top)
        for g in groups:
            page.add(g)
        return page

    def _signin_page(self):
        fields = group()
        self.login = Adw.EntryRow(title=_("Email or nickname"))
        self.password = Adw.PasswordEntryRow(title=_("Password"))
        self.password.connect("entry-activated", lambda *_a: self._sign_in())
        fields.add(self.login)
        fields.add(self.password)
        self.signin_button = wide_button(_("Sign in"))
        self.signin_button.connect("clicked", lambda *_a: self._sign_in())
        create = Gtk.Button(label=_("Create an account"), halign=Gtk.Align.CENTER)
        create.add_css_class("flat")
        create.connect("clicked", lambda *_a: self.stack.set_visible_child_name("register"))
        actions = group()
        actions.add(self.signin_button)
        actions.add(create)
        return self._page(_("Sign in to HypeDE"), _(
            "The account is optional. It lets you publish themes from Theme Studio straight to the "
            "catalog and use the smarter cloud assistant."), fields, actions)

    def _register_page(self):
        fields = group(description=_("We send a confirmation link to this email."))
        self.r_email = Adw.EntryRow(title=_("Email"))
        self.r_handle = Adw.EntryRow(title=_("Nickname (Latin letters and digits)"))
        self.r_name = Adw.EntryRow(title=_("Name"))
        self.r_password = Adw.PasswordEntryRow(title=_("Password, at least 10 characters"))
        for row in (self.r_email, self.r_handle, self.r_name, self.r_password):
            fields.add(row)
        self.register_button = wide_button(_("Create an account"))
        self.register_button.connect("clicked", lambda *_a: self._register())
        back = Gtk.Button(label=_("I already have an account"), halign=Gtk.Align.CENTER)
        back.add_css_class("flat")
        back.connect("clicked", lambda *_a: self.stack.set_visible_child_name("signin"))
        actions = group()
        actions.add(self.register_button)
        actions.add(back)
        return self._page(_("New HypeDE account"), _("The same account works on extensions.hypede.xyz."),
                          fields, actions)

    def _signed(self, button, data, error):
        button.set_sensitive(True)
        if error:
            self.say(error.explain())
        else:
            self.show_account()

    def _sign_in(self):
        login, password = self.login.get_text().strip(), self.password.get_text()
        if not login or not password:
            return self.say(_("Enter your email or nickname and password."))
        self.signin_button.set_sensitive(False)
        background(lambda: client.sign_in(login, password), lambda d, e: self._signed(self.signin_button, d, e))

    def _register(self):
        args = (self.r_email.get_text().strip(), self.r_password.get_text(), self.r_handle.get_text().strip(),
                self.r_name.get_text().strip(), "ru" if (locale.getlocale()[0] or "").startswith("ru") else "en")
        self.register_button.set_sensitive(False)
        background(lambda: client.register(*args), lambda d, e: self._signed(self.register_button, d, e))

    def show_account(self):
        me = client.profile()
        page = Adw.PreferencesPage()
        who = group()
        row = Adw.ActionRow(title=me.get("displayName") or me.get("handle", ""), subtitle="@" + me.get("handle", ""))
        avatar = Adw.Avatar(size=48, text=me.get("displayName") or me.get("handle", ""), show_initials=True)
        row.add_prefix(avatar)
        who.add(row)
        mail = Adw.ActionRow(title=me.get("email", ""), subtitle=_("Email confirmed") if me.get("emailVerified")
                             else _("Email not confirmed: open the link from the email"))
        if not me.get("emailVerified"):
            resend = Gtk.Button(label=_("Send again"), valign=Gtk.Align.CENTER)
            resend.connect("clicked", lambda *_a: background(client.resend, lambda d, e: self.say(
                e.explain() if e else _("The email is sent."))))
            mail.add_suffix(resend)
        who.add(mail)
        page.add(who)
        self.ai = group(_("Cloud assistant"), _("Limits for today. They reset at midnight UTC."))
        self.ai_loading = Adw.ActionRow(title=_("Loading…"))
        self.ai.add(self.ai_loading)
        page.add(self.ai)
        actions = group()
        site = Adw.ButtonRow(title=_("Open the catalog"), end_icon_name="adw-external-link-symbolic")
        site.connect("activated", lambda *_a: Gio.AppInfo.launch_default_for_uri(client.SITE, None))
        out = Adw.ButtonRow(title=_("Sign out on this computer"))
        out.add_css_class("destructive-action")
        out.connect("activated", lambda *_a: self._sign_out())
        actions.add(site)
        actions.add(out)
        page.add(actions)
        self.stack.remove(self.account)
        self.account = page
        self.stack.add_named(page, "account")
        self.stack.set_visible_child_name("account")
        background(lambda: (client.refresh(), client.limits())[1], self._show_limits)

    def _show_limits(self, data, error):
        box = self.ai
        box.remove(self.ai_loading)
        if error:
            box.add(Adw.ActionRow(title=error.explain()))
        elif not data.get("available"):
            box.add(Adw.ActionRow(title=_("The cloud assistant is not available right now.")))
        else:
            used, lim = data["used"], data["limits"]
            for title, now, most in ((_("Messages"), used["messages"], lim["messagesPerDay"]),
                                     (_("Answer length, tokens"), used["outputTokens"], lim["outputTokensPerDay"]),
                                     (_("Your text, characters"), used["inputChars"], lim["inputCharsPerDay"])):
                row = Adw.ActionRow(title=title, subtitle=_("{used} of {limit}").format(used=now, limit=most))
                row.add_suffix(Gtk.ProgressBar(fraction=min(now / max(1, most), 1), valign=Gtk.Align.CENTER,
                                               width_request=140))
                box.add(row)
            box.add(Adw.ActionRow(title=_("One message"), subtitle=_(
                "up to {chars} characters, an answer up to {tokens} tokens").format(
                    chars=lim["inputChars"], tokens=lim["outputTokens"])))

    def _sign_out(self):
        client.sign_out()
        self.password.set_text("")
        self.stack.set_visible_child_name("signin")
        self.say(_("You are signed out on this computer."))


class App(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.page = "signin"

    def do_startup(self):
        Adw.Application.do_startup(self)
        look.load()

    def do_command_line(self, command_line):
        args = command_line.get_arguments()[1:]
        if "--status" in args:
            me = client.profile()
            command_line.print_literal(json.dumps({"signedIn": client.signed_in(), "handle": me.get("handle")}) + "\n")
            return 0
        self.page = "register" if "--register" in args else "signin"
        self.activate()
        return 0

    def do_activate(self):
        window = self.get_active_window() or Window(self, self.page)
        window.present()


def main() -> int:
    prefix = os.path.dirname(os.path.dirname(os.path.abspath(sys.argv[0])))
    gettext.bindtextdomain("hypede", os.environ.get("HYPEDE_LOCALEDIR", os.path.join(prefix, "share", "locale")))
    gettext.textdomain("hypede")
    GLib.set_prgname(APP_ID)
    return App().run(sys.argv)
