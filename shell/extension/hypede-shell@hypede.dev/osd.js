// Громкость и яркость пузырём над треем

import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import Meta from 'gi://Meta';
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as Slider from 'resource:///org/gnome/shell/ui/slider.js';
import {InjectionManager} from 'resource:///org/gnome/shell/extensions/extension.js';

const HIDE_TIMEOUT = 1500;
const FADE_TIME = 150;
const GAP = 8;

export class OsdBubble {
    constructor(settings, shelf) {
        this._settings = settings;
        this._shelf = shelf;
        this._pending = [];
        this._hideId = 0;
        this._laterId = 0;

        this.actor = new St.BoxLayout({
            style_class: 'hypede-osd-bubble',
            visible: false,
            opacity: 0,
            y_align: Clutter.ActorAlign.CENTER,
        });
        this._icon = new St.Icon({y_align: Clutter.ActorAlign.CENTER});
        this._slider = new Slider.Slider(0);
        this._slider.reactive = false;
        this._slider.x_expand = true;
        this._slider.y_align = Clutter.ActorAlign.CENTER;
        this.actor.add_child(this._icon);
        this.actor.add_child(this._slider);
        Main.uiGroup.add_child(this.actor);

        const manager = Main.osdWindowManager;
        this._injections = new InjectionManager();
        if (typeof manager._showOsdWindow === 'function') {
            const self = this;
            this._injections.overrideMethod(manager, '_showOsdWindow', original => function (monitorIndex, icon, label, level, maxLevel) {
                if (level === null || level === undefined || label)
                    return original.call(this, monitorIndex, icon, label, level, maxLevel);
                return self._queue(monitorIndex, icon, level, maxLevel);
            });
        }
    }

    _queue(monitorIndex, icon, level, maxLevel) {
        this._pending.push({monitorIndex, icon, level, maxLevel});
        if (!this._laterId) {
            this._laterId = global.compositor.get_laters().add(Meta.LaterType.BEFORE_REDRAW, () => {
                this._laterId = 0;
                const pending = this._pending;
                this._pending = [];
                const main = pending.find(p => p.monitorIndex === Main.layoutManager.primaryIndex) ?? pending[0];
                if (main)
                    this._show(main);
                return GLib.SOURCE_REMOVE;
            });
        }
    }

    _show({icon, level, maxLevel}) {
        this._icon.gicon = icon;
        const max = maxLevel > 0 ? maxLevel : 1;
        this._slider.maximum_value = max;
        if ('overdrive_start' in this._slider)
            this._slider.overdrive_start = 1;
        const value = Math.min(level, max);
        this._place();

        const actor = this.actor;
        if (!actor.visible) {
            this._slider.value = value;
            actor.show();
            actor.get_parent().set_child_above_sibling(actor, null);
            actor.ease({opacity: 255, duration: FADE_TIME, mode: Clutter.AnimationMode.EASE_OUT_QUAD});
        } else {
            this._slider.ease_property('value', value, {duration: 100, mode: Clutter.AnimationMode.EASE_OUT_QUAD});
        }

        if (this._hideId)
            GLib.source_remove(this._hideId);
        this._hideId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, HIDE_TIMEOUT, () => {
            this._hideId = 0;
            actor.ease({
                opacity: 0,
                duration: FADE_TIME,
                mode: Clutter.AnimationMode.EASE_OUT_QUAD,
                onComplete: () => actor.hide(),
            });
            return GLib.SOURCE_REMOVE;
        });
    }

    _place() {
        const monitor = Main.layoutManager.primaryMonitor;
        if (!monitor)
            return;
        const [, w] = this.actor.get_preferred_width(-1);
        const [, h] = this.actor.get_preferred_height(w);
        const tray = Main.panel.statusArea.quickSettings?.container;
        const shelf = this._shelf?.actor;
        let x = monitor.x + monitor.width - w - GAP;
        let y = monitor.y + monitor.height - h - GAP;
        if (shelf?.mapped && tray?.mapped) {
            const [sx, sy] = shelf.get_transformed_position();
            const [sw, sh] = shelf.get_transformed_size();
            const [tx, ty] = tray.get_transformed_position();
            const [tw, th] = tray.get_transformed_size();
            switch (this._settings.get_string('shelf-position')) {
            case 'top':
                x = tx + tw - w;
                y = sy + sh + GAP;
                break;
            case 'left':
                x = sx + sw + GAP;
                y = ty + th - h;
                break;
            case 'right':
                x = sx - w - GAP;
                y = ty + th - h;
                break;
            default:
                x = tx + tw - w;
                y = sy - h - GAP;
            }
        }
        const banner = Main.messageTray._banner;
        if (banner?.mapped) {
            const [bx, by] = banner.get_transformed_position();
            const [bw, bh] = banner.get_transformed_size();
            if (x < bx + bw && x + w > bx && y < by + bh && y + h > by)
                y = by - h - GAP >= monitor.y + GAP ? by - h - GAP : by + bh + GAP;
        }
        x = Math.max(monitor.x + GAP, Math.min(x, monitor.x + monitor.width - w - GAP));
        y = Math.max(monitor.y + GAP, Math.min(y, monitor.y + monitor.height - h - GAP));
        this.actor.set_position(Math.round(x), Math.round(y));
    }

    destroy() {
        this._injections.clear();
        if (this._laterId)
            global.compositor.get_laters().remove(this._laterId);
        if (this._hideId)
            GLib.source_remove(this._hideId);
        this._laterId = this._hideId = 0;
        this.actor.destroy();
    }
}
