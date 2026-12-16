// Снег в декабре

import Clutter from 'gi://Clutter';
import Cairo from 'cairo';
import GLib from 'gi://GLib';
import Meta from 'gi://Meta';
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';

import {isDesktopWindow} from './util.js';

const STEP = 3;
const MAX_H = 22;
const OVER = 7;
const REPOSE = 0.7;
const MELT_TIME = 50;
const DIG_RADIUS = 26;
const GRAVITY = 900;
const MAX_CHUNKS = 90;
const LANDABLE = [Meta.WindowType.NORMAL, Meta.WindowType.DIALOG, Meta.WindowType.MODAL_DIALOG];

const rand = (a, b) => a + Math.random() * (b - a);

function dot(size, alpha) {
    return new St.Widget({
        width: size, height: size, opacity: Math.round(alpha * 255),
        style: `background-color: white; border-radius: ${size / 2}px; box-shadow: 0 0 4px rgba(255, 255, 255, 0.7);`,
    });
}

// Сугроб над линией y шириной width
class Drift {
    constructor(parent, above = null) {
        this.h = new Float32Array(0);
        this.seed = rand(0, 100);
        this.area = new St.DrawingArea({reactive: false});
        this.area.connect('repaint', a => this._draw(a));
        if (above)
            parent.insert_child_above(this.area, above);
        else
            parent.add_child(this.area);
    }

    place(x, y, width) {
        const cols = Math.max(2, Math.ceil(width / STEP) + 1);
        if (cols !== this.h.length) {
            const old = this.h;
            this.h = new Float32Array(cols);
            this.h.set(old.subarray(0, Math.min(cols, old.length)));
        }
        [this.x, this.y, this.width] = [x, y, width];
        this.area.set_position(Math.round(x - OVER), Math.round(y - MAX_H - 2));
        this.area.set_size(Math.round(width + 2 * OVER), MAX_H + 10);
    }

    _col(x) {
        return Math.round((x - this.x) / STEP);
    }

    heightAt(x) {
        return this.h[this._col(x)] ?? 0;
    }

    // Снег осыпается вокруг столбика i, пока склон не станет пологим
    _settle(i) {
        const h = this.h, a = Math.max(0, i - 24), b = Math.min(h.length - 1, i + 24);
        for (let pass = 0; pass < 8; pass++) {
            for (let k = a; k < b; k++) {
                const d = h[k] - h[k + 1];
                if (Math.abs(d) > REPOSE) {
                    const m = (d - Math.sign(d) * REPOSE) / 2;
                    h[k] -= m;
                    h[k + 1] += m;
                }
            }
        }
        this.area.queue_repaint();
    }

    add(x, amount) {
        const i = Math.min(this.h.length - 1, Math.max(0, this._col(x)));
        this.h[i] = Math.min(MAX_H, this.h[i] + amount);
        this._settle(i);
    }

    // Выбить ямку
    dig(x, radius) {
        let taken = 0;
        for (let i = Math.max(0, this._col(x - radius)); i <= Math.min(this.h.length - 1, this._col(x + radius)); i++) {
            const k = 1 - Math.abs(this.x + i * STEP - x) / radius;
            const t = this.h[i] * Math.max(0, k) * 0.9;
            this.h[i] -= t;
            taken += t;
        }
        if (taken > 0.05)
            this.area.queue_repaint();
        return taken;
    }

    melt(dt) {
        const k = Math.exp(-dt / MELT_TIME);
        let any = false;
        for (let i = 0; i < this.h.length; i++) {
            this.h[i] = this.h[i] > 0.05 ? this.h[i] * k : 0;
            any ||= this.h[i] > 0;
        }
        return any;
    }

    total() {
        return this.h.reduce((s, v) => s + v, 0);
    }

