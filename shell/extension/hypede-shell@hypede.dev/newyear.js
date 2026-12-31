// Поздравление с Новым годом: салют в полночь 1 января

import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import GnomeDesktop from 'gi://GnomeDesktop';
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {gettext as _} from 'resource:///org/gnome/shell/extensions/extension.js';

import {userName} from './greeting.js';

const COLORS = ['#8ab4f8', '#f28b82', '#fdd663', '#81c995', '#c58af9', '#ffffff'];
const SPARKS = 64;
const ROCKET_STEP = 300;
const SHOW_TIME = 12000;

const rand = (a, b) => a + Math.random() * (b - a);

export class NewYear {
    constructor(settings) {
        this._settings = settings;
        this._clock = new GnomeDesktop.WallClock({time_only: true});
        this._clock.connectObject('notify::clock', () => this._check(), this);
        Main.sessionMode.connectObject('updated', () => this._check(), this);
    }

    // Под блокировкой и полноэкранным окном поздравление ждёт, но только 1 января
    _check() {
        const now = GLib.DateTime.new_now_local();
        if (now.get_day_of_year() !== 1 || this._settings.get_int('new-year-shown') === now.get_year() ||
            !this._settings.get_boolean('new-year') || Main.sessionMode.isLocked ||
            Main.layoutManager.primaryMonitor?.inFullscreen !== false)
            return;
        this._settings.set_int('new-year-shown', now.get_year());
        this._show(now.get_year());
    }

    _show(year) {
        this._overlay?.destroy();
        const {x, y, width, height} = Main.layoutManager.primaryMonitor;
        const text = new St.BoxLayout({
            orientation: Clutter.Orientation.VERTICAL, x_expand: true, y_expand: true,
            x_align: Clutter.ActorAlign.CENTER, y_align: Clutter.ActorAlign.CENTER,
        });
        text.add_child(new St.Label({style_class: 'hypede-new-year-date', text: `${year}`, x_align: Clutter.ActorAlign.CENTER}));
        text.add_child(new St.Label({
            style_class: 'hypede-greeting-title', x_align: Clutter.ActorAlign.CENTER,
            text: _('Happy New Year, %s!').format(userName()),
        }));
        this._sky = new St.Widget({x_expand: true, y_expand: true});
        const child = new St.Widget({layout_manager: new Clutter.BinLayout(), x_expand: true, y_expand: true});
        child.add_child(this._sky);
        child.add_child(text);
        this._overlay = new St.Button({style_class: 'hypede-new-year', x, y, width, height, child, opacity: 0});
        this._overlay.connect('clicked', () => this._hide());
        this._overlay.connect('destroy', () => {
            this._stop();
            this._overlay = null;
        });
        Main.layoutManager.addTopChrome(this._overlay);
        this._overlay.ease({opacity: 255, duration: 400, mode: Clutter.AnimationMode.EASE_OUT_QUAD});

        if (St.Settings.get().enable_animations && !this._settings.get_boolean('lite-mode')) {
            this._rocketId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, ROCKET_STEP, () => {
                this._rocket(rand(0.1, 0.9) * width, rand(0.12, 0.55) * height, height);
                return GLib.SOURCE_CONTINUE;
            });
        }
        this._hideId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, SHOW_TIME, () => {
            this._hide();
            return GLib.SOURCE_CONTINUE;
        });
    }

    _dot(x, y, size, color) {
        const dot = new St.Widget({
            x, y, width: size, height: size,
            style: `background-color: ${color}; border-radius: ${size / 2}px; box-shadow: 0 0 6px ${color};`,
        });
        this._sky.add_child(dot);
        return dot;
    }

    _rocket(x, y, from) {
        const color = COLORS[Math.floor(rand(0, COLORS.length))];
        const rocket = this._dot(x, from, 5, color);
        rocket.ease({
            y, duration: 700, mode: Clutter.AnimationMode.EASE_OUT_QUAD,
            onComplete: () => {
                rocket.destroy();
                this._burst(x, y, color);
            },
        });
    }

    _burst(x, y, color) {
        const radius = rand(130, 260);
        for (let i = 0; i < SPARKS; i++) {
            const angle = i / SPARKS * 2 * Math.PI, r = radius * Math.sqrt(rand(0.1, 1));
            const spark = this._dot(x, y, Math.round(rand(4, 9)), i % 4 ? color : '#ffffff');
            spark.ease({
                x: x + Math.cos(angle) * r, y: y + Math.sin(angle) * r + 40,
                duration: 1500, mode: Clutter.AnimationMode.EASE_OUT_QUART,
            });
            spark.ease({
                opacity: 0, duration: 1500, mode: Clutter.AnimationMode.EASE_IN_CUBIC,
                onComplete: () => spark.destroy(),
            });
        }
    }

    _stop() {
        for (const id of [this._rocketId, this._hideId]) {
            if (id)
                GLib.source_remove(id);
        }
        this._rocketId = this._hideId = 0;
    }

    _hide() {
        this._stop();
        this._overlay.ease({
            opacity: 0, duration: 400, mode: Clutter.AnimationMode.EASE_OUT_QUAD,
            onComplete: () => this._overlay.destroy(),
        });
    }

    destroy() {
        this._clock.disconnectObject(this);
        Main.sessionMode.disconnectObject(this);
        this._overlay?.destroy();
    }
}
