// Программы, которые можно установить

import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Shell from 'gi://Shell';

import {gettext as _} from 'resource:///org/gnome/shell/extensions/extension.js';

Gio._promisify(Gio.Subprocess.prototype, 'communicate_utf8_async');

const MAX_RESULTS = 4;
const PACMAN_LOCAL = '/var/lib/pacman/local';
const ICON_DIRS = ['/usr/share/swcatalog/icons', '/var/cache/swcatalog/icons'];

// Разобрать вывод appstreamcli search
export function parseAppstream(text) {
    const result = [];
    for (const block of text.split(/^---$/m)) {
        const fields = {};
        for (const line of block.split('\n')) {
            const match = /^([A-Za-z]+):\s*(.*)$/.exec(line.trim());
            if (match && !(match[1] in fields))
                fields[match[1]] = match[2];
        }
        const id = /^(\S+)\s+\[desktop-application\]$/.exec(fields.Identifier ?? '')?.[1];
        if (!id || !fields.Package)
            continue;
        result.push({source: 'pacman', id, name: fields.Name ?? id, summary: fields.Summary ?? '',
            pkg: fields.Package, icon: fields.Icon ?? ''});
    }
    return result;
}

export function parseFlatpak(text) {
    const result = [];
    for (const line of text.split('\n')) {
        const [id, name, summary, remotes] = line.split('\t');
        if (!id || !name || !/^[\w.-]+\.[\w.-]+$/.test(id))
            continue;
        result.push({source: 'flatpak', id, name, summary: summary ?? '', remote: (remotes ?? '').split(',')[0] || 'flathub'});
    }
    return result;
}

async function run(argv, cancellable) {
    try {
        const process = Gio.Subprocess.new(argv, Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_SILENCE);
        const [stdout] = await process.communicate_utf8_async(null, cancellable);
        return stdout ?? '';
    } catch {
        return '';
    }
}

// Установленные пакеты pacman
let installed = {time: 0, names: null};
function installedPackages() {
    const now = GLib.get_monotonic_time();
    if (installed.names && now - installed.time < 60e6)
        return installed.names;
    const names = new Set();
    try {
        const dir = GLib.Dir.open(PACMAN_LOCAL, 0);
        for (let name = dir.read_name(); name; name = dir.read_name())
            names.add(name.split('-').slice(0, -2).join('-'));
        dir.close();
    } catch {}
    installed = {time: now, names};
    return names;
}

function isInstalled(app) {
    const appSystem = Shell.AppSystem.get_default();
    if (appSystem.lookup_app(`${app.id}.desktop`))
        return true;
    return app.source === 'pacman' && installedPackages().has(app.pkg);
}

export function appIcon(app) {
    if (app.source === 'pacman' && app.icon && !app.icon.includes('/')) {
        for (const base of ICON_DIRS) {
            const origins = [];
            try {
                const dir = GLib.Dir.open(base, 0);
                for (let name = dir.read_name(); name; name = dir.read_name())
                    origins.push(name);
                dir.close();
            } catch {
                continue;
            }
            for (const origin of origins) {
                for (const size of ['64x64', '128x128']) {
                    const path = GLib.build_filenamev([base, origin, size, app.icon]);
                    if (GLib.file_test(path, GLib.FileTest.EXISTS))
                        return Gio.FileIcon.new(Gio.File.new_for_path(path));
                }
            }
        }
    }
    return Gio.ThemedIcon.new_from_names([app.icon || app.pkg || app.id, 'system-software-install-symbolic']);
}

export function sourceName(app) {
    return app.source === 'flatpak' ? 'Flathub' : _('Arch repositories');
}

export async function searchApps(query, cancellable) {
    const found = [];
    if (GLib.find_program_in_path('appstreamcli'))
        found.push(...parseAppstream(await run(['appstreamcli', 'search', query], cancellable)));
    if (found.length < MAX_RESULTS && GLib.find_program_in_path('flatpak')) {
        found.push(...parseFlatpak(await run(['flatpak', 'search',
            '--columns=application,name,description,remotes', query], cancellable)));
    }
    const names = new Set();
    const words = query.toLocaleLowerCase().split(/\s+/).filter(Boolean);
    return found
        .filter(app => !isInstalled(app))
        .sort((a, b) => Number(words.every(w => b.name.toLocaleLowerCase().includes(w))) -
            Number(words.every(w => a.name.toLocaleLowerCase().includes(w))))
        .filter(app => !names.has(app.name.toLocaleLowerCase()) && names.add(app.name.toLocaleLowerCase()))
        .slice(0, MAX_RESULTS);
}

function inTerminal(script, args) {
    try {
        Gio.Subprocess.new(['hypede-terminal', '-e', 'sh', '-c', `${script}; echo; read -r -p "$1" _`,
            'hypede', _('Press Enter to close'), ...args], Gio.SubprocessFlags.NONE);
        return true;
    } catch {
        return false;
    }
}

export function installApp(app) {
    return app.source === 'flatpak'
        ? inTerminal('flatpak install -y "$2" "$3"', [app.remote, app.id])
        : inTerminal('sudo pacman -S --needed "$2"', [app.pkg]);
}

// Откуда установлена программа: Flatpak или пакет pacman. Сам HypeDE не удаляется
export async function installedFrom(app, cancellable = null) {
    const path = app.get_app_info()?.get_filename() ?? '';
    if (path.includes('/flatpak/exports/'))
        return {source: 'flatpak', id: app.get_id().replace(/\.desktop$/, '')};
    const pkg = path && GLib.find_program_in_path('pacman') ? (await run(['pacman', '-Qoq', path], cancellable)).trim() : '';
    return pkg && !pkg.startsWith('hypede') ? {source: 'pacman', pkg} : null;
}

export function uninstallApp(target) {
    return target.source === 'flatpak'
        ? inTerminal('flatpak uninstall "$2"', [target.id])
        : inTerminal('sudo pacman -Rns "$2"', [target.pkg]);
}
