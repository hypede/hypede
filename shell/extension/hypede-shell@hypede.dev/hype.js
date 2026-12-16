// Фичи из других рабочих столов

import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import GObject from 'gi://GObject';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as MessageTray from 'resource:///org/gnome/shell/ui/messageTray.js';
import {gettext as _, ngettext} from 'resource:///org/gnome/shell/extensions/extension.js';

import {ShakeDetector} from './shake.js';

const DROPDOWN_CLASS = 'dev.hypede.Terminal.Dropdown';
const DROPDOWN_HEIGHT = 0.45;
const SLIDE_MS = 220;

// Встряхивание
const SHAKE_SIZE = 96;
const SHAKE_HOLD = 900;
// События мыши чаще, чем раз в столько мс, не разбираются
const SHAKE_MIN_STEP = 6;
// Запасной вариант без сигнала position-invalidated
const SHAKE_POLL = 16;
const SHAKE_IDLE = 500;
const BUTTONS = Clutter.ModifierType.BUTTON1_MASK | Clutter.ModifierType.BUTTON2_MASK |
    Clutter.ModifierType.BUTTON3_MASK | Clutter.ModifierType.BUTTON4_MASK |
    Clutter.ModifierType.BUTTON5_MASK;

const UPDATE_FIRST_CHECK = 10 * 60;
const UPDATE_INTERVAL = 6 * 60 * 60;

export class HypeFeatures {
    constructor(settings) {
        this._settings = settings;
        this._interface = new Gio.Settings({schema_id: 'org.gnome.desktop.interface'});

        Main.wm.addKeybinding('dropdown-terminal', settings, Meta.KeyBindingFlags.NONE,
            Shell.ActionMode.NORMAL | Shell.ActionMode.OVERVIEW, () => this._toggleDropdown());
        global.display.connectObject('window-created', (_d, win) => this._maybeDropdown(win), this);

        this._recoverCursor();
        settings.connectObject('changed::shake-to-find', () => this._syncShake(), this);
        this._syncShake();

        settings.connectObject('changed::update-check', () => this._syncUpdates(), this);
        this._syncUpdates();
    }

    // Выпадающий терминал

    _dropdown() {
        return global.get_window_actors().map(a => a.meta_window)
            .find(w => w?.get_wm_class() === DROPDOWN_CLASS) ?? null;
    }

    _toggleDropdown() {
        const win = this._dropdown();
        if (!win) {
            this._launching = true;
            try {
                Gio.Subprocess.new(['hypede-terminal', '--dropdown'], Gio.SubprocessFlags.NONE);
            } catch (e) {
                this._launching = false;
                Main.notifyError(_('Could not open the terminal'), e.message);
            }
            return;
        }
        if (win.minimized || !win.has_focus())
            this._showDropdown(win);
        else
            this._hideDropdown(win);
    }

    _maybeDropdown(win) {
        if (win.get_wm_class() !== DROPDOWN_CLASS) {
            if (this._launching)
                win.connectObject('notify::wm-class', () => this._maybeDropdown(win), this);
            return;
        }
        this._launching = false;
        win.disconnectObject(this);
        const actor = win.get_compositor_private();
        actor?.connectObject('first-frame', () => {
            GLib.idle_add(GLib.PRIORITY_DEFAULT, () => {
                this._showDropdown(win);
                return GLib.SOURCE_REMOVE;
            });
        }, this);
        win.connectObject('unmanaged', () => win.disconnectObject(this), this);
    }

    _place(win) {
        const monitor = global.display.get_current_monitor();
        const area = Main.layoutManager.getWorkAreaForMonitor(monitor);
        const width = Math.round(area.width * 0.9);
        const height = Math.round(area.height * DROPDOWN_HEIGHT);
        win.stick();
        win.make_above();
        win.move_to_monitor(monitor);
        win.move_resize_frame(false, area.x + Math.round((area.width - width) / 2), area.y, width, height);
    }

    _showDropdown(win) {
        if (win.minimized)
            win.unminimize();
        this._place(win);
        win.activate(global.get_current_time());
        const actor = win.get_compositor_private();
        if (!actor)
            return;
        actor.remove_all_transitions();
        actor.translation_y = -actor.height;
        actor.ease({translation_y: 0, duration: SLIDE_MS, mode: Clutter.AnimationMode.EASE_OUT_CUBIC});
    }

