// Адаптивные обои

import Clutter from 'gi://Clutter';
import Cogl from 'gi://Cogl';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Soup from 'gi://Soup?version=3.0';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';

const UPDATE_SECONDS = 5 * 60;
const WEATHER_SECONDS = 30 * 60;
const FADE_MS = 3000;

// Высота солнца над горизонтом в градусах
export function sunElevation(date, lat, lon) {
    const rad = Math.PI / 180;
    const start = Date.UTC(date.getUTCFullYear(), 0, 0);
    const day = (date.getTime() - start) / 86400000;
    const hours = date.getUTCHours() + date.getUTCMinutes() / 60;
    const gamma = 2 * Math.PI / 365 * (day - 1 + (hours - 12) / 24);
    const decl = 0.006918 - 0.399912 * Math.cos(gamma) + 0.070257 * Math.sin(gamma) -
        0.006758 * Math.cos(2 * gamma) + 0.000907 * Math.sin(2 * gamma) -
        0.002697 * Math.cos(3 * gamma) + 0.00148 * Math.sin(3 * gamma);
    const eqTime = 229.18 * (0.000075 + 0.001868 * Math.cos(gamma) - 0.032077 * Math.sin(gamma) -
        0.014615 * Math.cos(2 * gamma) - 0.040849 * Math.sin(2 * gamma));
    const solarMinutes = hours * 60 + eqTime + 4 * lon;
    const hourAngle = (solarMinutes / 4 - 180) * rad;
    const cosZenith = Math.sin(lat * rad) * Math.sin(decl) + Math.cos(lat * rad) * Math.cos(decl) * Math.cos(hourAngle);
    return 90 - Math.acos(Math.max(-1, Math.min(1, cosZenith))) / rad;
}

// Оттенок по высоте солнца
export function skyTint(elevation) {
    if (elevation < -8)
        return [0.04, 0.07, 0.22, 0.34];
    if (elevation < -2)
        return [0.30, 0.16, 0.38, 0.24];
    if (elevation < 4)
        return [1.00, 0.45, 0.22, 0.18];
    if (elevation < 12)
        return [1.00, 0.72, 0.38, 0.09];
    return [1, 1, 1, 0];
}

// Погода по коду WMO
export function weatherTint(code) {
    if (code === undefined || code === null)
        return null;
    if ([71, 73, 75, 77, 85, 86].includes(code))
        return [0.92, 0.95, 1.0, 0.16];
    if (code >= 51 && code <= 99)
        return [0.36, 0.42, 0.50, 0.16];
    if (code === 3 || code === 45 || code === 48)
        return [0.55, 0.58, 0.62, 0.10];
    return null;
}

function blend(a, b) {
    if (!b)
        return a;
    const alpha = a[3] + b[3] * (1 - a[3]);
    if (alpha <= 0)
        return [1, 1, 1, 0];
    const mix = i => (a[i] * a[3] + b[i] * b[3] * (1 - a[3])) / alpha;
    return [mix(0), mix(1), mix(2), alpha];
}

export class AdaptiveWallpaper {
    constructor(settings) {
        this._settings = settings;
        this._weatherSettings = new Gio.Settings({schema_id: 'dev.hypede.weather'});
        this._interface = new Gio.Settings({schema_id: 'org.gnome.desktop.interface'});
        this._actors = [];
        this._code = null;
        this._settings.connectObject(
            'changed::wallpaper-adaptive', () => this._sync(),
            'changed::adaptive-dark-style', () => this._update(),
            this);
        this._weatherSettings.connectObject('changed', () => this._fetchWeather(), this);
        Main.layoutManager.connectObject('monitors-changed', () => this._sync(), this);
        this._sync();
    }

    get _enabled() {
        return this._settings.get_boolean('wallpaper-adaptive') || this._settings.get_boolean('adaptive-dark-style');
    }

    _place() {
        const texts = this._weatherSettings.get_strv('places');
        const index = Math.min(Math.max(this._weatherSettings.get_int('current'), 0), texts.length - 1);
        try {
            const place = JSON.parse(texts[index]);
            if (Number.isFinite(place.lat) && Number.isFinite(place.lon))
                return place;
        } catch {}
        const offset = GLib.DateTime.new_now_local().get_utc_offset() / 3.6e9;
        return {lat: 50, lon: offset * 15};
    }

