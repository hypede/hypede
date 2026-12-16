// Эскизы окон над значком полки

import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import Pango from 'gi://Pango';
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {gettext as _} from 'resource:///org/gnome/shell/extensions/extension.js';

const SHOW_DELAY = 400;
const SWITCH_DELAY = 120;
const HIDE_DELAY = 300;
const THUMB_W = 220;
const THUMB_H = 140;
const GAP = 10;

const WindowPreview = class {
    constructor(previews, win) {
        this._previews = previews;
        this.win = win;

        this.actor = new St.Widget({layout_manager: new Clutter.BinLayout(), track_hover: true, reactive: true});
        this._button = new St.Button({
            style_class: 'hypede-window-preview',
            can_focus: true,
            reactive: true,
            accessible_name: win.get_title() ?? '',
        });
        this.actor.add_child(this._button);
        const box = new St.BoxLayout({orientation: Clutter.Orientation.VERTICAL, style_class: 'hypede-window-preview-box'});
        this._button.set_child(box);

        const thumb = new St.Widget({
            style_class: 'hypede-window-preview-thumb',
            layout_manager: new Clutter.BinLayout(),
            width: THUMB_W,
            height: THUMB_H,
        });
        box.add_child(thumb);
        const source = win.get_compositor_private();
        if (source && !win.minimized) {
            const rect = win.get_frame_rect();
            const buffer = win.get_buffer_rect();
            const scale = Math.min(THUMB_W / rect.width, THUMB_H / rect.height, 1);
            const clip = new St.Widget({
                width: Math.round(rect.width * scale),
                height: Math.round(rect.height * scale),
                clip_to_allocation: true,
                x_align: Clutter.ActorAlign.CENTER,
                y_align: Clutter.ActorAlign.CENTER,
                style_class: 'hypede-window-preview-clip',
            });
            const clone = new Clutter.Clone({source});
            clone.set_scale(scale, scale);
            clone.set_position(Math.round((buffer.x - rect.x) * scale), Math.round((buffer.y - rect.y) * scale));
            clip.add_child(clone);
            thumb.add_child(clip);
        } else {
            const app = previews.appFor(win);
            const icon = app?.create_icon_texture(64) ?? new St.Icon({icon_name: 'application-x-executable', icon_size: 64});
            icon.x_align = icon.y_align = Clutter.ActorAlign.CENTER;
            thumb.add_child(icon);
        }

        const title = new St.Label({
            style_class: 'hypede-window-preview-title',
            text: win.get_title() || previews.appFor(win)?.get_name() || '',
            width: THUMB_W,
        });
        title.clutter_text.ellipsize = Pango.EllipsizeMode.END;
        box.add_child(title);

        this._close = new St.Button({
            style_class: 'hypede-window-preview-close',
            child: new St.Icon({icon_name: 'window-close-symbolic', icon_size: 12}),
            x_align: Clutter.ActorAlign.END,
            y_align: Clutter.ActorAlign.START,
            opacity: 0,
            accessible_name: _('Close'),
            visible: win.can_close(),
        });
        this.actor.add_child(this._close);
        this._close.connect('clicked', () => {
            win.delete(global.get_current_time());
            previews.removePreview(this);
        });
        this.actor.connect('notify::hover', () => {
            this._close.ease({opacity: this.actor.hover ? 255 : 0, duration: 120});
        });
        this._button.connect('clicked', (_b, button) => {
            if (button === Clutter.BUTTON_MIDDLE) {
                win.delete(global.get_current_time());
                previews.removePreview(this);
                return;
            }
            previews.hide(true);
            Main.activateWindow(win);
        });
        this._button.button_mask = St.ButtonMask.ONE | St.ButtonMask.TWO;
        win.connectObject('unmanaged', () => previews.removePreview(this), this);
    }

    destroy() {
        this.win.disconnectObject(this);
        this.actor.destroy();
    }
};

export class WindowPreviews {
    constructor(shelfApps) {
        this._apps = shelfApps;
        this._settings = shelfApps.settings;
        this._owner = null;
        this._items = [];
        this._showId = 0;
        this._hideId = 0;

        this.actor = new St.BoxLayout({
            style_class: 'hypede-window-previews',
            reactive: true,
            track_hover: true,
            visible: false,
        });
        this._header = new St.Label({style_class: 'hypede-window-previews-app'});
        this._list = new St.BoxLayout({style_class: 'hypede-window-previews-list'});
        const column = new St.BoxLayout({orientation: Clutter.Orientation.VERTICAL});
        column.add_child(this._header);
        column.add_child(this._list);
        this.actor.add_child(column);
        Main.layoutManager.addTopChrome(this.actor);
        this.actor.connect('notify::hover', () => {
            if (this.actor.hover)
                this._cancelHide();
            else
                this._queueHide();
        });
        global.display.connectObject('restacked', () => this._prune(), this);
    }

    get enabled() {
        return this._settings.get_boolean('shelf-window-previews');
    }

    // Будут ли у значка эскизы
    wants(icon) {
        return this.enabled && icon.previewWindows().length > 0;
    }

    get isOpen() {
        return this.actor.visible;
    }

    appFor(_win) {
        return this._owner?.app;
    }

