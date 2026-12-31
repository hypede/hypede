// Управление с клавиатуры

import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GObject from 'gi://GObject';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as ModalDialog from 'resource:///org/gnome/shell/ui/modalDialog.js';
import {gettext as _} from 'resource:///org/gnome/shell/extensions/extension.js';

import {placeWindow} from './snaplayouts.js';
import {showNotificationsNext} from './traycount.js';
import {isDesktopWindow, maximizeWindow, unmaximizeWindow} from './util.js';

const N_ = s => s;

// Ширины окна у края по очереди нажатий Alt+[ / Alt+]
const SNAP_WIDTHS = [1 / 2, 2 / 3, 1 / 3];

// Названия клавиш в шпаргалке
const KEY_NAMES = {
    bracketleft: '[', bracketright: ']', equal: '=', minus: '−', slash: '/', backslash: '\\',
    period: '.', comma: ',', semicolon: ';', apostrophe: "'", grave: '`', space: N_('Space'),
    Return: 'Enter', KP_Enter: 'Enter', Escape: 'Esc', Delete: 'Del', BackSpace: '⌫', Tab: 'Tab',
    Page_Up: 'PgUp', Page_Down: 'PgDn', Home: 'Home', End: 'End', Print: 'PrtSc',
    Left: '←', Right: '→', Up: '↑', Down: '↓', Above_Tab: '`', Super_L: 'Super', Super_R: 'Super',
    plus: '+', KP_Add: '+', KP_Subtract: '−',
};
const MODIFIERS = {Super: 'Super', Primary: 'Ctrl', Control: 'Ctrl', Ctrl: 'Ctrl', Alt: 'Alt',
    Shift: 'Shift', Meta: 'Meta', Hyper: 'Hyper'};

// «<Super><Shift>t» → ['Super', 'Shift'
export function acceleratorKeys(accel) {
    if (!accel)
        return [];
    const keys = [];
    const re = /<([^>]+)>/g;
    let match;
    while ((match = re.exec(accel)) !== null)
        keys.push(MODIFIERS[match[1]] ?? match[1]);
    const rest = accel.replace(re, '');
    if (rest) {
        const name = KEY_NAMES[rest];
        keys.push(name ? _(name) : rest.length === 1 ? rest.toUpperCase() : rest.replace(/_/g, ' '));
    }
    return keys;
}

function lookupSchema(id) {
    return Gio.SettingsSchemaSource.get_default().lookup(id, true);
}

const settingsCache = new Map();
function settingsFor(id) {
    if (!settingsCache.has(id)) {
        const schema = lookupSchema(id);
        settingsCache.set(id, schema ? new Gio.Settings({settings_schema: schema}) : null);
    }
    return settingsCache.get(id);
}

// Сочетания из настроек
function bound(schemaId, key) {
    const settings = settingsFor(schemaId);
    if (!settings || !settings.settings_schema.has_key(key))
        return [];
    const value = settings.get_value(key);
    if (value.get_type_string() === 'as')
        return value.deepUnpack().filter(Boolean);
    const single = value.deepUnpack();
    return single ? [single] : [];
}

const WM = 'org.gnome.desktop.wm.keybindings';
const SHELL_KEYS = 'org.gnome.shell.keybindings';
const MUTTER_KEYS = 'org.gnome.mutter.keybindings';
const MEDIA = 'org.gnome.settings-daemon.plugins.media-keys';
const HYPE = 'dev.hypede.shell';