    _destroyActors() {
        Main.layoutManager._backgroundGroup.disconnectObject(this);
        for (const actor of this._actors)
            actor.destroy();
        this._actors = [];
    }

    _sync() {
        this._destroyActors();
        if (this._timer) {
            GLib.source_remove(this._timer);
            this._timer = 0;
        }
        if (this._weatherTimer) {
            GLib.source_remove(this._weatherTimer);
            this._weatherTimer = 0;
        }
        if (!this._enabled)
            return;
        if (this._settings.get_boolean('wallpaper-adaptive')) {
            const group = Main.layoutManager._backgroundGroup;
            for (const monitor of Main.layoutManager.monitors) {
                const actor = new Clutter.Actor({
                    x: monitor.x, y: monitor.y, width: monitor.width, height: monitor.height,
                    reactive: false, opacity: 0,
                });
                group.add_child(actor);
                this._actors.push(actor);
            }
            group.connectObject('child-added', (_g, child) => {
                if (!this._actors.includes(child))
                    this._raise();
            }, this);
            GLib.idle_add(GLib.PRIORITY_DEFAULT, () => {
                this._raise();
                return GLib.SOURCE_REMOVE;
            });
        }
        this._timer = GLib.timeout_add_seconds(GLib.PRIORITY_LOW, UPDATE_SECONDS, () => {
            this._update();
            return GLib.SOURCE_CONTINUE;
        });
        this._weatherTimer = GLib.timeout_add_seconds(GLib.PRIORITY_LOW, WEATHER_SECONDS, () => {
            this._fetchWeather();
            return GLib.SOURCE_CONTINUE;
        });
        this._fetchWeather();
        this._update();
    }

    _raise() {
        const group = Main.layoutManager._backgroundGroup;
        for (const actor of this._actors)
            group.set_child_above_sibling(actor, null);
    }

    _fetchWeather() {
        const place = this._place();
        if (!this._enabled || !this._weatherSettings.get_strv('places').length) {
            this._code = null;
            this._update();
            return;
        }
        this._session ??= new Soup.Session({timeout: 20});
        const message = Soup.Message.new('GET', 'https://api.open-meteo.com/v1/forecast' +
            `?latitude=${place.lat}&longitude=${place.lon}&current=weather_code`);
        this._session.send_and_read_async(message, GLib.PRIORITY_LOW, null, (session, result) => {
            try {
                const bytes = session.send_and_read_finish(result);
                this._code = JSON.parse(new TextDecoder().decode(bytes.get_data())).current.weather_code;
            } catch {
                this._code = null;
            }
            this._update();
        });
    }

    _update() {
        if (!this._enabled)
            return;
        const place = this._place();
        const elevation = sunElevation(new Date(), place.lat, place.lon);
        const [r, g, b, a] = blend(skyTint(elevation), weatherTint(this._code));
        for (const actor of this._actors) {
            actor.background_color = new Cogl.Color({red: Math.round(r * 255), green: Math.round(g * 255),
                blue: Math.round(b * 255), alpha: 255});
            actor.ease({opacity: Math.round(a * 255), duration: FADE_MS, mode: Clutter.AnimationMode.EASE_IN_OUT_QUAD});
        }
        if (this._settings.get_boolean('adaptive-dark-style')) {
            const night = elevation < -2;
            if (night !== this._wasNight) {
                this._interface.set_string('color-scheme', night ? 'prefer-dark' : 'default');
                this._wasNight = night;
            }
        } else {
            this._wasNight = undefined;
        }
    }

    destroy() {
        this._destroyActors();
        if (this._timer)
            GLib.source_remove(this._timer);
        if (this._weatherTimer)
            GLib.source_remove(this._weatherTimer);
        this._session?.abort();
        this._settings.disconnectObject(this);
        this._weatherSettings.disconnectObject(this);
        Main.layoutManager.disconnectObject(this);
    }
}
