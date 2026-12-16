// Скруглённые углы и тень у окон, которые не рисуют их сами

import Clutter from 'gi://Clutter';
import Cogl from 'gi://Cogl';
import GLib from 'gi://GLib';
import GObject from 'gi://GObject';
import Meta from 'gi://Meta';
import St from 'gi://St';

import {explicitLite} from './battery.js';
import {SHADOW_MARGIN, shadowStyle} from './shadows.js';
import {isDesktopWindow} from './util.js';

// Координаты пикселя на актёре считаются не из одних текстурных координат
const DECLARATIONS = `
uniform vec2 hd_size;
uniform vec2 hd_origin;
uniform vec2 hd_span;
uniform float hd_scale;
uniform float hd_radius;
uniform float hd_glass;
`;

const POSITION = `
vec2 hd_p = hd_origin + cogl_tex_coord0_in.xy * hd_span;
vec2 hd_q = min(hd_p, hd_size - hd_p);
`;

// «Жидкое стекло»
const GLASS = `
if (hd_glass > 0.5) {
    vec2 hd_g = cogl_tex_coord0_in.xy;
    float hd_k = 1.0 - smoothstep(0.0, 22.0, min(hd_q.x, hd_q.y));
    vec4 hd_t = texture2D(cogl_sampler0, hd_g - (hd_g - 0.5) * hd_k * hd_k * 0.16);
    float hd_l = dot(hd_t.rgb, vec3(0.3, 0.59, 0.11));
    hd_t.rgb = clamp(mix(vec3(hd_l), hd_t.rgb, 1.45), 0.0, hd_t.a);
    hd_t.rgb += hd_t.a * hd_k * hd_k * (0.42 - 0.3 * clamp(hd_p.y / hd_size.y, 0.0, 1.0));
    cogl_color_out = hd_t * cogl_color_in.a;
}
`;

// Пиксель в углу за дугой радиуса становится прозрачным
const CODE = `
if (hd_q.x < hd_radius && hd_q.y < hd_radius) {
    float hd_d = length(vec2(hd_radius) - hd_q);
    cogl_color_out *= clamp((hd_radius - hd_d) * hd_scale + 0.5, 0.0, 1.0);
}
`;

// Где на актёре лежит снимок OffscreenEffect
function snapshotGeometry(actor, texture) {
    let x1, y1, width, height, baseX = 0, baseY = 0;
    const volume = actor.get_paint_volume();
    if (volume) {
        const origin = volume.get_origin();
        x1 = origin.x;
        y1 = origin.y;
        width = volume.get_width();
        height = volume.get_height();
    } else {
        const box = actor.get_allocation_box();
        x1 = baseX = box.x1;
        y1 = baseY = box.y1;
        width = box.get_width();
        height = box.get_height();
    }
    const spanX = Math.round(width) + 3;
    const spanY = Math.round(height) + 3;
    const left = Math.ceil(x1 + width + 0.75) - spanX;
    const top = Math.ceil(y1 + height + 0.75) - spanY;
    return {
        origin: [Math.trunc(left - baseX), Math.trunc(top - baseY)],
        span: [spanX, spanY],
        scale: texture ? texture.get_width() / spanX : 1,
    };
}

// Шейдер добавляется в конвейер, которым OffscreenEffect рисует снимок актёра
export const CornersEffect = GObject.registerClass(
class CornersEffect extends Clutter.OffscreenEffect {
    _init(radius, glass = false) {
        super._init();
        this._radius = radius;
        this._glass = glass;
        this._pipeline = null;
    }

    set radius(value) {
        this._radius = value;
        this.queue_repaint();
    }

    set glass(value) {
        this._glass = value;
        this.queue_repaint();
    }

    vfunc_paint_target(node, paintContext) {
        const pipeline = this.get_pipeline();
        if (pipeline && pipeline !== this._pipeline) {
            pipeline.add_snippet(Cogl.Snippet.new(Cogl.SnippetHook.FRAGMENT, DECLARATIONS, POSITION + GLASS + CODE));
            this._pipeline = pipeline;
            this._sizeLocation = pipeline.get_uniform_location('hd_size');
            this._originLocation = pipeline.get_uniform_location('hd_origin');
            this._spanLocation = pipeline.get_uniform_location('hd_span');
            this._scaleLocation = pipeline.get_uniform_location('hd_scale');
            this._radiusLocation = pipeline.get_uniform_location('hd_radius');
            this._glassLocation = pipeline.get_uniform_location('hd_glass');
        }
        if (this._pipeline) {
            const actor = this.get_actor();
            const {origin, span, scale} = snapshotGeometry(actor, this.get_texture());
            this._pipeline.set_uniform_float(this._sizeLocation, 2, 1, [actor.width, actor.height]);
            this._pipeline.set_uniform_float(this._originLocation, 2, 1, origin);
            this._pipeline.set_uniform_float(this._spanLocation, 2, 1, span);
            this._pipeline.set_uniform_1f(this._scaleLocation, scale);
            const radius = Math.min(this._radius, actor.width / 2, actor.height / 2);
            this._pipeline.set_uniform_1f(this._radiusLocation, radius);
            this._pipeline.set_uniform_1f(this._glassLocation, this._glass ? 1 : 0);
        }
        super.vfunc_paint_target(node, paintContext);
    }
});

const WindowShadow = GObject.registerClass(
class WindowShadow extends St.Widget {
    _init() {
        super._init({style_class: 'hypede-window-shadow'});
        this._radius = -1;
        this._focused = false;
        this._square = false;
    }

    update(radius, focused, square) {
        if (radius === this._radius && focused === this._focused && square === this._square)
            return;
        this._radius = radius;
        this._focused = focused;
        this._square = square;
        const k = focused ? 1 : 0.5;
        this.style = square ? null : shadowStyle(radius, [[3, 1, 0.3 * k], [10, 4, 0.16 * k]]);
    }
});