// Разделы шпаргалки
function sections() {
    return [
        {title: _('System'), rows: [
            {title: _('Open the launcher'), keys: [['Super']]},
            {title: _('Window overview'), bind: [HYPE, 'overview-key']},
            {title: _('Quick settings'), bind: [HYPE, 'focus-quick-settings']},
            {title: _('Notifications'), bind: [HYPE, 'focus-notifications']},
            {title: _('Clipboard history'), bind: [HYPE, 'clipboard-history']},
            {title: _('Find files (Index)'), bind: [HYPE, 'file-index']},
            {title: _('Screenshot'), bind: [SHELL_KEYS, 'show-screenshot-ui']},
            {title: _('Lock the screen'), bind: [MEDIA, 'screensaver']},
            {title: _('Task Manager'), bind: [HYPE, 'task-manager']},
            {title: _('Switch keyboard layout'), bind: [WM, 'switch-input-source']},
            {title: _('Keyboard shortcuts'), bind: [HYPE, 'shortcuts-overlay']},
        ]},
        {title: _('Windows'), rows: [
            {title: _('Switch windows'), bind: [WM, 'switch-windows']},
            {title: _('Switch apps'), bind: [WM, 'switch-applications']},
            {title: _('Switch windows of the app'), bind: [WM, 'switch-group']},
            {title: _('Window to the left edge'), bind: [HYPE, 'snap-left']},
            {title: _('Window to the right edge'), bind: [HYPE, 'snap-right']},
            {title: _('Maximize or restore'), bind: [HYPE, 'toggle-maximize']},
            {title: _('Minimize'), bind: [HYPE, 'minimize-window']},
            {title: _('Floating window'), bind: [HYPE, 'float-window']},
            {title: _('Reopen closed window'), bind: [HYPE, 'reopen-window']},
            {title: _('Close window'), bind: [WM, 'close']},
            {title: _('Full screen'), bind: [WM, 'toggle-fullscreen']},
            {title: _('Auto-tiling on this desk'), bind: [HYPE, 'toggle-tiling']},
            {title: _('Move to another monitor'), bind: [WM, 'move-to-monitor-right']},
        ]},
        {title: _('Shelf'), rows: [
            {title: _('Focus the shelf'), bind: [HYPE, 'focus-shelf']},
            {title: _('Next or previous icon'), keys: [['←'], ['→']]},
            {title: _('Open the app'), keys: [['Enter']]},
            {title: _('App menu'), keys: [['Shift', 'F10']]},
            {title: _('Back to the window'), keys: [['Esc']]},
            {title: _('Open an app from the shelf'), keys: [['Super', '1…9']]},
        ]},
        {title: _('Desks'), rows: [
            {title: _('Previous desk'), bind: [WM, 'switch-to-workspace-left']},
            {title: _('Next desk'), bind: [WM, 'switch-to-workspace-right']},
            {title: _('Move window to previous desk'), bind: [WM, 'move-to-workspace-left']},
            {title: _('Move window to next desk'), bind: [WM, 'move-to-workspace-right']},
            {title: _('Go to desk 1–8'), keys: [['Shift', 'Super', '1…8']]},
            {title: _('Show desktop'), bind: [WM, 'show-desktop']},
        ]},
        {title: _('Apps'), rows: [
            {title: _('Drop-down terminal'), bind: [HYPE, 'dropdown-terminal']},
            {title: _('Terminal'), bind: [MEDIA, 'terminal']},
            {title: _('Home folder'), bind: [MEDIA, 'home']},
            {title: _('Web browser'), bind: [MEDIA, 'www']},
            {title: _('Ask AI about selected text'), bind: [HYPE, 'ask-selection']},
        ]},
    ];
}

function rowKeys(row) {
    if (row.keys)
        return row.keys;
    const [schema, key] = row.bind;
    let accels = bound(schema, key).slice(0, 1);
    if (key === 'move-to-monitor-right')
        accels = [...bound(schema, 'move-to-monitor-left').slice(0, 1), ...accels];
    return accels.map(acceleratorKeys).filter(k => k.length);
}

function keycaps(combos) {
    const box = new St.BoxLayout({style_class: 'hypede-shortcuts-keys', y_align: Clutter.ActorAlign.CENTER});
    combos.forEach((keys, i) => {
        if (i > 0)
            box.add_child(new St.Label({text: _('or'), style_class: 'hypede-shortcuts-or', y_align: Clutter.ActorAlign.CENTER}));
        for (const key of keys)
            box.add_child(new St.Label({text: key, style_class: 'hypede-keycap', y_align: Clutter.ActorAlign.CENTER}));
    });
    return box;
}

