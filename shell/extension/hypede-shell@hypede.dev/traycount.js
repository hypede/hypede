// Пилюля-счётчик уведомлений в трее

import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {gettext as _} from 'resource:///org/gnome/shell/extensions/extension.js';

export class TrayNotifications {
    constructor() {
        this._label = new St.Label({y_align: Clutter.ActorAlign.CENTER, x_align: Clutter.ActorAlign.CENTER});
        this._icon = new St.Icon({icon_name: 'notifications-disabled-symbolic'});
        this._pill = new St.Button({
            style_class: 'hypede-tray-notifications',
            y_align: Clutter.ActorAlign.CENTER,
            x_align: Clutter.ActorAlign.CENTER,
            can_focus: true,
        });
        this._pill.connect('clicked', () => Main.panel.statusArea.dateMenu?.menu.toggle());
        this.actor = new St.Bin({child: this._pill, y_align: Clutter.ActorAlign.CENTER, visible: false});

        const dateMenu = Main.panel.statusArea.dateMenu?.container;
        const parent = dateMenu?.get_parent();
        if (parent)
            parent.insert_child_below(this.actor, dateMenu);
        else
            Main.panel._rightBox.insert_child_at_index(this.actor, 0);

        this._notifications = new Gio.Settings({schema_id: 'org.gnome.desktop.notifications'});
        this._notifications.connectObject('changed::show-banners', () => this._sync(), this);
        Main.sessionMode.connectObject('updated', () => this._sync(), this);

        this._dot = Main.panel.statusArea.dateMenu?._indicator ?? null;
        if (this._dot?._sync) {
            this._dot._sync = () => this._dot.hide();
            this._dot.hide();
        }

        const tray = Main.messageTray;
        tray.connectObject(
            'source-added', (_t, source) => this._watch(source),
            'source-removed', (_t, source) => {
                source.disconnectObject(this);
                this._sync();
            }, this);
        for (const source of tray.getSources())
            this._watch(source);
        this._sync();
    }

    _watch(source) {
        source.connectObject('notify::count', () => this._sync(), this);
        this._sync();
    }

    _sync() {
        const dnd = !this._notifications.get_boolean('show-banners');
        const count = Main.messageTray.getSources().reduce((sum, s) => sum + (s.count ?? 0), 0);
        this.actor.visible = (dnd || count > 0) && !Main.sessionMode.isLocked;
        if (dnd) {
            this._pill.add_style_class_name('dnd');
            this._pill.child = this._icon;
            this._pill.accessible_name = _('Do Not Disturb');
        } else {
            this._pill.remove_style_class_name('dnd');
            this._label.text = count > 9 ? '9+' : String(count);
            this._pill.child = this._label;
            this._pill.accessible_name = _('Notifications');
        }
    }

    destroy() {
        this._pill.child = null;
        this._icon.destroy();
        this._label.destroy();
        Main.messageTray.disconnectObject(this);
        Main.sessionMode.disconnectObject(this);
        for (const source of Main.messageTray.getSources())
            source.disconnectObject(this);
        this._notifications.disconnectObject(this);
        if (this._dot) {
            delete this._dot._sync;
            this._dot._sync?.();
        }
        this.actor.destroy();
    }
}