    hover(icon, inside) {
        if (!inside) {
            if (this._owner === icon)
                this._queueHide();
            this._cancelShow(icon);
            return;
        }
        if (!this.wants(icon))
            return;
        this._cancelHide();
        if (this._owner === icon && this.isOpen)
            return;
        this._cancelShow();
        this._pending = icon;
        this._showId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, this.isOpen ? SWITCH_DELAY : SHOW_DELAY, () => {
            this._showId = 0;
            this._pending = null;
            if (icon.hover && icon.mapped)
                this.show(icon);
            return GLib.SOURCE_REMOVE;
        });
    }

    show(icon) {
        const windows = icon.previewWindows();
        if (!windows.length) {
            this.hide();
            return;
        }
        this._clear();
        this._owner = icon;
        this._header.text = icon.app.get_name();
        for (const win of windows) {
            const item = new WindowPreview(this, win);
            this._items.push(item);
            this._list.add_child(item.actor);
        }
        icon.cancelTooltip();
        const wasOpen = this.isOpen;
        this.actor.set_size(-1, -1);
        this.actor.show();
        Main.layoutManager.uiGroup.set_child_above_sibling(this.actor, null);
        this._place(icon);
        if (!wasOpen) {
            this.actor.opacity = 0;
            this.actor.set_pivot_point(0.5, this._apps.shelf.position === 'top' ? 0 : 1);
            this.actor.set_scale(0.94, 0.94);
            this.actor.ease({
                opacity: 255,
                scale_x: 1,
                scale_y: 1,
                duration: 150,
                mode: Clutter.AnimationMode.EASE_OUT_CUBIC,
            });
        }
    }

    _place(icon) {
        const [x, y] = icon.get_transformed_position();
        const [w, h] = icon.get_transformed_size();
        const [, natW] = this.actor.get_preferred_width(-1);
        const [, natH] = this.actor.get_preferred_height(natW);
        const monitor = Main.layoutManager.findMonitorForActor(icon) ?? Main.layoutManager.primaryMonitor;
        let px, py;
        switch (this._apps.shelf.position) {
        case 'left':
            px = x + w + GAP;
            py = y + h / 2 - natH / 2;
            break;
        case 'right':
            px = x - natW - GAP;
            py = y + h / 2 - natH / 2;
            break;
        case 'top':
            px = x + w / 2 - natW / 2;
            py = y + h + GAP;
            break;
        default:
            px = x + w / 2 - natW / 2;
            py = y - natH - GAP;
        }
        px = Math.max(monitor.x + 8, Math.min(px, monitor.x + monitor.width - natW - 8));
        py = Math.max(monitor.y + 8, Math.min(py, monitor.y + monitor.height - natH - 8));
        this.actor.set_position(Math.round(px), Math.round(py));
    }

    removePreview(item) {
        const index = this._items.indexOf(item);
        if (index < 0)
            return;
        this.actor.set_size(this.actor.width, this.actor.height);
        this._items.splice(index, 1);
        item.destroy();
        if (!this._items.length)
            this.hide(true);
    }

    // Окна могли закрыться или уйти на другой стол, пока панель открыта
    _prune() {
        if (!this.isOpen || !this._owner)
            return;
        const alive = new Set(this._owner.previewWindows());
        for (const item of [...this._items]) {
            if (!alive.has(item.win))
                this.removePreview(item);
        }
    }

    _queueHide() {
        this._cancelHide();
        this._hideId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, HIDE_DELAY, () => {
            this._hideId = 0;
            if (!this._pointerInside())
                this.hide();
            return GLib.SOURCE_REMOVE;
        });
    }

    _pointerInside() {
        const [px, py] = global.get_pointer();
        const inside = actor => {
            if (!actor?.mapped)
                return false;
            const [x, y] = actor.get_transformed_position();
            const [w, h] = actor.get_transformed_size();
            return px >= x - 2 && px < x + w + 2 && py >= y - 2 && py < y + h + 2;
        };
        return inside(this.actor) || inside(this._owner);
    }

    _cancelHide() {
        if (this._hideId)
            GLib.source_remove(this._hideId);
        this._hideId = 0;
    }

    _cancelShow(icon = null) {
        if (icon && this._pending !== icon)
            return;
        if (this._showId)
            GLib.source_remove(this._showId);
        this._showId = 0;
        this._pending = null;
    }

    hide(now = false) {
        this._cancelShow();
        this._cancelHide();
        if (!this.isOpen)
            return;
        this._owner = null;
        if (now || !St.Settings.get().enable_animations) {
            this.actor.remove_all_transitions();
            this.actor.hide();
            this._clear();
            return;
        }
        this.actor.ease({
            opacity: 0,
            duration: 120,
            mode: Clutter.AnimationMode.EASE_OUT_QUAD,
            onStopped: () => {
                if (this._owner)
                    return;
                this.actor.hide();
                this._clear();
            },
        });
    }

    _clear() {
        for (const item of this._items)
            item.destroy();
        this._items = [];
    }

    destroy() {
        this._cancelShow();
        this._cancelHide();
        global.display.disconnectObject(this);
        this._clear();
        Main.layoutManager.removeChrome(this.actor);
        this.actor.destroy();
    }
}