    _hideDropdown(win) {
        const actor = win.get_compositor_private();
        if (!actor) {
            win.minimize();
            return;
        }
        actor.remove_all_transitions();
        actor.ease({
            translation_y: -actor.height,
            duration: SLIDE_MS,
            mode: Clutter.AnimationMode.EASE_IN_CUBIC,
            onStopped: () => {
                win.minimize();
                actor.translation_y = 0;
            },
        });
    }

    // Встряхни

    _syncShake() {
        const on = this._settings.get_boolean('shake-to-find');
        if (on && !this._shakeOn) {
            this._shakeOn = true;
            this._detector = new ShakeDetector();
            this._tracker = global.backend.get_cursor_tracker();
            if (GObject.signal_lookup('position-invalidated', this._tracker.constructor.$gtype)) {
                this._tracker.connectObject('position-invalidated', () => this._onPointerMoved(), this);
            } else {
                const monitor = global.backend.get_core_idle_monitor();
                this._idleWatch = monitor.add_idle_watch(SHAKE_IDLE, () => this._stopPolling());
                this._startPolling();
            }
        } else if (!on && this._shakeOn) {
            this._shakeOn = false;
            this._tracker?.disconnectObject(this);
            if (this._idleWatch)
                global.backend.get_core_idle_monitor().remove_watch(this._idleWatch);
            this._idleWatch = 0;
            this._stopPolling();
            this._restoreCursor();
        }
    }

    _startPolling() {
        if (this._pollId)
            return;
        this._pollId = GLib.timeout_add(GLib.PRIORITY_DEFAULT_IDLE, SHAKE_POLL, () => {
            this._onPointerMoved();
            return GLib.SOURCE_CONTINUE;
        });
    }

    _stopPolling() {
        if (this._pollId)
            GLib.source_remove(this._pollId);
        this._pollId = 0;
        const monitor = global.backend.get_core_idle_monitor();
        if (this._idleWatch && !this._activeWatch) {
            this._activeWatch = monitor.add_user_active_watch(() => {
                this._activeWatch = 0;
                this._startPolling();
            });
        } else if (!this._idleWatch && this._activeWatch) {
            monitor.remove_watch(this._activeWatch);
            this._activeWatch = 0;
        }
    }

    _onPointerMoved() {
        const now = GLib.get_monotonic_time() / 1000;
        if (now - (this._lastSample ?? 0) < SHAKE_MIN_STEP)
            return;
        this._lastSample = now;

        const [x, y, mods] = global.get_pointer();
        if (!this._mayShake(mods)) {
            this._detector.reset();
            return;
        }
        const index = global.display.get_current_monitor();
        const geometry = global.display.get_monitor_geometry(index);
        const scale = global.display.get_monitor_scale(index);
        const diagonal = Math.hypot(geometry.width, geometry.height);
        if (this._detector.feed(x, y, now, scale, diagonal))
            this._growCursor();
        else if (this._savedSize !== undefined && this._detector.speed > 600 * scale)
            this._holdCursor();
    }

    _mayShake(mods) {
        if (mods & BUTTONS)
            return false;
        if (!this._tracker.get_pointer_visible() || !this._tracker.get_sprite())
            return false;
        if (global.display.is_grabbed?.() || Main.overview.animationInProgress)
            return false;
        const focus = global.display.focus_window;
        if (!focus)
            return true;
        if (focus.is_fullscreen())
            return false;
        return !this._isGame(focus);
    }

    _isGame(win) {
        if (win._hypedeIsGame !== undefined)
            return win._hypedeIsGame;
        const wmClass = win.get_wm_class() ?? '';
        let game = wmClass.startsWith('steam_app_') || wmClass.startsWith('steam_proton');
        if (!game) {
            const info = Shell.WindowTracker.get_default().get_window_app(win)?.get_app_info();
            const categories = info?.get_categories?.() ?? '';
            game = categories.split(';').includes('Game');
        }
        win._hypedeIsGame = game;
        return game;
    }