const ShortcutsDialog = GObject.registerClass(
class ShortcutsDialog extends ModalDialog.ModalDialog {
    _init() {
        super._init({styleClass: 'hypede-shortcuts', destroyOnClose: true});

        const header = new St.BoxLayout({style_class: 'hypede-shortcuts-header'});
        header.add_child(new St.Label({text: _('Keyboard shortcuts'), style_class: 'hypede-shortcuts-title',
            x_expand: true, y_align: Clutter.ActorAlign.CENTER}));
        this._entry = new St.Entry({
            style_class: 'hypede-shortcuts-entry',
            hint_text: _('Search shortcuts…'),
            can_focus: true,
            primary_icon: new St.Icon({icon_name: 'edit-find-symbolic', style_class: 'hypede-index-entry-icon'}),
        });
        this._entry.clutter_text.connect('text-changed', () => this._filter());
        header.add_child(this._entry);
        this.contentLayout.add_child(header);

        this._columns = new St.BoxLayout({style_class: 'hypede-shortcuts-columns'});
        const columns = [0, 1].map(() => {
            const column = new St.BoxLayout({orientation: Clutter.Orientation.VERTICAL,
                style_class: 'hypede-shortcuts-column', x_expand: true});
            this._columns.add_child(column);
            return column;
        });
        this._sections = [];
        sections().forEach((section, i) => {
            const box = new St.BoxLayout({orientation: Clutter.Orientation.VERTICAL, style_class: 'hypede-shortcuts-section'});
            box.add_child(new St.Label({text: section.title, style_class: 'hypede-shortcuts-section-title'}));
            const rows = [];
            for (const row of section.rows) {
                const combos = rowKeys(row);
                if (!combos.length)
                    continue;
                const line = new St.BoxLayout({style_class: 'hypede-shortcuts-row'});
                const label = new St.Label({text: row.title, x_expand: true, y_align: Clutter.ActorAlign.CENTER});
                label.clutter_text.line_wrap = true;
                line.add_child(label);
                line.add_child(keycaps(combos));
                box.add_child(line);
                rows.push({actor: line, text: `${row.title} ${combos.flat().join(' ')}`.toLowerCase()});
            }
            if (rows.length) {
                columns[i < 2 ? 0 : 1].add_child(box);
                this._sections.push({actor: box, rows});
            }
        });
        this._scroll = new St.ScrollView({style_class: 'hypede-shortcuts-scroll', child: this._columns,
            hscrollbar_policy: St.PolicyType.NEVER, x_expand: true});
        this.contentLayout.add_child(this._scroll);
        this._empty = new St.Label({text: _('Nothing found'), style_class: 'hypede-shortcuts-empty', visible: false});
        this.contentLayout.add_child(this._empty);

        this.addButton({
            label: _('Change shortcuts'),
            action: () => {
                this.close();
                try {
                    Gio.Subprocess.new(['hypede-settings', '--page', 'devices'], Gio.SubprocessFlags.NONE);
                } catch (e) {
                    Main.notifyError(_('Could not open Settings'), e.message);
                }
            },
        });
        this.addButton({label: _('Close'), action: () => this.close(), key: Clutter.KEY_Escape, isDefault: true});
    }

    open() {
        const opened = super.open();
        this._entry.grab_key_focus();
        return opened;
    }

    _filter() {
        const query = this._entry.text.trim().toLowerCase();
        let any = false;
        for (const section of this._sections) {
            let visible = 0;
            for (const row of section.rows) {
                row.actor.visible = !query || row.text.includes(query);
                visible += row.actor.visible;
            }
            section.actor.visible = visible > 0;
            any ||= visible > 0;
        }
        this._empty.visible = !any;
    }
});

