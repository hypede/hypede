"""ИИ-помощник HypeDE — боковая панель с чатом выбранного провайдера."""

from __future__ import annotations

import base64
import gettext
import json
import locale
import mimetypes
import os
import sys

import gi

if "HypeDE" in os.environ.get("XDG_CURRENT_DESKTOP", "").split(":"):
    os.environ["DCONF_PROFILE"] = "hypede"

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("Gdk", "4.0")
gi.require_version("WebKit", "6.0")
gi.require_version("JavaScriptCore", "6.0")

from gi.repository import Adw, Gdk, Gio, GLib, Gtk, JavaScriptCore, WebKit  # noqa: E402

from . import bridge, cloud, localai, look, providers, tweaks  # noqa: E402

APP_ID = "dev.hypede.Assistant"
SCHEMA = "dev.hypede.assistant"
MAX_ATTACHMENT = 15 * 1024 * 1024
_ = gettext.gettext

# Вписать вопрос и приложить файлы
_INJECT = r"""
(async (text, files) => {
    const visible = e => e.offsetParent !== null && !e.disabled && !e.readOnly;
    const find = () => [...document.querySelectorAll('textarea, [contenteditable="true"], div[role="textbox"]')]
        .filter(visible)
        .sort((a, b) => b.getBoundingClientRect().width - a.getBoundingClientRect().width)[0];
    let el = null;
    for (let i = 0; i < 80 && !(el = find()); i++)
        await new Promise(r => setTimeout(r, 250));
    if (!el)
        return 'no-composer';
    el.focus();
    if (files.length) {
        const dt = new DataTransfer();
        for (const f of files) {
            const bytes = Uint8Array.from(atob(f.data), c => c.charCodeAt(0));
            dt.items.add(new File([bytes], f.name, {type: f.type}));
        }
        const paste = new ClipboardEvent('paste', {clipboardData: dt, bubbles: true, cancelable: true});
        el.dispatchEvent(paste);
        if (!paste.defaultPrevented) {
            for (const type of ['dragenter', 'dragover', 'drop'])
                el.dispatchEvent(new DragEvent(type, {dataTransfer: dt, bubbles: true, cancelable: true}));
        }
    }
    if (text) {
        if (el.tagName === 'TEXTAREA') {
            const setter = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set;
            setter.call(el, text);
            el.dispatchEvent(new Event('input', {bubbles: true}));
        } else {
            document.execCommand('insertText', false, text);
        }
    }
    return 'ok';
})(%s, %s)
"""


# Кнопка «Применить в HypeDE» под блоками {"hypede"
_APPLY_SCRIPT = r"""
(() => {
    if (window.__hypedeTweaks || !window.webkit?.messageHandlers?.hypedeApply)
        return;
    window.__hypedeTweaks = true;
    const label = %s;
    const done = new WeakSet();
    const parse = text => {
        const start = text.indexOf('{'), end = text.lastIndexOf('}');
        if (start < 0 || end <= start)
            return null;
        try {
            const value = JSON.parse(text.slice(start, end + 1));
            return value && typeof value === 'object' && value.hypede ? value.hypede : null;
        } catch {
            return null;
        }
    };
    const scan = () => {
        for (const block of document.querySelectorAll('pre, code')) {
            if (done.has(block) || (block.tagName === 'CODE' && block.closest('pre')))
                continue;
            const text = block.textContent || '';
            if (!text.includes('"hypede"'))
                continue;
            const proposal = parse(text);
            if (!proposal)
                continue;
            done.add(block);
            const button = document.createElement('button');
            button.type = 'button';
            button.textContent = label;
            button.style.cssText = 'display:inline-flex;align-items:center;gap:6px;margin:8px 0 4px;' +
                'padding:8px 16px;border:none;border-radius:999px;background:#0b57d0;color:#fff;' +
                'font:500 14px system-ui,sans-serif;cursor:pointer';
            button.addEventListener('click', event => {
                event.preventDefault();
                event.stopPropagation();
                window.webkit.messageHandlers.hypedeApply.postMessage(JSON.stringify(proposal));
            });
            (block.closest('pre') || block).insertAdjacentElement('afterend', button);
        }
    };
    let timer = 0;
    new MutationObserver(() => {
        clearTimeout(timer);
        timer = setTimeout(scan, 400);
    }).observe(document.documentElement, {subtree: true, childList: true, characterData: true});
    setTimeout(scan, 800);
})();
"""


