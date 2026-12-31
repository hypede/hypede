// «Стандартизация» значков

import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import St from 'gi://St';

const PROBE = 32;
const INSET = 0.16;
const SCALE = 0.7;

// Чтение картинки ждёт загрузчик изображений, поэтому ответы хранятся между сеансами
const CACHE = GLib.build_filenamev([GLib.get_user_cache_dir(), 'hypede', 'icon-plates.json']);
const MAX_SAVED = 1000;

const cache = new Map();
let saved = null, saveId = 0;
let theme = null, themeName = null;

function readSaved() {
    try {
        return new Map(Object.entries(JSON.parse(new TextDecoder().decode(GLib.file_get_contents(CACHE)[1]))));
    } catch {
        return new Map();
    }
}

function saveLater() {
    if (saveId)
        return;
    saveId = GLib.timeout_add_seconds(GLib.PRIORITY_LOW, 5, () => {
        saveId = 0;
        if (saved.size > MAX_SAVED)
            saved = new Map([...saved].slice(-MAX_SAVED));
        try {
            GLib.mkdir_with_parents(GLib.path_get_dirname(CACHE), 0o700);
            const data = new TextEncoder().encode(JSON.stringify(Object.fromEntries(saved)));
            Gio.File.new_for_path(CACHE).replace_contents_bytes_async(new GLib.Bytes(data), null, false,
                Gio.FileCreateFlags.PRIVATE, null, (file, res) => {
                    try {
                        file.replace_contents_finish(res);
                    } catch {}
                });
        } catch {}
        return GLib.SOURCE_REMOVE;
    });
}

// Ключ меняется вместе с файлом значка
function fileKey(path) {
    try {
        const info = Gio.File.new_for_path(path).query_info('time::modified,standard::size', Gio.FileQueryInfoFlags.NONE, null);
        return `${path}:${info.get_attribute_uint64('time::modified')}:${info.get_size()}`;
    } catch {
        return null;
    }
}

function looksSquare(pixbuf) {
    if (!pixbuf)
        return false;
    if (!pixbuf.has_alpha)
        return true;
    const pixels = pixbuf.get_pixels();
    const stride = pixbuf.rowstride, n = pixbuf.n_channels;
    const w = pixbuf.width, h = pixbuf.height;
    const near = Math.round(Math.min(w, h) * INSET);
    const points = [[near, near], [w - 1 - near, near], [near, h - 1 - near], [w - 1 - near, h - 1 - near]];
    return points.filter(([x, y]) => pixels[y * stride + x * n + 3] > 128).length >= 3;
}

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
        const info = theme.lookup_by_gicon(gicon, PROBE, St.IconLookupFlags.FORCE_SIZE);
        const path = info?.get_filename();
        const file = path ? fileKey(path) : null;
        saved ??= readSaved();
        if (file && saved.has(file)) {
            square = saved.get(file) === 1;
        } else {
            square = looksSquare(info?.load_icon());
            if (file) {
                saved.set(file, square ? 1 : 0);
                saveLater();
            }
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