export class KeyboardControl {
    constructor(settings, shelf) {
        this._settings = settings;
        this._shelf = shelf;
        const normal = Shell.ActionMode.NORMAL;
        const anywhere = Shell.ActionMode.NORMAL | Shell.ActionMode.OVERVIEW | Shell.ActionMode.POPUP;
        this._keys = [];
        const bind = (key, modes, callback) => {
            Main.wm.addKeybinding(key, settings, Meta.KeyBindingFlags.IGNORE_AUTOREPEAT, modes, callback);
            this._keys.push(key);
        };
        bind('focus-shelf', anywhere, () => this._focusShelf());
        bind('focus-quick-settings', anywhere, () => this._toggle('quickSettings'));
        bind('focus-notifications', anywhere, () => {
            showNotificationsNext();
            this._toggle('dateMenu');
        });
        bind('snap-left', normal, () => this._snap(-1));
        bind('snap-right', normal, () => this._snap(1));
        bind('toggle-maximize', normal, () => this._toggleMaximize());
        bind('minimize-window', normal, () => this._focusedWindow()?.minimize());
        bind('shortcuts-overlay', anywhere, () => this.showShortcuts());

        shelf?.actor?.connectObject('key-press-event', (_actor, event) => {
            if (event.get_key_symbol() !== Clutter.KEY_Escape)
                return Clutter.EVENT_PROPAGATE;
            global.stage.set_key_focus(null);
            global.display.focus_default_window(event.get_time());
            return Clutter.EVENT_STOP;
        }, this);
    }

    _focusedWindow() {
        const win = global.display.focus_window;
        if (!win || isDesktopWindow(win) || win.get_window_type() !== Meta.WindowType.NORMAL)
            return null;
        return win;
    }

    _focusShelf() {
        const shelf = this._shelf;
        if (!shelf?.actor)
            return;
        Main.overview.hide();
        shelf.reveal?.();
        const first = shelf.apps?.get_children().find(c => c.can_focus && c.visible);
        const target = first ?? Main.panel.statusArea['hypede-launcher'];
        if (target) {
            target.grab_key_focus();
        } else {
            shelf.actor.navigate_focus(null, St.DirectionType.TAB_FORWARD, false);
        }
    }

    _toggle(name) {
        const indicator = Main.panel.statusArea[name];
        if (!indicator?.menu)
            return;
        this._shelf?.reveal?.();
        if (indicator.menu.isOpen) {
            indicator.menu.close();
        } else {
            indicator.menu.open();
            indicator.menu.actor.navigate_focus(null, St.DirectionType.TAB_FORWARD, false);
        }
    }

    _snap(side) {
        const win = this._focusedWindow();
        if (!win || !win.allows_resize())
            return;
        const last = win._hypedeKeySnap;
        const frame = win.get_frame_rect();
        let index = 0;
        if (last && last.side === side && Math.abs(last.rect.x + (side > 0 ? last.rect.width : 0) -
            (frame.x + (side > 0 ? frame.width : 0))) <= 4 &&
            Math.abs(last.rect.width - frame.width) <= Math.max(32, last.rect.width * 0.05))
            index = (last.index + 1) % SNAP_WIDTHS.length;
        const width = SNAP_WIDTHS[index];
        const rect = placeWindow(win, side < 0 ? [0, 0, width, 1] : [1 - width, 0, width, 1]);
        win._hypedeKeySnap = {side, index, rect};
    }

    _toggleMaximize() {
        const win = this._focusedWindow();
        if (!win)
            return;
        if (win.maximized_horizontally && win.maximized_vertically)
            unmaximizeWindow(win);
        else if (win.can_maximize())
            maximizeWindow(win);
    }

    showShortcuts() {
        if (this._dialog)
            return;
        this._dialog = new ShortcutsDialog();
        this._dialog.connect('destroy', () => {
            this._dialog = null;
        });
        this._dialog.open();
    }

    destroy() {
        for (const key of this._keys)
            Main.wm.removeKeybinding(key);
        this._keys = [];
        this._shelf?.actor?.disconnectObject(this);
        this._dialog?.close();
        settingsCache.clear();
    }
}
