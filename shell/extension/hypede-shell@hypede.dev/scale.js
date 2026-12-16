// Масштаб экрана ноутбука при первом входе

import Gio from 'gi://Gio';
import GLib from 'gi://GLib';

const BUS = ['org.gnome.Mutter.DisplayConfig', '/org/gnome/Mutter/DisplayConfig', 'org.gnome.Mutter.DisplayConfig'];
// Сколько точек на дюйм приходится на 100 %
const BASE_DPI = 125;
const METHOD_PERSISTENT = 2;

function call(method, params, type) {
    const [name, path, iface] = BUS;
    return new Promise((resolve, reject) => {
        Gio.DBus.session.call(name, path, iface, method, params, type ? new GLib.VariantType(type) : null,
            Gio.DBusCallFlags.NONE, -1, null, (bus, res) => {
                try {
                    resolve(bus.call_finish(res));
                } catch (e) {
                    reject(e);
                }
            });
    });
}

// Нужный масштаб для режима
export function pickScale(dpi, supported) {
    const want = Math.max(1, dpi / BASE_DPI);
    return supported.reduce((best, s) => Math.abs(s - want) < Math.abs(best - want) ? s : best, 1);
}

export class FirstScale {
    constructor(settings) {
        this._settings = settings;
        if (!settings.get_boolean('scale-initialized'))
            this._run().catch(e => console.warn(`HypeDE: масштаб не выставлен: ${e.message}`));
    }

    async _run() {
        const reply = await call('GetCurrentState', null, '(ua((ssss)a(siiddada{sv})a{sv})a(iiduba(ssss)a{sv})a{sv})');
        if (this._destroyed)
            return;
        const [serial, monitors, logical, props] = reply.recursiveUnpack();
        if (monitors.length !== 1 || logical.length !== 1 || props['global-scale-required'])
            return;
        const [[connector], modes, info] = monitors[0];
        const builtin = info['is-builtin'] ?? /^(eDP|LVDS|DSI)/.test(connector);
        const mode = modes.find(m => m[6]['is-current']);
        const widthMm = info['width-mm'] ?? 0;
        if (!builtin || !mode || widthMm <= 0) {
            this._settings.set_boolean('scale-initialized', true);
            return;
        }
        const [modeId, width, , , , supported] = mode;
        const [x, y, scale, transform, primary] = logical[0];
        const target = pickScale(width / (widthMm / 25.4), supported);
        if (Math.abs(target - scale) > 0.01) {
            await call('ApplyMonitorsConfig', new GLib.Variant('(uua(iiduba(ssa{sv}))a{sv})', [
                serial, METHOD_PERSISTENT,
                [[x, y, target, transform, primary, [[connector, modeId, {}]]]], {},
            ]));
        }
        if (!this._destroyed)
            this._settings.set_boolean('scale-initialized', true);
    }

    destroy() {
        this._destroyed = true;
    }
}
