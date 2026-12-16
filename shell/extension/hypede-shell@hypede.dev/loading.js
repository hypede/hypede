// Фигуры-индикатор там, где что-то загружается

import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import Mtk from 'gi://Mtk';
import Shell from 'gi://Shell';
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {gettext as _} from 'resource:///org/gnome/shell/extensions/extension.js';
import {explicitLite} from './battery.js';
import {ShapeLoader} from './shapes.js';

const LAUNCH_DELAY = 350;
const CURSOR_GAP = 18;
const FADE = 250;
// Сколько ждать после темы, пока оболочка перерисуется
const THEME_SETTLE = 350;
const THEME_TIMEOUT = 10000;

export class LoadingIndicators {
    constructor(settings) {
        this._settings = settings;
        this._starting = new Set();
        this._delayId = 0;
        this._splash = null;

        if (Main.layoutManager._startingUp)
            this._showStartup();

        Shell.AppSystem.get_default().connectObject('app-state-changed', (_sys, app) => this._onState(app), this);
        settings.connectObject('changed::theme-busy', () => this._syncTheme(), this);
        this._syncTheme();
    }

    // Лёгкий режим или выключенные анимации
    _still() {
        return explicitLite(this._settings) || !St.Settings.get().enable_animations;
    }

    _showStartup() {
        this._startup = new St.Widget({style_class: 'hypede-startup', layout_manager: new Clutter.BinLayout()});
        this._startup.add_constraint(new Clutter.BindConstraint({source: global.stage, coordinate: Clutter.BindCoordinate.ALL}));
        this._startup.add_child(new ShapeLoader({
            size: 72, palette: 'dark', still: this._still(),
            x_align: Clutter.ActorAlign.CENTER, y_align: Clutter.ActorAlign.CENTER,
        }));
        Main.uiGroup.add_child(this._startup);
        Main.layoutManager.connectObject('startup-complete', () => {
            this._startup?.ease({
                opacity: 0, duration: 400, mode: Clutter.AnimationMode.EASE_OUT_QUAD,
                onComplete: () => this._dropStartup(),
            });
        }, this);
    }

    _dropStartup() {
        this._startup?.destroy();
        this._startup = null;
    }

    // Экран загрузки, пока применяется тема
    _syncTheme() {
        if (this._settings.get_boolean('theme-busy'))
            this._showTheme();
        else if (this._theme)
            this._later(THEME_SETTLE, () => this._hideTheme());
    }

    _later(ms, callback) {
        if (this._themeId)
            GLib.source_remove(this._themeId);
        this._themeId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, ms, () => {
            this._themeId = 0;
            callback();
            return GLib.SOURCE_REMOVE;
        });
    }

    _showTheme() {
        this._later(THEME_TIMEOUT, () => this._hideTheme());
        if (this._theme)
            return;
        this._theme = new St.BoxLayout({
            style_class: 'hypede-theme-loading', orientation: Clutter.Orientation.VERTICAL, opacity: 0, reactive: true,
            x_align: Clutter.ActorAlign.FILL, y_align: Clutter.ActorAlign.FILL,
        });
        this._theme.add_constraint(new Clutter.BindConstraint({source: global.stage, coordinate: Clutter.BindCoordinate.ALL}));
        const center = {x_align: Clutter.ActorAlign.CENTER, y_align: Clutter.ActorAlign.CENTER};
        this._theme.add_child(new St.Widget({y_expand: true}));
        this._theme.add_child(new ShapeLoader({size: 72, palette: 'dark', still: this._still(), ...center}));
        this._theme.add_child(new St.Label({style_class: 'hypede-theme-loading-label', text: _('Applying theme…'), ...center}));
        this._theme.add_child(new St.Widget({y_expand: true}));
        Main.uiGroup.add_child(this._theme);
        this._theme.ease({opacity: 255, duration: 180, mode: Clutter.AnimationMode.EASE_OUT_QUAD});
    }

    _hideTheme() {
        const overlay = this._theme;
        this._theme = null;
        overlay?.ease({
            opacity: 0, duration: 300, mode: Clutter.AnimationMode.EASE_OUT_QUAD,
            onComplete: () => overlay.destroy(),
        });
    }

    _onState(app) {
        if (app.state === Shell.AppState.STARTING) {
            this._starting.add(app);
            if (!this._delayId && !this._splash) {
                this._delayId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, LAUNCH_DELAY, () => {
                    this._delayId = 0;
                    const last = [...this._starting].pop();
                    if (last)
                        this._showSplash(last);
                    return GLib.SOURCE_REMOVE;
                });
            }
            return;
        }
        this._starting.delete(app);
        if (this._starting.size === 0)
            this._hideSplash();
    }

    // Значок программы на фигурах — у курсора, а не посреди экрана
    _showSplash(app) {
        const [px, py] = global.get_pointer();
        const monitor = Main.layoutManager.monitors[global.display.get_monitor_index_for_rect(new Mtk.Rectangle({x: px, y: py, width: 1, height: 1}))]
            ?? Main.layoutManager.primaryMonitor;
        if (!monitor || Main.sessionMode.isLocked)
            return;
        const size = 56;
        const dark = St.Settings.get().color_scheme === St.SystemColorScheme.PREFER_DARK;
        this._splash = new St.Widget({
            style_class: 'hypede-launch-splash',
            layout_manager: new Clutter.BinLayout(),
            opacity: 0, scale_x: 0.8, scale_y: 0.8,
        });
        this._splash.set_pivot_point(0.5, 0.5);
        this._splash.add_child(new ShapeLoader({size, palette: dark ? 'dark' : 'light', still: this._still()}));
        this._splash.add_child(new St.Icon({
            gicon: app.get_icon(), icon_size: 28,
            x_align: Clutter.ActorAlign.CENTER, y_align: Clutter.ActorAlign.CENTER,
        }));
        Main.uiGroup.add_child(this._splash);
        // У края экрана — с другой стороны от курсора
        const side = (p, start, length) => p + CURSOR_GAP + size <= start + length ? p + CURSOR_GAP : p - CURSOR_GAP - size;
        const x = side(px, monitor.x, monitor.width);
        const y = side(py, monitor.y, monitor.height);
        this._splash.set_position(x, y);
        this._splash.ease({opacity: 255, scale_x: 1, scale_y: 1, duration: FADE, mode: Clutter.AnimationMode.EASE_OUT_QUAD});
    }

    _hideSplash() {
        if (this._delayId)
            GLib.source_remove(this._delayId);
        this._delayId = 0;
        const splash = this._splash;
        this._splash = null;
        splash?.ease({
            opacity: 0, scale_x: 1.1, scale_y: 1.1, duration: FADE, mode: Clutter.AnimationMode.EASE_OUT_QUAD,
            onComplete: () => splash.destroy(),
        });
    }

    destroy() {
        Shell.AppSystem.get_default().disconnectObject(this);
        Main.layoutManager.disconnectObject(this);
        this._settings.disconnectObject(this);
        if (this._themeId)
            GLib.source_remove(this._themeId);
        this._theme?.destroy();
        this._starting.clear();
        this._hideSplash();
        this._dropStartup();
    }
}