// Окно без собственной тени и скруглений
function needsCorners(window) {
    if (isDesktopWindow(window))
        return false;
    const type = window.get_window_type();
    if (type !== Meta.WindowType.NORMAL && type !== Meta.WindowType.DIALOG &&
        type !== Meta.WindowType.MODAL_DIALOG)
        return false;
    // Steam и игры идут через XWayland: лишний проход по каждому кадру даёт рывки
    if (window.get_client_type() === Meta.WindowClientType.X11)
        return false;
    const buffer = window.get_buffer_rect();
    const frame = window.get_frame_rect();
    return buffer.width === frame.width && buffer.height === frame.height;
}

// Окно во весь экран или у края
function isSquare(window) {
    return window.fullscreen || window.maximized_horizontally ||
        window.maximized_vertically || window.minimized;
}

class RoundedWindow {
    constructor(actor, manager) {
        this._actor = actor;
        this._window = actor.meta_window;
        this._manager = manager;

        this._shadow = new WindowShadow();
        const group = actor.get_parent();
        group.insert_child_below(this._shadow, actor);
        const m = SHADOW_MARGIN * St.ThemeContext.get_for_stage(global.stage).scale_factor;
        for (const [coordinate, offset] of [[Clutter.BindCoordinate.X, -m],
            [Clutter.BindCoordinate.Y, -m], [Clutter.BindCoordinate.WIDTH, 2 * m],
            [Clutter.BindCoordinate.HEIGHT, 2 * m]]) {
            this._shadow.add_constraint(new Clutter.BindConstraint({
                source: actor, coordinate, offset,
            }));
        }
        for (const prop of ['opacity', 'visible', 'scale-x', 'scale-y',
            'translation-x', 'translation-y']) {
            actor.bind_property(prop, this._shadow, prop,
                GObject.BindingFlags.SYNC_CREATE);
        }
        const syncPivot = () => {
            const pivot = actor.pivot_point;
            const w = actor.width, h = actor.height;
            this._shadow.set_pivot_point(
                (pivot.x * w + m) / (w + 2 * m), (pivot.y * h + m) / (h + 2 * m));
        };
        actor.connectObject('notify::pivot-point', syncPivot, 'notify::size', syncPivot, this);
        syncPivot();

        this._window.connectObject(
            'notify::maximized-horizontally', () => this.sync(),
            'notify::maximized-vertically', () => this.sync(),
            'notify::fullscreen', () => this.sync(),
            'notify::appears-focused', () => this._syncFocus(),
            this);
        actor.connectObject('destroy', () => manager.forget(actor), this);
        this.sync();
    }

    sync() {
        const round = !isSquare(this._window);
        const radius = this._manager.radius;
        let effect = this._actor.get_effect('hypede-corners');
        if (round && !effect) {
            effect = new CornersEffect(radius);
            this._actor.add_effect_with_name('hypede-corners', effect);
        } else if (!round && effect) {
            this._actor.remove_effect(effect);
        } else if (effect) {
            effect.radius = radius;
        }
        this._square = !round;
        this._syncFocus();
    }

    _syncFocus() {
        this._shadow.update(this._manager.radius, this._window.appears_focused, this._square);
    }

    restack() {
        const group = this._actor.get_parent();
        if (group && this._shadow.get_parent() === group)
            group.set_child_below_sibling(this._shadow, this._actor);
    }

    destroy() {
        this._window.disconnectObject(this);
        this._actor.disconnectObject(this);
        const effect = this._actor.get_effect('hypede-corners');
        if (effect)
            this._actor.remove_effect(effect);
        this._shadow.destroy();
    }
}

export class WindowCorners {
    constructor(settings) {
        this._settings = settings;
        this._windows = new Map();

        this._settings.connectObject(
            'changed::window-corners', () => this._reset(),
            'changed::lite-mode', () => this._reset(),
            'changed::window-corner-radius', () => this._syncAll(),
            this);
        global.display.connectObject(
            'window-created', (display, window) => this._watch(window),
            'restacked', () => this._restack(),
            this);
        this._reset();
    }

    get radius() {
        return this._settings.get_int('window-corner-radius');
    }

    _reset() {
        for (const rounded of this._windows.values())
            rounded.destroy();
        this._windows.clear();
        if (!this._settings.get_boolean('window-corners') || explicitLite(this._settings))
            return;
        for (const actor of global.get_window_actors())
            this._track(actor);
    }

    // Размеры буфера и рамки известны только после первой отрисовки
    _watch(window) {
        const actor = window.get_compositor_private();
        if (!actor)
            return;
        actor.connectObject('first-frame', () => {
            actor.disconnectObject(this);
            this._track(actor);
        }, this);
    }

    _track(actor) {
        const window = actor.meta_window;
        if (!this._settings.get_boolean('window-corners') || explicitLite(this._settings) || !window ||
            this._windows.has(actor) || !needsCorners(window))
            return;
        this._windows.set(actor, new RoundedWindow(actor, this));
    }

    forget(actor) {
        this._windows.get(actor)?.destroy();
        this._windows.delete(actor);
    }

    _syncAll() {
        for (const rounded of this._windows.values())
            rounded.sync();
    }

    _restack() {
        for (const rounded of this._windows.values())
            rounded.restack();
    }

    destroy() {
        this._settings.disconnectObject(this);
        global.display.disconnectObject(this);
        for (const actor of global.get_window_actors())
            actor.disconnectObject(this);
        for (const rounded of this._windows.values())
            rounded.destroy();
        this._windows.clear();
    }
}
