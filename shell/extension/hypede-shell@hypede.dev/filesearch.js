// Поиск файлов для лаунчера

import Gio from 'gi://Gio';
import GLib from 'gi://GLib';

Gio._promisify(Gio.File.prototype, 'enumerate_children_async');
Gio._promisify(Gio.FileEnumerator.prototype, 'next_files_async');
Gio._promisify(Gio.FileEnumerator.prototype, 'close_async');
Gio._promisify(Gio.File.prototype, 'load_contents_async');
Gio._promisify(Gio.File.prototype, 'replace_contents_async');

const MAX_ENTRIES = 80000;
const MAX_DEPTH = 10;
const BATCH = 200;
const REFRESH_AFTER = 5 * 60 * 1000 * 1000;
// Кэш индекса на диске
const CACHE = GLib.build_filenamev([GLib.get_user_cache_dir(), 'hypede', 'file-index.json']);
const SKIP_DIRS = new Set([
    'node_modules', '__pycache__', 'target', 'build', 'dist', 'venv', 'env',
    'site-packages', 'CMakeFiles', 'snap', 'Steam', 'steamapps',
]);

export function normalize(text) {
    return text.toLocaleLowerCase().normalize('NFKD').replace(/[̀-ͯ]/g, '');
}

// Индекс хранится компактно
class Packed {
    constructor(names = [], paths = [], dirs = []) {
        this.count = names.length;
        this.names = `\n${names.join('\n')}\n`;
        this.paths = paths.join('\n');
        this.nameStarts = new Int32Array(this.count + 1);
        this.pathStarts = new Int32Array(this.count + 1);
        this.dirs = Uint8Array.from(dirs);
        let n = 1, q = 0;
        for (let i = 0; i < this.count; i++) {
            this.nameStarts[i] = n;
            this.pathStarts[i] = q;
            n += names[i].length + 1;
            q += paths[i].length + 1;
        }
        this.nameStarts[this.count] = n;
        this.pathStarts[this.count] = q;
    }

    // Номер записи, в имени которой лежит позиция pos
    entryAt(pos) {
        let lo = 0, hi = this.count - 1;
        while (lo < hi) {
            const mid = (lo + hi + 1) >> 1;
            if (this.nameStarts[mid] <= pos)
                lo = mid;
            else
                hi = mid - 1;
        }
        return lo;
    }

    path(i) {
        return this.paths.slice(this.pathStarts[i], this.pathStarts[i + 1] - 1);
    }
}

const WORD_BREAK = new Set([' ', '\t', '.', '_', '-', '(', '[']);

class FileIndex {
    constructor() {
        this._packed = new Packed();
        this._builtAt = 0;
        this._building = null;
        this._cancellable = null;
        this._loadCache();
    }

    async _loadCache() {
        try {
            const [bytes] = await Gio.File.new_for_path(CACHE).load_contents_async(null);
            const {names, paths, dirs} = JSON.parse(new TextDecoder().decode(bytes));
            if (!this._builtAt && names.length > 2)
                this._cached = this._packed = new Packed(names.slice(1, -1).split('\n'), paths.split('\n'), [...dirs].map(Number));
        } catch {}
    }

    _saveCache() {
        const {names, paths, dirs} = this._packed;
        GLib.mkdir_with_parents(GLib.path_get_dirname(CACHE), 0o700);
        const data = new TextEncoder().encode(JSON.stringify({names, paths, dirs: dirs.join('')}));
        Gio.File.new_for_path(CACHE).replace_contents_async(data, null, false, Gio.FileCreateFlags.PRIVATE, null).catch(() => {});
    }

    // Обновить индекс
    refresh() {
        if (this._building)
            return;
        if (this._builtAt && GLib.get_monotonic_time() - this._builtAt < REFRESH_AFTER)
            return;
        this._building = this._build().catch(e => {
            if (!e.matches?.(Gio.IOErrorEnum, Gio.IOErrorEnum.CANCELLED))
                logError(e, 'HypeDE: не удалось составить список файлов');
        }).finally(() => {
            this._building = null;
        });
    }

