// Индикатор загрузки HypeDE

import Clutter from 'gi://Clutter';
import GObject from 'gi://GObject';
import St from 'gi://St';

const SHAPES = [[12, 0.055], [4, 0.22], [8, 0.09], [6, 0.13]];
// Цвета Google для светлого фона и их светлые тона для тёмного
const PALETTES = {
    light: [[11, 87, 208], [30, 142, 62], [249, 171, 0], [238, 103, 92]],
    dark: [[124, 172, 248], [109, 213, 140], [253, 214, 99], [242, 139, 130]],
};
const STEP = 900;
const TURN = 5000;
const POINTS = 96;

const mix = (a, b, f) => a + (b - a) * f;
const ease = x => x * x * (3 - 2 * x);

// Рисует фигуру в момент времени ms в квадрате size×size
export function drawShape(cr, size, ms, palette = 'light') {
    const colors = PALETTES[palette] ?? PALETTES.light;
    const phase = ms / STEP;
    const i = Math.floor(phase) % SHAPES.length;
    const j = (i + 1) % SHAPES.length;
    const f = ease(Math.min(1, Math.max(0, (phase % 1 - 0.33) / 0.67)));
    const [[n1, a1], [n2, a2]] = [SHAPES[i], SHAPES[j]];
    const turn = (ms / TURN) * 2 * Math.PI;
    const c = size / 2;

    for (let k = 0; k <= POINTS; k++) {
        const t = (k / POINTS) * 2 * Math.PI;
        const r = mix((1 + a1 * Math.cos(n1 * t)) / (1 + a1), (1 + a2 * Math.cos(n2 * t)) / (1 + a2), f) * c;
        const x = c + r * Math.sin(t + turn), y = c - r * Math.cos(t + turn);
        if (k === 0)
            cr.moveTo(x, y);
        else
            cr.lineTo(x, y);
    }
    const [r, g, b] = colors[i].map((v, n) => mix(v, colors[j][n], f) / 255);
    cr.setSourceRGB(r, g, b);
    cr.fill();
}

export const ShapeLoader = GObject.registerClass(
class ShapeLoader extends St.DrawingArea {
    _init({size = 48, palette = 'light', still = false, ...params} = {}) {
        super._init({width: size, height: size, ...params});
        this._palette = palette;
        this._timeline = new Clutter.Timeline({actor: this, duration: STEP * SHAPES.length * 25, repeat_count: -1});
        this._timeline.connect('new-frame', () => this.queue_repaint());
        if (!still)
            this.connect('notify::mapped', () => this.mapped ? this._timeline.start() : this._timeline.stop());
    }

    vfunc_repaint() {
        const cr = this.get_context();
        const [w, h] = this.get_surface_size();
        drawShape(cr, Math.min(w, h), this._timeline.get_elapsed_time(), this._palette);
        cr.$dispose();
    }

    vfunc_destroy() {
        this._timeline.stop();
        super.vfunc_destroy();
    }
});
