// Экономия эффектов на батарее

import Gio from 'gi://Gio';

const UPOWER = ['org.freedesktop.UPower', '/org/freedesktop/UPower', 'org.freedesktop.UPower'];
const PROFILES = [
    ['org.freedesktop.UPower.PowerProfiles', '/org/freedesktop/UPower/PowerProfiles', 'org.freedesktop.UPower.PowerProfiles'],
    ['net.hadess.PowerProfiles', '/net/hadess/PowerProfiles', 'net.hadess.PowerProfiles'],
];

// Включён ли лёгкий режим самим пользователем, без учёта экономии
export function explicitLite(settings) {
    return Gio.Settings.prototype.get_boolean.call(settings, 'lite-mode');
}

export class BatterySaver {
    constructor(settings) {
        this._settings = settings;
        this._onBattery = false;
        this._saver = false;
        this._active = false;
        this._proxies = [];

        const real = Gio.Settings.prototype.get_boolean;
        settings.get_boolean = key => key === 'lite-mode'
            ? real.call(settings, key) || this._active
            : real.call(settings, key);
        this._restore = () => delete settings.get_boolean;

        settings.connectObject('changed::battery-lite', () => this._sync(), this);
        this._watch(UPOWER, proxy => {
            this._onBattery = proxy.get_cached_property('OnBattery')?.unpack() ?? false;
        });
        this._watchProfiles(0);
        this._sync();
    }

    get active() {
        return this._active;
    }

    _watch([name, path, iface], read, onFail = null) {
        Gio.DBusProxy.new_for_bus(Gio.BusType.SYSTEM, Gio.DBusProxyFlags.DO_NOT_AUTO_START, null,
            name, path, iface, null, (_o, res) => {
                let proxy;
                try {
                    proxy = Gio.DBusProxy.new_for_bus_finish(res);
                } catch {
                    onFail?.();
                    return;
                }
                if (this._destroyed)
                    return;
                if (!proxy.g_name_owner && onFail) {
                    onFail();
                    return;
                }
                this._proxies.push(proxy);
                const update = () => {
                    read(proxy);
                    this._sync();
                };
                proxy.connectObject('g-properties-changed', update, 'notify::g-name-owner', update, this);
                update();
            });
    }

    _watchProfiles(index) {
        if (index >= PROFILES.length)
            return;
        this._watch(PROFILES[index], proxy => {
            this._saver = proxy.get_cached_property('ActiveProfile')?.unpack() === 'power-saver';
        }, () => this._watchProfiles(index + 1));
    }

    _sync() {
        const mode = this._settings.get_string('battery-lite');
        const active = (mode === 'battery' && (this._onBattery || this._saver)) ||
            (mode === 'saver' && this._saver);
        if (active === this._active)
            return;
        const before = this._settings.get_boolean('lite-mode');
        this._active = active;
        if (this._settings.get_boolean('lite-mode') === before)
            return;
        this._settings.emit('changed::lite-mode', 'lite-mode');
    }

    destroy() {
        this._destroyed = true;
        for (const proxy of this._proxies)
            proxy.disconnectObject(this);
        this._proxies = [];
        this._settings.disconnectObject(this);
        const wasActive = this._active;
        this._active = false;
        this._restore();
        if (wasActive && !this._settings.get_boolean('lite-mode'))
            this._settings.emit('changed::lite-mode', 'lite-mode');
    }
}