def _russian() -> bool:
    return any(name.startswith("ru") for name in GLib.get_language_names()[:1])


def _settings() -> Gio.Settings | None:
    source = Gio.SettingsSchemaSource.get_default()
    if source and source.lookup(SCHEMA, True):
        return Gio.Settings(schema_id=SCHEMA)
    return None


class AssistantWindow(Adw.ApplicationWindow):
    def __init__(self, app: "Application"):
        super().__init__(application=app, default_width=440, default_height=760)
        self.app = app
        self.settings = _settings()
        self.provider = providers.get(self.settings.get_string("provider") if self.settings else "")
        self.pending: tuple[str, list[str]] | None = None
        self.attachments: list[str] = []

        self.toasts = Adw.ToastOverlay()
        view = Adw.ToolbarView()
        self.toasts.set_child(view)
        self.set_content(self.toasts)

        header = Adw.HeaderBar()
        self.title = Adw.WindowTitle()
        header.set_title_widget(self.title)

        new_chat = Gtk.Button(icon_name="list-add-symbolic", tooltip_text=_("New chat"))
        new_chat.connect("clicked", lambda *_: self.load(self.provider.chat_url))
        header.pack_start(new_chat)

        self.customize_button = Gtk.Button(icon_name="emblem-system-symbolic",
                                           tooltip_text=_("Customize HypeDE"))
        self.customize_button.connect("clicked", lambda *_: self._ask_what_to_change())
        header.pack_start(self.customize_button)

        menu = Gio.Menu()
        menu.append(_("Customize HypeDE…"), "win.customize")
        menu.append(_("Open in browser"), "win.browser")
        menu.append(_("Sign in again"), "win.login")
        menu.append(_("Sign out"), "win.logout")
        menu.append(_("Assistant settings"), "win.settings")
        header.pack_end(Gtk.MenuButton(icon_name="view-more-symbolic", menu_model=menu))
        view.add_top_bar(header)

        self.files_bar = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=3,
                                     margin_start=8, margin_end=8, margin_bottom=4, visible=False)
        view.add_top_bar(self.files_bar)

        for name, callback in (("browser", self._open_in_browser), ("login", self._login),
                               ("logout", self._logout), ("settings", self._open_settings),
                               ("customize", self._ask_what_to_change)):
            action = Gio.SimpleAction.new(name, None)
            action.connect("activate", lambda *_a, cb=callback: cb())
            self.add_action(action)

        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        view.set_content(self.stack)
        self.disabled_page = Adw.StatusPage(
            icon_name="hypede-assistant-symbolic",
            title=_("The AI assistant is off"),
            description=_("Turn it on and choose a provider in Settings."))
        button = Gtk.Button(label=_("Open Settings"), halign=Gtk.Align.CENTER,
                            css_classes=["pill", "suggested-action"])
        button.connect("clicked", lambda *_: self._open_settings())
        self.disabled_page.set_child(button)
        self.stack.add_named(self.disabled_page, "off")

        self.web = None
        if self.settings:
            self.settings.connect("changed::provider", lambda *_: self._switch_provider())
            self.settings.connect("changed::enabled", lambda *_: self._sync_enabled())
            self.settings.connect("changed::allow-settings", lambda *_: self._sync_customize())
        self._switch_provider()
        self._sync_customize()
        self._watch_account()

    # Браузер

    def _make_webview(self) -> WebKit.WebView:
        base = os.path.join(GLib.get_user_data_dir(), "hypede", "assistant", self.provider.id)
        cache = os.path.join(GLib.get_user_cache_dir(), "hypede", "assistant", self.provider.id)
        os.makedirs(base, exist_ok=True)
        session = WebKit.NetworkSession.new(base, cache)
        session.get_cookie_manager().set_persistent_storage(
            os.path.join(base, "cookies.sqlite"), WebKit.CookiePersistentStorage.SQLITE)
        web = WebKit.WebView(network_session=session, vexpand=True, hexpand=True)
        settings = web.get_settings()
        settings.set_enable_developer_extras(False)
        settings.set_javascript_can_open_windows_automatically(False)
        if self.provider.local:
            if not self.provider.cloud:
                self.get_application().use_local_ai()
            settings.set_allow_file_access_from_file_urls(True)
            settings.set_allow_universal_access_from_file_urls(True)
            content = web.get_user_content_manager()
            content.register_script_message_handler_with_reply("hypede", None)
            content.connect("script-message-with-reply-received::hypede", self._on_bridge)
        else:
            content = web.get_user_content_manager()
            content.register_script_message_handler("hypedeApply", None)
            content.connect("script-message-received::hypedeApply", self._on_apply_message)
            content.add_script(WebKit.UserScript.new(
                _APPLY_SCRIPT % json.dumps(_("Apply in HypeDE")), WebKit.UserContentInjectedFrames.TOP_FRAME,
                WebKit.UserScriptInjectionTime.END, None, None))
        web.connect("decide-policy", self._on_decide_policy)
        web.connect("permission-request", self._on_permission_request)
        web.connect("load-changed", self._on_load_changed)
        web.connect("notify::title", lambda *_: self._sync_title())
        return web

    def _on_bridge(self, _manager, value, reply):
        context = value.get_context()

        def answer(result):
            reply.return_value(JavaScriptCore.Value.new_string(context, json.dumps(result)))

        try:
            command = json.loads(value.to_string())
        except (ValueError, TypeError):
            answer({"kind": "error", "message": "bad request"})
            return True
        cmd = command.get("cmd") if isinstance(command, dict) else None
        if cmd == "interpret":
            proposal = tweaks.interpret(str(command.get("text", ""))) if self._allow_settings() else {}
            changes, _errors = tweaks.validate(proposal)
            answer({"set": {c.tweak.name: proposal[c.tweak.name] for c in changes},
                    "describe": [c.describe(_russian()) for c in changes]})
        elif cmd == "propose":
            self.propose(command.get("set", {}), lambda applied: answer({"applied": applied}))
        elif cmd == "engine":
            answer({"error": localai.engine_problem()})
        elif cmd == "account":
            answer({**cloud.state(), "limits": cloud.limits() if command.get("limits") else None})
        elif cmd == "signin":
            try:
                answer({"ok": bool(Gio.Subprocess.new(["hypede-account"], Gio.SubprocessFlags.NONE))})
            except GLib.Error:
                answer({"ok": False})
        elif cmd == "cloud":
            cloud.ask(command.get("messages", []), self._cloud_event)
            answer({"started": True})
        else:
            answer(bridge.handle(command))
        return True

    def _cloud_event(self, event) -> None:
        GLib.idle_add(lambda: self.web.evaluate_javascript(
            "window.hypedeCloud(%s)" % json.dumps(event), -1, None, None, None, None, None) and False)

    def _watch_account(self) -> None:
        self.account_monitor = Gio.File.new_for_path(str(cloud.client.PROFILE)).monitor_file(
            Gio.FileMonitorFlags.NONE, None)
        self.account_monitor.connect("changed", lambda *_a: self.provider.cloud and self.web.evaluate_javascript(
            "window.hypedeAccountChanged?.()", -1, None, None, None, None, None))

    # Настройка HypeDE

    def _allow_settings(self) -> bool:
        return self.settings is None or not self.settings.props.settings_schema.has_key("allow-settings") or \
            self.settings.get_boolean("allow-settings")

    def _sync_customize(self) -> None:
        allowed = self._allow_settings()
        self.customize_button.set_visible(allowed)
        action = self.lookup_action("customize")
        if action:
            action.set_enabled(allowed)

    def _ask_what_to_change(self) -> None:
        dialog = Adw.AlertDialog(heading=_("Customize HypeDE"),
                                 body=_("Say what to change, for example: “dark style and the shelf on the left”, "
                                        "“make it look like macOS”, “bigger text”. You confirm every change."))
        entry = Gtk.Entry(placeholder_text=_("What should change?"), activates_default=True)
        dialog.set_extra_child(entry)
        dialog.add_response("cancel", _("Cancel"))
        dialog.add_response("ask", _("Continue"))
        dialog.set_response_appearance("ask", Adw.ResponseAppearance.SUGGESTED)
        dialog.set_default_response("ask")
        dialog.set_close_response("cancel")
        dialog.connect("response", lambda _d, response: response == "ask" and self.customize(entry.get_text()))
        dialog.present(self)
        entry.grab_focus()

    def customize(self, request: str) -> None:
        """Просьба изменить HypeDE."""
        if not self._allow_settings():
            self.toasts.add_toast(Adw.Toast(title=_("Changing settings is turned off in Settings → AI assistant")))
            return
        request = request.strip()
        proposal = tweaks.interpret(request) if request else {}
        if proposal and tweaks.validate(proposal)[0]:
            self.propose(proposal)
            return
        if self.provider.local:
            if request:
                self.ask(request, [])
            self.toasts.add_toast(Adw.Toast(
                title=_("The local model understands simple requests like “dark style” or “shelf on the left”")))
            return
        if self.settings and not self.settings.get_boolean("enabled"):
            return
        prompt = tweaks.preamble(_russian()) + request
        if self.web.is_loading() or not self.web.get_uri():
            self.pending = (prompt, [])
            if not self.web.get_uri():
                self.load(self.provider.chat_url)
        else:
            self._inject(prompt, [])

    def _on_apply_message(self, _manager, value) -> None:
        try:
            host = GLib.Uri.parse(self.web.get_uri() or "", GLib.UriFlags.NONE).get_host() or ""
        except GLib.Error:
            host = ""
        if not self.provider.owns(host):
            return
        if not self._allow_settings():
            self.toasts.add_toast(Adw.Toast(title=_("Changing settings is turned off in Settings → AI assistant")))
            return
        try:
            proposal = tweaks.proposal_from(value.to_string())
        except (ValueError, TypeError):
            self.toasts.add_toast(Adw.Toast(title=_("The assistant suggested something HypeDE does not understand")))
            return
        self.propose(proposal)

    def propose(self, proposal, done=None) -> None:
        """Показать предложенные изменения и применить, если вы согласны."""
        ru = _russian()
        try:
            changes, errors = tweaks.validate(tweaks.proposal_from(proposal))
        except (ValueError, TypeError) as error:
            changes, errors = [], [str(error)]
        if not changes:
            message = errors[0] if errors else _("Nothing to change — it is already set this way")
            self.toasts.add_toast(Adw.Toast(title=message, timeout=6))
            if done:
                done(False)
            return
        body = "\n".join("• " + change.describe(ru) for change in changes)
        if errors:
            body += "\n\n" + _("Skipped:") + "\n" + "\n".join("• " + error for error in errors)
        dialog = Adw.AlertDialog(heading=_("Change HypeDE settings?"), body=body)
        dialog.add_response("cancel", _("Cancel"))
        dialog.add_response("apply", _("Apply"))
        dialog.set_response_appearance("apply", Adw.ResponseAppearance.SUGGESTED)
        dialog.set_default_response("apply")
        dialog.set_close_response("cancel")

        def respond(_dialog, response):
            applied = response == "apply"
            if applied:
                undo = tweaks.apply(changes)
                toast = Adw.Toast(title=_("HypeDE settings changed"), button_label=_("Undo"), timeout=8)
                toast.connect("button-clicked", lambda *_: tweaks.revert(undo))
                self.toasts.add_toast(toast)
            if done:
                done(applied)

        dialog.connect("response", respond)
        dialog.present(self)

    def _switch_provider(self) -> None:
        self.provider = providers.get(self.settings.get_string("provider") if self.settings else "")
        for name in ("login", "logout"):
            action = self.lookup_action(name)
            if action:
                action.set_enabled(self.provider.cloud or not self.provider.local)
        if self.web is not None:
            self.stack.remove(self.web)
        self.web = self._make_webview()
        self.stack.add_named(self.web, "web")
        self._sync_title()
        self._sync_enabled()

    def _sync_enabled(self) -> None:
        enabled = self.settings is None or self.settings.get_boolean("enabled")
        self.stack.set_visible_child_name("web" if enabled else "off")
        if enabled and not self.web.get_uri():
            self.load(self.provider.chat_url)

    def _sync_title(self) -> None:
        self.set_title(self.provider.name)
        self.title.set_title(self.provider.name)
        self.title.set_subtitle(_("AI assistant"))

    def load(self, uri: str) -> None:
        self.web.load_uri(uri)

    def _on_decide_policy(self, _web, decision, kind):
        if kind not in (WebKit.PolicyDecisionType.NAVIGATION_ACTION, WebKit.PolicyDecisionType.NEW_WINDOW_ACTION):
            return False
        action = decision.get_navigation_action()
        uri = action.get_request().get_uri()
        try:
            host = GLib.Uri.parse(uri, GLib.UriFlags.NONE).get_host() or ""
        except GLib.Error:
            host = ""
        clicked = action.get_navigation_type() == WebKit.NavigationType.LINK_CLICKED
        new_window = kind == WebKit.PolicyDecisionType.NEW_WINDOW_ACTION
        if host and not self.provider.owns(host) and (clicked or new_window):
            decision.ignore()
            Gio.AppInfo.launch_default_for_uri_async(uri, None, None, None, None)
            return True
        if new_window:
            decision.ignore()
            self.load(uri)
            return True
        return False

    def _on_permission_request(self, _web, request):
        request.deny()
        return True

    def _on_load_changed(self, _web, event):
        if event == WebKit.LoadEvent.FINISHED and self.pending:
            prompt, files = self.pending
            self.pending = None
            self._inject(prompt, files)

    # Вопрос и файлы

    def ask(self, prompt: str, files: list[str]) -> None:
        self._show_attachments(files)
        if self.settings and not self.settings.get_boolean("enabled"):
            return
        direct = self.provider.url_for_prompt(prompt) if not files else None
        if direct:
            self.load(direct)
            return
        if self.web.is_loading() or not self.web.get_uri():
            self.pending = (prompt, files)
            if not self.web.get_uri():
                self.load(self.provider.chat_url)
        else:
            self._inject(prompt, files)

    def _inject(self, prompt: str, files: list[str]) -> None:
        payload = []
        for path in files:
            try:
                if os.path.getsize(path) > MAX_ATTACHMENT:
                    continue
                with open(path, "rb") as fh:
                    data = base64.b64encode(fh.read()).decode("ascii")
            except OSError:
                continue
            payload.append({"name": os.path.basename(path), "data": data,
                            "type": mimetypes.guess_type(path)[0] or "application/octet-stream"})
        if self.provider.local:
            script = "window.hypedeAsk(%s, %s)" % (json.dumps(prompt), json.dumps(payload))
        else:
            script = _INJECT % (json.dumps(prompt), json.dumps(payload))
        self.web.evaluate_javascript(script, -1, None, None, None, self._on_injected, files)

    def _on_injected(self, web, result, files):
        try:
            value = web.evaluate_javascript_finish(result)
            status = value.to_string() if value is not None else ""
        except GLib.Error:
            status = "error"
        if status != "ok":
            self.toasts.add_toast(Adw.Toast(title=_("Could not reach the chat box — sign in first")))
        elif files:
            self.toasts.add_toast(Adw.Toast(
                title=_("If the files did not attach, drag them from the bar above into the chat")))

    def _show_attachments(self, files: list[str]) -> None:
        self.attachments = files
        child = self.files_bar.get_first_child()
        while child:
            self.files_bar.remove(child)
            child = self.files_bar.get_first_child()
        for path in files:
            chip = Gtk.Button(css_classes=["pill", "small"], tooltip_text=_("Drag into the chat"))
            box = Gtk.Box(spacing=6)
            box.append(Gtk.Image(icon_name="document-open-symbolic"))
            box.append(Gtk.Label(label=os.path.basename(path), ellipsize=3, max_width_chars=18))
            chip.set_child(box)
            source = Gtk.DragSource(actions=Gdk.DragAction.COPY)
            gfile = Gio.File.new_for_path(path)
            source.connect("prepare", lambda *_a, f=gfile: Gdk.ContentProvider.new_for_value(
                Gdk.FileList.new_from_list([f])))
            chip.add_controller(source)
            self.files_bar.append(chip)
        self.files_bar.set_visible(bool(files))

    # Меню

    def _open_in_browser(self) -> None:
        uri = self.web.get_uri() or self.provider.chat_url
        Gio.AppInfo.launch_default_for_uri_async(uri, None, None, None, None)

    def _login(self) -> None:
        if self.provider.cloud:
            Gio.Subprocess.new(["hypede-account"], Gio.SubprocessFlags.NONE)
        else:
            self.load(self.provider.login_url)

    def _logout(self) -> None:
        if self.provider.cloud:
            return cloud.client.sign_out()
        manager = self.web.get_network_session().get_website_data_manager()
        manager.clear(WebKit.WebsiteDataTypes.ALL, 0, None,
                      lambda *_: self.load(self.provider.login_url))

    def _open_settings(self) -> None:
        try:
            Gio.Subprocess.new(["hypede-settings", "--page", "assistant"], Gio.SubprocessFlags.NONE)
        except GLib.Error:
            pass


