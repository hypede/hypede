// «Стандартизация» значков

import Clutter from 'gi://Clutter';
import St from 'gi://St';

const PROBE = 32;
const INSET = 0.16;
const SCALE = 0.7;

const cache = new Map();
let theme = null, themeName = null;

function isSquare(gicon) {
    const key = gicon?.to_string?.();
    if (!key)
        return false;
    const name = St.Settings.get().gtk_icon_theme;
    if (name !== themeName) {
        cache.clear();
        theme = null;
        themeName = name;
    }
    if (cache.has(key))
        return cache.get(key);
    let square = false;
    try {
        theme ??= new St.IconTheme();
        const pixbuf = theme.lookup_by_gicon(gicon, PROBE, St.IconLookupFlags.FORCE_SIZE)?.load_icon();
        if (pixbuf && !pixbuf.has_alpha) {
            square = true;
        } else if (pixbuf) {
            const pixels = pixbuf.get_pixels();
            const stride = pixbuf.rowstride, n = pixbuf.n_channels;
            const w = pixbuf.width, h = pixbuf.height;
            const near = Math.round(Math.min(w, h) * INSET);
            const points = [[near, near], [w - 1 - near, near], [near, h - 1 - near], [w - 1 - near, h - 1 - near]];
            square = points.filter(([x, y]) => pixels[y * stride + x * n + 3] > 128).length >= 3;
        }
    } catch {}
    cache.set(key, square);
    return square;
}

// Значок программы размером size
export function appIcon(app, size) {
    if (!isSquare(app.get_icon()))
        return app.create_icon_texture(size);
    const icon = app.create_icon_texture(Math.round(size * SCALE));
    icon.x_align = icon.y_align = Clutter.ActorAlign.CENTER;
    return new St.Bin({
        style_class: 'hypede-icon-plate',
        width: size,
        height: size,
        x_align: Clutter.ActorAlign.CENTER,
        y_align: Clutter.ActorAlign.CENTER,
        child: icon,
    });
}