    // Волнистая шапка
    _draw(area) {
        const cr = area.get_context();
        const [w, ah] = area.get_surface_size();
        const base = ah - 6, h = this.h, n = h.length;
        if (h.every(v => v < 0.15)) {
            cr.$dispose();
            return;
        }
        let sm = h;
        sm = sm.map((_v, i) => { let a = 0, c = 0; for (let k = i - 3; k <= i + 3; k++) if (k >= 0 && k < n) { a += sm[k]; c++; } return a / c; });
        const wave = i => 1 + 0.12 * Math.sin(i * 0.21 + this.seed) + 0.06 * Math.sin(i * 0.57 + this.seed * 2);
        const px = i => OVER + i * STEP, py = i => base - Math.min(MAX_H, sm[i] * wave(i));
        cr.moveTo(1, base + 5);
        cr.curveTo(0, base - sm[0] * 0.7, OVER * 0.3, py(0), px(0), py(0));
        for (let i = 0; i < n - 1; i++)
            cr.curveTo(px(i) + STEP / 2, py(i), px(i + 1) - STEP / 2, py(i + 1), px(i + 1), py(i + 1));
        cr.curveTo(w - OVER * 0.3, py(n - 1), w, base - sm[n - 1] * 0.7, w - 1, base + 5);
        cr.curveTo(w - OVER, base + 3, OVER, base + 3, 1, base + 5);
        cr.closePath();
        const g = new Cairo.LinearGradient(0, base - MAX_H, 0, base + 5);
        g.addColorStopRGBA(0, 1, 1, 1, 0.98);
        g.addColorStopRGBA(0.75, 0.93, 0.95, 0.99, 0.97);
        g.addColorStopRGBA(1, 0.74, 0.8, 0.9, 0.95);
        cr.setSource(g);
        cr.fillPreserve();
        cr.setSourceRGBA(0.55, 0.62, 0.75, 0.35);
        cr.setLineWidth(1);
        cr.stroke();
        cr.$dispose();
    }

    destroy() {
        this.area.destroy();
    }
}

export class Snow {
    constructor(settings) {
        this._settings = settings;
        this._flakes = [];
        this._chunks = [];
        this._drifts = new Map();
        this._floors = [];
        this._layer = null;
        settings.connectObject('changed::snow', () => this._sync(),
            'changed::snow-amount', () => this._sync(),
            'changed::lite-mode', () => this._sync(), this);
        this._monthId = GLib.timeout_add_seconds(GLib.PRIORITY_LOW, 3600, () => {
            this._sync();
            return GLib.SOURCE_CONTINUE;
        });
        this._sync();
    }

    _wanted() {
        const mode = this._settings.get_string('snow');
        if (mode === 'never' || (this._settings.get_boolean('lite-mode') && mode !== 'always'))
            return 0;
        if (mode === 'december' && new Date().getMonth() !== 11)
            return 0;
        return this._settings.get_int('snow-amount');
    }

    _sync() {
        const count = this._wanted();
        if (count === this._flakes.length)
            return;
        this._stop();
        if (!count)
            return;
        this._layer = new Clutter.Actor({name: 'hypede-snow', reactive: false});
        Main.layoutManager.uiGroup.insert_child_above(this._layer, global.window_group);
        for (let i = 0; i < count; i++) {
            const size = Math.round(rand(2, 6));
            const f = {size, actor: dot(size, rand(0.55, 0.95)), phase: rand(0, 7)};
            this._layer.add_child(f.actor);
            this._respawn(f, true);
            this._flakes.push(f);
        }
        this._placeFloors();
        Main.layoutManager.connectObject('monitors-changed', () => this._placeFloors(), this);
        Main.overview.connectObject('showing', () => this._syncVisible(), 'hidden', () => this._syncVisible(), this);
        Main.sessionMode.connectObject('updated', () => this._syncVisible(), this);
        global.display.connectObject('restacked', () => this._restack(), this);
        this._timeline = new Clutter.Timeline({actor: this._layer, duration: 1000, repeat_count: -1});
        this._timeline.connect('new-frame', () => this._step());
        this._syncVisible();
    }

    // Снежинка заново над экраном
    _respawn(f, first = false) {
        f.x = rand(0, global.stage.width);
        f.y = first ? rand(-global.stage.height, 0) : rand(-40, -8);
        f.vy = 22 + f.size * 10;
    }

    _placeFloors() {
        this._floors.forEach(d => d.destroy());
        this._floors = Main.layoutManager.monitors.map((m, i) => {
            const area = Main.layoutManager.getWorkAreaForMonitor(i);
            const d = new Drift(this._layer);
            d.place(m.x, area.y + area.height, m.width);
            return d;
        });
    }

    // Под обзором и на экране блокировки снег не идёт и не тратит кадры
    _syncVisible() {
        const on = !Main.overview.visible && !Main.sessionMode.isLocked;
        this._layer.visible = on;
        this._last = GLib.get_monotonic_time();
        if (on)
            this._timeline.start();
        else
            this._timeline.stop();
    }

    _restack() {
        for (const [win, d] of this._drifts) {
            const actor = win.get_compositor_private();
            if (actor && d.area.get_parent() === actor.get_parent())
                actor.get_parent().set_child_above_sibling(d.area, actor);
        }
    }

    // Окна сверху вниз по стопке
    _windows() {
        const wins = global.get_window_actors().map(a => a.meta_window).filter(w =>
            LANDABLE.includes(w.get_window_type()) && !isDesktopWindow(w) && !w.minimized &&
            !w.fullscreen && w.showing_on_its_workspace());
        return global.display.sort_windows_by_stacking(wins).reverse()
            .map(win => ({win, rect: win.get_frame_rect()}));
    }