    _growCursor() {
        if (this._savedSize === undefined) {
            this._savedSize = this._interface.get_int('cursor-size');
            this._settings.set_int('shake-saved-cursor-size', this._savedSize);
            this._interface.set_int('cursor-size', Math.min(256, Math.max(SHAKE_SIZE, this._savedSize * 2)));
        }
        this._holdCursor();
    }

    _holdCursor() {
        if (this._restoreId)
            GLib.source_remove(this._restoreId);
        this._restoreId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, SHAKE_HOLD, () => {
            this._restoreId = 0;
            this._restoreCursor();
            return GLib.SOURCE_REMOVE;
        });
    }

    _restoreCursor() {
        if (this._restoreId) {
            GLib.source_remove(this._restoreId);
            this._restoreId = 0;
        }
        if (this._savedSize !== undefined) {
            this._interface.set_int('cursor-size', this._savedSize);
            this._savedSize = undefined;
        }
        if (this._settings.get_int('shake-saved-cursor-size'))
            this._settings.set_int('shake-saved-cursor-size', 0);
    }

    // Курсор остался большим после падения оболочки
    _recoverCursor() {
        const saved = this._settings.get_int('shake-saved-cursor-size');
        if (saved > 0) {
            this._interface.set_int('cursor-size', saved);
            this._settings.set_int('shake-saved-cursor-size', 0);
        }
    }

    // Обновления

    _syncUpdates() {
        const on = this._settings.get_boolean('update-check') && GLib.find_program_in_path('checkupdates');
        if (on && !this._updateId) {
            this._updateId = GLib.timeout_add_seconds(GLib.PRIORITY_LOW, UPDATE_FIRST_CHECK, () => {
                this._checkUpdates();
                this._updateId = GLib.timeout_add_seconds(GLib.PRIORITY_LOW, UPDATE_INTERVAL, () => {
                    this._checkUpdates();
                    return GLib.SOURCE_CONTINUE;
                });
                return GLib.SOURCE_REMOVE;
            });
        } else if (!on && this._updateId) {
            GLib.source_remove(this._updateId);
            this._updateId = 0;
        }
    }

    _checkUpdates() {
        let process;
        try {
            process = Gio.Subprocess.new(['checkupdates'], Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_SILENCE);
        } catch {
            return;
        }
        process.communicate_utf8_async(null, null, (proc, result) => {
            let out = '';
            try {
                [, out] = proc.communicate_utf8_finish(result);
            } catch {
                return;
            }
            const packages = (out ?? '').split('\n').filter(line => line.trim());
            const key = packages.join('|');
            if (!packages.length || key === this._notified)
                return;
            this._notified = key;
            this._notifyUpdates(packages);
        });
    }

    _notifyUpdates(packages) {
        const source = MessageTray.getSystemSource();
        const notification = new MessageTray.Notification({
            source,
            title: _('Updates are available'),
            body: ngettext('%d package can be updated', '%d packages can be updated', packages.length)
                .format(packages.length),
            iconName: 'software-update-available-symbolic',
        });
        notification.addAction(_('Update'), () => {
            const script = 'sudo pacman -Syu; echo; read -r -p "$0"';
            try {
                Gio.Subprocess.new(['hypede-terminal', '-e', 'sh', '-c', script, _('Press Enter to close')],
                    Gio.SubprocessFlags.NONE);
            } catch (e) {
                Main.notifyError(_('Could not open the terminal'), e.message);
            }
        });
        notification.addAction(_('Later'), () => {});
        source.addNotification(notification);
    }

    destroy() {
        Main.wm.removeKeybinding('dropdown-terminal');
        global.display.disconnectObject(this);
        this._settings.disconnectObject(this);
        for (const actor of global.get_window_actors())
            actor.meta_window?.disconnectObject(this);
        this._tracker?.disconnectObject(this);
        if (this._idleWatch)
            global.backend.get_core_idle_monitor().remove_watch(this._idleWatch);
        this._idleWatch = 0;
        this._stopPolling();
        this._restoreCursor();
        if (this._updateId)
            GLib.source_remove(this._updateId);
        this._updateId = 0;
    }
}