    async _build() {
        this._cancellable = new Gio.Cancellable();
        const cancellable = this._cancellable;
        const home = GLib.get_home_dir();
        const acc = {names: [], paths: [], dirs: []};
        let level = [Gio.File.new_for_path(home)];
        for (let depth = 0; depth < MAX_DEPTH && level.length > 0; depth++) {
            const next = [];
            for (const dir of level) {
                if (acc.names.length >= MAX_ENTRIES)
                    break;
                // eslint-disable-next-line no-await-in-loop
                await this._scan(dir, acc, next, cancellable);
            }
            level = next;
            if (depth < 3 && !this._cached)
                this._packed = new Packed(acc.names, acc.paths, acc.dirs);
        }
        this._packed = new Packed(acc.names, acc.paths, acc.dirs);
        this._builtAt = GLib.get_monotonic_time();
        this._saveCache();
    }

    async _scan(dir, acc, subdirs, cancellable) {
        let enumerator;
        try {
            enumerator = await dir.enumerate_children_async(
                'standard::name,standard::type,standard::is-hidden,standard::is-symlink',
                Gio.FileQueryInfoFlags.NOFOLLOW_SYMLINKS, GLib.PRIORITY_LOW, cancellable);
        } catch (e) {
            if (e.matches?.(Gio.IOErrorEnum, Gio.IOErrorEnum.CANCELLED))
                throw e;
            return;
        }
        const dirPath = dir.get_path();
        try {
            while (acc.names.length < MAX_ENTRIES) {
                // eslint-disable-next-line no-await-in-loop
                const infos = await enumerator.next_files_async(BATCH, GLib.PRIORITY_LOW, cancellable);
                if (infos.length === 0)
                    break;
                for (const info of infos) {
                    const name = info.get_name();
                    if (info.get_is_hidden() || name.startsWith('.') || name.includes('\n'))
                        continue;
                    const isDir = info.get_file_type() === Gio.FileType.DIRECTORY;
                    acc.names.push(normalize(name));
                    acc.paths.push(`${dirPath}/${name}`);
                    acc.dirs.push(isDir ? 1 : 0);
                    if (isDir && !info.get_is_symlink() && !SKIP_DIRS.has(name))
                        subdirs.push(dir.get_child(name));
                }
            }
        } finally {
            enumerator.close_async(GLib.PRIORITY_LOW, null).catch(() => {});
        }
    }

    // Лучшие совпадения
    search(query, limit) {
        if (!query || query.includes('\n'))
            return [];
        const packed = this._packed;
        // Записи идут по порядку, поэтому из каждой группы нужны только первые limit
        const groups = [[], [], []];
        const flush = (i, score) => i >= 0 && groups[score].length < limit && groups[score].push(i);
        let last = -1, best = 2, end = 0;
        for (let pos = packed.names.indexOf(query, 1); pos >= 0; pos = packed.names.indexOf(query, pos + 1)) {
            if (pos >= end) {
                flush(last, best);
                if (groups[0].length >= limit)
                    break;
                last = packed.entryAt(pos);
                best = 2;
                end = packed.nameStarts[last + 1];
            }
            if (pos === packed.nameStarts[last])
                best = 0;
            else if (best > 1 && WORD_BREAK.has(packed.names[pos - 1]))
                best = 1;
            // Лучше в этом имени уже не будет
            if (best < 2)
                pos = end - 1;
        }
        flush(last, best);
        return groups.flat().slice(0, limit).map(i => ({path: packed.path(i), isDir: packed.dirs[i] === 1}));
    }

    destroy() {
        this._cancellable?.cancel();
        this._packed = new Packed();
    }
}

let index = null;

export function getFileIndex() {
    index ??= new FileIndex();
    return index;
}

export function destroyFileIndex() {
    index?.destroy();
    index = null;
}