    _drift(win, rect) {
        let d = this._drifts.get(win);
        if (!d) {
            const actor = win.get_compositor_private();
            d = new Drift(actor.get_parent(), actor);
            d.place(rect.x, rect.y, rect.width);
            this._drifts.set(win, d);
        }
        return d;
    }

    // Куда упадёт снежинка
    _land(f, prevY, wins) {
        for (const {win, rect: r} of wins) {
            if (f.x < r.x || f.x > r.x + r.width)
                continue;
            const top = r.y - (this._drifts.get(win)?.heightAt(f.x) ?? 0);
            if (prevY > top && prevY < r.y + r.height)
                return false;
            if (prevY <= top && f.y >= top) {
                this._drift(win, r).add(f.x, f.size * 1.4);
                return true;
            }
        }
        return false;
    }

    _floorAt(x) {
        return this._floors.find(d => x >= d.x && x < d.x + d.width) ?? this._floors[0];
    }

    // Комочек снега
    _chunk(x, y, vx, vy) {
        if (this._chunks.length >= MAX_CHUNKS)
            return;
        const size = Math.round(rand(3, 6));
        const c = {size, x, y, vx, vy, actor: dot(size, 0.95)};
        this._layer.add_child(c.actor);
        this._chunks.push(c);
    }

    // Окно сдвинули, свернули или закрыли
    _collapse(d) {
        const n = Math.min(40, Math.round(d.total() / 4));
        for (let k = 0; k < n; k++) {
            const x = d.x + rand(0, d.width);
            this._chunk(x, d.y - d.heightAt(x) * Math.random(), rand(-40, 40), rand(-30, 20));
        }
        d.destroy();
    }

    _step() {
        const now = GLib.get_monotonic_time();
        const dt = Math.min(0.05, (now - this._last) / 1e6);
        this._last = now;
        const t = now / 1e6;
        const wins = this._windows();
        const rects = new Map(wins.map(w => [w.win, w.rect]));
        const [px, py] = global.get_pointer();

        for (const [win, d] of this._drifts) {
            const r = rects.get(win);
            if (!r || r.x !== d.x || r.y !== d.y || r.width !== d.width) {
                this._drifts.delete(win);
                this._collapse(d);
            } else if (px > d.x - OVER && px < d.x + d.width + OVER && py > d.y - d.heightAt(px) - 10 && py < d.y + 6) {
                const taken = d.dig(px, DIG_RADIUS);
                for (let k = 0; k < Math.min(8, Math.round(taken / 3)); k++)
                    this._chunk(px + rand(-DIG_RADIUS, DIG_RADIUS) / 2, d.y - 4, rand(-220, 220), rand(-280, -120));
            }
        }
        for (const d of this._floors) {
            if (d.melt(dt))
                d.area.queue_repaint();
        }

        for (const f of this._flakes) {
            const prevY = f.y;
            f.x += (Math.sin(t * 0.9 + f.phase) * 16 + 8) * dt;
            f.y += f.vy * dt;
            const floor = this._floorAt(f.x);
            if (this._land(f, prevY, wins)) {
                this._respawn(f);
            } else if (f.y >= floor.y - floor.heightAt(f.x)) {
                floor.add(f.x, f.size * 1.4);
                this._respawn(f);
            } else if (f.x > global.stage.width + 10) {
                f.x -= global.stage.width + 20;
            }
            f.actor.set_position(Math.round(f.x - f.size / 2), Math.round(f.y - f.size / 2));
        }

        this._chunks = this._chunks.filter(c => {
            c.vy = Math.min(c.vy + GRAVITY * dt, 800);
            c.vx *= 1 - 1.5 * dt;
            c.x += c.vx * dt;
            c.y += c.vy * dt;
            const floor = this._floorAt(c.x);
            if (c.y >= floor.y - floor.heightAt(c.x) || c.x < -20 || c.x > global.stage.width + 20) {
                floor.add(c.x, c.size * 1.2);
                c.actor.destroy();
                return false;
            }
            c.actor.set_position(Math.round(c.x - c.size / 2), Math.round(c.y - c.size / 2));
            return true;
        });
    }

    _stop() {
        for (const obj of [Main.layoutManager, Main.overview, Main.sessionMode, global.display])
            obj.disconnectObject(this);
        this._timeline?.stop();
        this._timeline = null;
        for (const d of this._drifts.values())
            d.destroy();
        this._drifts.clear();
        this._layer?.destroy();
        this._layer = null;
        this._flakes = [];
        this._chunks = [];
        this._floors = [];
    }

    destroy() {
        GLib.source_remove(this._monthId);
        this._settings.disconnectObject(this);
        this._stop();
    }
}
