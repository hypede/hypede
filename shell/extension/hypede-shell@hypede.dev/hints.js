// Подсказки на рабочем столе, как в Chrome OS: каждая не чаще раза в сутки
// и не больше трёх раз

import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Meta from 'gi://Meta';
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {gettext as _} from 'resource:///org/gnome/shell/extensions/extension.js';

import {acceleratorKeys} from './keyboard.js';

const LIMIT = 3;
const PAUSE = 24 * 3600;
const SHOW_TIME = 8000;

export class DesktopHints {
    constructor(settings) {
        this._settings = settings;
        this._notifications = new Gio.Settings({schema_id: 'org.gnome.desktop.notifications'});
        this._copies = [];
        this._hideId = 0;

        this._label = new St.Label({y_align: Clutter.ActorAlign.CENTER});
        this._label.clutter_text.line_wrap = true;
        const box = new St.BoxLayout();
        box.add_child(new St.Icon({icon_name: 'hypede-hint-symbolic', y_align: Clutter.ActorAlign.CENTER}));
        box.add_child(this._label);
        this.actor = new St.Button({style_class: 'hypede-hint', child: box, visible: false, opacity: 0});
        this.actor.connect('clicked', () => this._hide());
        Main.layoutManager.addTopChrome(this.actor);

        global.display.get_selection().connectObject('owner-changed', (_s, type) => {
            if (type === Meta.SelectionType.SELECTION_CLIPBOARD)
                this._copied();
        }, this);
        global.window_manager.connectObject('size-change', (_wm, _actor, change) => {
            if (change === Meta.SizeChange.MAXIMIZE && this._settings.get_boolean('snap-menu'))
                this._show('layouts', _('Hold the pointer on the maximize button to put windows side by side'));
        }, this);
    }

    // Третье копирование за пять минут
    _copied() {
        const now = Date.now();
        this._copies = this._copies.filter(t => now - t < 300000).concat([now]);
        const keys = acceleratorKeys(this._settings.get_strv('clipboard-history')[0]);
        if (this._copies.length >= 3 && keys.length)
            this._show('clipboard', _('Press %s to paste one of the last things you copied').format(keys.join('+')));
    }

    _show(id, text) {
        if (this.actor.visible || Main.sessionMode.isLocked || global.display.focus_window?.is_fullscreen() ||
            !this._settings.get_boolean('show-hints') || !this._notifications.get_boolean('show-banners'))
            return;
        let shown = {};
        try {
            shown = JSON.parse(this._settings.get_string('hints-shown'));
        } catch {}
        const [count, last] = shown[id] ?? [0, 0];
        const now = Math.floor(GLib.get_real_time() / 1e6);
        if (count >= LIMIT || now - last < PAUSE)
            return;
        shown[id] = [count + 1, now];
        this._settings.set_string('hints-shown', JSON.stringify(shown));

        this._label.text = text;
        const area = Main.layoutManager.getWorkAreaForMonitor(Main.layoutManager.primaryIndex);
        const [, width] = this.actor.get_preferred_width(-1);
        const [, height] = this.actor.get_preferred_height(width);
        this.actor.set_position(Math.round(area.x + (area.width - width) / 2), area.y + area.height - height - 16);
        this.actor.show();
        this.actor.ease({opacity: 255, duration: 200, mode: Clutter.AnimationMode.EASE_OUT_QUAD});
        this._hideId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, SHOW_TIME, () => {
            this._hideId = 0;
            this._hide();
            return GLib.SOURCE_REMOVE;
        });
    }

    _hide() {
        if (this._hideId)
            GLib.source_remove(this._hideId);
        this._hideId = 0;
        this.actor.ease({
            opacity: 0,
            duration: 200,
            mode: Clutter.AnimationMode.EASE_OUT_QUAD,
            onComplete: () => this.actor.hide(),
        });
    }

    destroy() {
        if (this._hideId)
            GLib.source_remove(this._hideId);
        global.display.get_selection().disconnectObject(this);
        global.window_manager.disconnectObject(this);
        this.actor.destroy();
    }
}
