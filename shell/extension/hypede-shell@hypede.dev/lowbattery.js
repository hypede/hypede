// Автоэкономия и звуки зарядки

import Gio from 'gi://Gio';
import GLib from 'gi://GLib';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as MessageTray from 'resource:///org/gnome/shell/ui/messageTray.js';
import {gettext as _} from 'resource:///org/gnome/shell/extensions/extension.js';

const DEVICE = ['org.freedesktop.UPower', '/org/freedesktop/UPower/devices/DisplayDevice', 'org.freedesktop.UPower.Device'];
const PROFILES = [
    ['org.freedesktop.UPower.PowerProfiles', '/org/freedesktop/UPower/PowerProfiles', 'org.freedesktop.UPower.PowerProfiles'],
    ['net.hadess.PowerProfiles', '/net/hadess/PowerProfiles', 'net.hadess.PowerProfiles'],
];
// Яркость в GNOME 48
const GSD_SCREEN = ['org.gnome.SettingsDaemon.Power', '/org/gnome/SettingsDaemon/Power', 'org.gnome.SettingsDaemon.Power.Screen'];

const LOW = 20;
const DIM = 0.8;
// UPower.DeviceState
const CHARGING = 1;
const DISCHARGING = 2;
const FULL = 4;

function proxy(bus, [name, path, iface]) {
    return new Promise(resolve => {
        Gio.DBusProxy.new_for_bus(bus, Gio.DBusProxyFlags.DO_NOT_AUTO_START, null, name, path, iface, null,
            (_o, res) => {
                try {
                    const p = Gio.DBusProxy.new_for_bus_finish(res);
                    resolve(p.g_name_owner ? p : null);
                } catch {
                    resolve(null);
                }
            });
    });
}

function setProperty(p, name, value) {
    p.call('org.freedesktop.DBus.Properties.Set',
        new GLib.Variant('(ssv)', [p.g_interface_name, name, value]),
        Gio.DBusCallFlags.NONE, -1, null, (o, res) => {
            try {
                o.call_finish(res);
            } catch (e) {
                console.warn(`HypeDE: ${name} не изменён: ${e.message}`);
            }
        });
}

export class LowBattery {
    constructor(settings) {
        this._settings = settings;
        this._notifications = new Gio.Settings({schema_id: 'org.gnome.desktop.notifications'});
        this._state = null;
        this._saver = null;
        this._dismissed = false;
        this._init().catch(e => console.warn(`HypeDE: автоэкономия: ${e.message}`));
    }

    async _init() {
        const device = await proxy(Gio.BusType.SYSTEM, DEVICE);
        let profiles = null;
        for (const p of PROFILES) {
            profiles = await proxy(Gio.BusType.SYSTEM, p);
            if (profiles)
                break;
        }
        if (this._destroyed || !device)
            return;
        this._device = device;
        this._profiles = profiles;
        device.connectObject('g-properties-changed', () => this._sync(), this);
        this._sync();
    }

    _get(p, name) {
        return p?.get_cached_property(name)?.unpack();
    }

    _sync() {
        const device = this._device;
        if (!this._get(device, 'IsPresent'))
            return;
        const state = this._get(device, 'State');
        const percent = this._get(device, 'Percentage') ?? 100;
        const previous = this._state;
        this._state = state;

        if (state === DISCHARGING) {
            if (percent > LOW)
                this._dismissed = false;
            else if (!this._saver && !this._dismissed && this._settings.get_boolean('battery-saver-auto'))
                this._enable(percent);
            return;
        }
        this._dismissed = false;
        this._disable();
        if (previous === DISCHARGING && (state === CHARGING || state === FULL))
            this._chargeSound(percent);
    }

    async _enable(percent) {
        const profile = this._get(this._profiles, 'ActiveProfile');
        this._saver = {profile, brightness: null};
        if (this._profiles && profile !== 'power-saver')
            setProperty(this._profiles, 'ActiveProfile', new GLib.Variant('s', 'power-saver'));
        await this._dim();
        this._notify(percent);
    }

    // Яркость −20 %
    async _dim() {
        const scale = Main.brightnessManager?.globalScale;
        if (scale && typeof scale.value === 'number') {
            this._saver.brightness = {scale, value: scale.value};
            scale.value *= DIM;
            return;
        }
        const screen = await proxy(Gio.BusType.SESSION, GSD_SCREEN);
        const value = this._get(screen, 'Brightness');
        if (!screen || typeof value !== 'number' || value < 0 || !this._saver)
            return;
        this._saver.brightness = {screen, value};
        setProperty(screen, 'Brightness', new GLib.Variant('i', Math.round(value * DIM)));
    }

    _disable() {
        const saver = this._saver;
        this._saver = null;
        if (!saver)
            return;
        this._notification?.destroy();
        this._notification = null;
        if (this._profiles && saver.profile && saver.profile !== 'power-saver' &&
            this._get(this._profiles, 'ActiveProfile') === 'power-saver')
            setProperty(this._profiles, 'ActiveProfile', new GLib.Variant('s', saver.profile));
        const b = saver.brightness;
        if (b?.scale)
            b.scale.value = Math.max(b.scale.value, b.value);
        else if (b?.screen)
            setProperty(b.screen, 'Brightness', new GLib.Variant('i', b.value));
    }

    _notify(percent) {
        const source = MessageTray.getSystemSource();
        const notification = new MessageTray.Notification({
            source,
            title: _('Battery Saver is on'),
            body: _('Battery at %d %%. Brightness and effects are reduced until you plug in.').format(Math.round(percent)),
            iconName: 'battery-level-20-symbolic',
        });
        notification.addAction(_('Turn off'), () => {
            this._dismissed = true;
            this._disable();
        });
        notification.connect('destroy', () => {
            if (this._notification === notification)
                this._notification = null;
        });
        this._notification = notification;
        source.addNotification(notification);
    }

    _chargeSound(percent) {
        if (!this._notifications.get_boolean('show-banners'))
            return;
        const level = percent > 80 ? 'high' : percent >= 16 ? 'medium' : 'low';
        global.display.get_sound_player().play_from_theme(`hypede-charge-${level}`, _('Charging'), null);
    }

    destroy() {
        this._destroyed = true;
        this._device?.disconnectObject(this);
        this._disable();
    }
}