class Application(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.add_main_option("prompt", ord("p"), GLib.OptionFlags.NONE, GLib.OptionArg.STRING,
                             "Question to put into the chat box", "TEXT")
        self.add_main_option("file", ord("f"), GLib.OptionFlags.NONE, GLib.OptionArg.FILENAME_ARRAY,
                             "File to attach (can be repeated)", "FILE")
        self.add_main_option("login", 0, GLib.OptionFlags.NONE, GLib.OptionArg.NONE,
                             "Open the provider's sign-in page", None)
        self.add_main_option("customize", 0, GLib.OptionFlags.NONE, GLib.OptionArg.STRING,
                             "Ask the assistant to change HypeDE settings (you confirm)", "TEXT")

    _local_ai = False

    def use_local_ai(self) -> None:
        """Сервер локального ИИ работает, пока открыт помощник."""
        if not self._local_ai:
            self._local_ai = True
            localai.start_for_assistant()

    def do_startup(self):
        Adw.Application.do_startup(self)
        look.load()

    def do_shutdown(self):
        if self._local_ai:
            localai.stop_for_assistant()
        Adw.Application.do_shutdown(self)

    def do_command_line(self, command_line):
        options = command_line.get_options_dict().end().unpack()
        window = self.get_active_window() or AssistantWindow(self)
        window.present()
        files = [f.decode() if isinstance(f, bytes) else f for f in options.get("file", [])]
        files = [os.path.join(command_line.get_cwd() or "", f) for f in files]
        if options.get("login"):
            window._login()
        elif "customize" in options:
            window.customize(options.get("customize", ""))
        elif options.get("prompt") or files:
            window.ask(options.get("prompt", ""), files)
        return 0


def main() -> int:
    localedir = os.environ.get("HYPEDE_LOCALEDIR", "/usr/share/locale")
    try:
        locale.setlocale(locale.LC_ALL, "")
    except locale.Error:
        pass
    gettext.bindtextdomain("hypede", localedir)
    gettext.textdomain("hypede")
    return Application().run(sys.argv)
