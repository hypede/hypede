// Окна AppImage на полке

import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Shell from 'gi://Shell';

const PREFIX = 'hypede-appimage-';
const requested = new Set();

// Путь к AppImage, из которого запущено окно, или null
export function appImagePath(win) {
    if (win._hypedeAppImage !== undefined)
        return win._hypedeAppImage;
    let path = null;
    const pid = win.get_pid();
    if (pid > 0) {
        try {
            const [, bytes] = GLib.file_get_contents(`/proc/${pid}/environ`);
            for (const pair of new TextDecoder().decode(bytes).split('\0')) {
                if (pair.startsWith('APPIMAGE=')) {
                    path = pair.slice('APPIMAGE='.length) || null;
                    break;
                }
            }
        } catch {}
    }
    win._hypedeAppImage = path;
    return path;
}

// Тот же id записи, что и в appimages.py
function entryId(path) {
    let real = path;
    try {
        real = GLib.canonicalize_filename(path, null);
        const file = Gio.File.new_for_path(real);
        const info = file.query_info('standard::is-symlink,standard::symlink-target',
            Gio.FileQueryInfoFlags.NOFOLLOW_SYMLINKS, null);
        if (info.get_is_symlink())
            real = GLib.canonicalize_filename(info.get_symlink_target(), file.get_parent().get_path());
    } catch {}
    return `${PREFIX}${GLib.compute_checksum_for_string(GLib.ChecksumType.SHA1, real, -1).slice(0, 12)}.desktop`;
}

// Запись программы для временного приложения окна AppImage
export function appImageEntry(app) {
    if (!app.is_window_backed())
        return null;
    const win = app.get_windows()[0];
    const path = win && appImagePath(win);
    if (!path)
        return null;
    const entry = Shell.AppSystem.get_default().lookup_app(entryId(path));
    const wmClass = win.get_wm_class() ?? '';
    const known = entry?.app_info?.get_startup_wm_class?.();
    if ((!entry || !known) && !requested.has(path)) {
        requested.add(path);
        const program = GLib.find_program_in_path('hypede-files');
        if (program) {
            try {
                Gio.Subprocess.new([program, '--integrate-appimage', path, '--wm-class', wmClass],
                    Gio.SubprocessFlags.STDOUT_SILENCE | Gio.SubprocessFlags.STDERR_SILENCE);
            } catch (e) {
                console.warn(`HypeDE: AppImage ${path}: ${e.message}`);
            }
        }
    }
    return entry;
}
