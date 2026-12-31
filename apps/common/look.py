"""Общий вид программ HypeDE: цвета, карточки и списки, как в «Настройках»."""

from __future__ import annotations

import gi

gi.require_version("Gdk", "4.0")
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Adw, Gdk, Gio, Gtk  # noqa: E402

LIGHT = """
:root {
  --accent-bg-color: color-mix(in srgb, ACCENT 72%, black);
  --accent-fg-color: white;
  --window-bg-color: color-mix(in srgb, ACCENT 14%, white);
  --card-bg-color: color-mix(in srgb, ACCENT 3.5%, white);
  --popover-bg-color: white;
  --hypede-tonal: color-mix(in srgb, ACCENT 28%, white);
  --hypede-on-tonal: color-mix(in srgb, ACCENT 38%, black);
}
"""
DARK = """
:root {
  --accent-bg-color: color-mix(in srgb, ACCENT 45%, white);
  --accent-fg-color: color-mix(in srgb, ACCENT 28%, black);
  --window-bg-color: color-mix(in srgb, ACCENT 5%, #131416);
  --card-bg-color: color-mix(in srgb, ACCENT 10%, #25262a);
  --popover-bg-color: #2f3034;
  --hypede-tonal: color-mix(in srgb, ACCENT 32%, #2a2b2e);
  --hypede-on-tonal: color-mix(in srgb, ACCENT 20%, white);
}
"""
COMMON = """
:root {
  --dialog-bg-color: var(--window-bg-color);
  --view-bg-color: var(--card-bg-color);
  --card-shade-color: color-mix(in srgb, currentColor 8%, transparent);
  --headerbar-bg-color: var(--window-bg-color);
  --headerbar-backdrop-color: var(--window-bg-color);
  --headerbar-shade-color: transparent;
  --sidebar-bg-color: var(--window-bg-color);
  --sidebar-backdrop-color: var(--window-bg-color);
  --sidebar-shade-color: transparent;
  --sidebar-border-color: transparent;
}

/* Кнопки окна */
windowcontrols > button > image { background: none; box-shadow: none; }
windowcontrols > button:hover > image { background: alpha(currentColor, 0.1); }
windowcontrols > button:active > image { background: alpha(currentColor, 0.18); }

/* Карточки */
.card, list.boxed-list, .hypede-content-card { border-radius: 16px; box-shadow: none; }
.hypede-content-card { background-color: var(--card-bg-color); margin: 6px 8px 8px; }
.content-pane .hypede-content-card { margin-left: 0; }
list.boxed-list > row:first-child, list.boxed-list > row:first-child.expander row.header {
  border-top-left-radius: 16px; border-top-right-radius: 16px;
}
list.boxed-list > row:last-child, list.boxed-list > row:last-child.expander:not(:checked) row.header,
list.boxed-list > row:last-child.expander:checked list.nested > row:last-child {
  border-bottom-left-radius: 16px; border-bottom-right-radius: 16px;
}
list.boxed-list > row:not(.expander):not(:last-child) {
  border-bottom: none; background-image: image(var(--card-shade-color)); background-repeat: no-repeat;
  background-position: bottom center; background-size: calc(100% - 32px) 1px;
}
row > box.header { min-height: 56px; margin-left: 16px; margin-right: 16px; }
row.entry > box.header { margin-left: 10px; margin-right: 10px; }
preferencesgroup > box > box.header { margin-left: 16px; margin-right: 16px; }
preferencesgroup > box > box.header .heading {
  color: var(--accent-bg-color); font-size: 0.93em; font-weight: 600;
}

/* Боковая панель */
.navigation-sidebar > row { border-radius: 999px; min-height: 40px; padding: 0 14px; margin: 0 8px 2px; }
.navigation-sidebar > row:selected { background-color: var(--accent-bg-color); color: var(--accent-fg-color); }

/* Кнопки и поля */
:not(.linked) > button.text-button, button.suggested-action, button.destructive-action,
fontbutton > button, entry.search { border-radius: 999px; }
button.flat.text-button { color: var(--accent-bg-color); }
button.text-button:not(.toggle):not(.flat):not(.suggested-action):not(.destructive-action), fontbutton > button,
button.pill:not(.suggested-action):not(.destructive-action) {
  background-color: var(--hypede-tonal); color: var(--hypede-on-tonal);
}
headerbar entry.search { background-color: var(--card-bg-color); }
switch:checked > slider { background-color: var(--accent-fg-color); }

/* Таблицы */
columnview { background: none; padding: 0 8px 8px; }
columnview > header > button { padding: 8px 12px; font-weight: 600; }
columnview > listview > row { border-radius: 10px; }
columnview > listview > row:selected { background-color: var(--hypede-tonal); color: var(--hypede-on-tonal); }
columnview > listview > row > cell { padding: 8px 12px; }

/* Вкладки */
tabbar .box, searchbar > revealer > box { background: none; box-shadow: none; border: none; }
tabbar tab { border-radius: 999px; margin: 2px 2px 6px; }
tabbar tab:selected { background-color: var(--card-bg-color); }
.hypede-content-card tabbar tab:selected { background-color: var(--hypede-tonal); }

/* Пустые экраны */
statuspage > scrolledwindow > viewport > box > clamp > box > .icon {
  -gtk-icon-size: 48px; padding: 24px; border-radius: 999px;
  background-color: var(--hypede-tonal); color: var(--hypede-on-tonal);
}
.title-1, statuspage > scrolledwindow > viewport > box > clamp > box > box > .title {
  font-size: 18pt; font-weight: 600;
}
"""

CONTRAST = """
:root { --card-shade-color: color-mix(in srgb, currentColor 50%, transparent); }
.card, list.boxed-list, .hypede-content-card { box-shadow: 0 0 0 1px currentColor; }
"""

_shell = None


def accent() -> Gdk.RGBA:
    """Свой акцент HypeDE, а без него — акцент GNOME."""
    color = Gdk.RGBA()
    if _shell and color.parse(_shell.get_string("accent-custom")):
        return color
    return Adw.StyleManager.get_default().get_accent_color_rgba()


def load(css: str = "", changed=None) -> None:
    """Подключить общий вид и стили программы; changed — вызов при смене цветов."""
    global _shell
    schemas = Gio.SettingsSchemaSource.get_default()
    if schemas and schemas.lookup("dev.hypede.shell", True):
        _shell = Gio.Settings(schema_id="dev.hypede.shell")
    style = Adw.StyleManager.get_default()
    provider = Gtk.CssProvider()

    def update(*_args):
        palette = (DARK if style.get_dark() else LIGHT).replace("ACCENT", accent().to_string())
        provider.load_from_string(palette + COMMON + (CONTRAST if style.get_high_contrast() else "") + css)
        if changed:
            changed()

    for name in ("dark", "high-contrast", "accent-color-rgba"):
        style.connect(f"notify::{name}", update)
    if _shell:
        _shell.connect("changed::accent-custom", update)
    update()
    Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), provider,
                                              Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
