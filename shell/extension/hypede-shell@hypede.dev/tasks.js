// «Диспетчер задач» по Ctrl+Shift+Esc и предупреждение о программах

import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as MessageTray from 'resource:///org/gnome/shell/ui/messageTray.js';
import {gettext as _, ngettext} from 'resource:///org/gnome/shell/extensions/extension.js';

const CHECK_SECONDS = 60;
// Доля одного ядра, начиная с которой программа «грузит процессор»
const BUSY_CORE = 0.9;
const BUSY_CHECKS = 3;
const REPEAT_AFTER = 30 * 60 * 1000 * 1000;

Gio._promisify(Gio.File.prototype, 'load_contents_async');
Gio._promisify(Gio.File.prototype, 'enumerate_children_async');
Gio._promisify(Gio.FileEnumerator.prototype, 'next_files_async');

function unescape(text) {
    return text.replace(/\\x([0-9a-fA-F]{2})/g, (_m, hex) => String.fromCharCode(parseInt(hex, 16)));
}

export function appIdFromUnit(unit) {
    if (!unit?.startsWith('app-'))
        return null;
    let id = null;
    if (unit.endsWith('.scope')) {
        const parts = unit.slice(4, -'.scope'.length).split('-');
        id = parts.length >= 2 ? parts[parts.length - 2] : null;
    } else if (unit.endsWith('.service')) {
        const parts = unit.slice(4, -'.service'.length).split('@')[0].split('-');
        id = parts[parts.length - 1];
    }
    return id ? unescape(id) : null;
}

// Каталог программ пользователя в cgroup
function appSlice() {
    try {
        const [, bytes] = GLib.file_get_contents('/proc/self/cgroup');
        const path = new TextDecoder().decode(bytes).trim().split('\n').pop().split(':').slice(2).join(':');
        const match = /^(.*\/user@\d+\.service)\//.exec(path);
        if (!match)
            return null;
        const dir = Gio.File.new_for_path(`/sys/fs/cgroup${match[1]}/app.slice`);
        return dir.query_exists(null) ? dir : null;
    } catch {
        return null;
    }
}

export class TaskWatch {
    constructor(settings) {
        this._settings = settings;
        this._usage = new Map();
        this._busy = new Map();
        this._told = new Map();
        this._cpus = GLib.get_num_processors();

        Main.wm.addKeybinding('task-manager', settings, Meta.KeyBindingFlags.NONE,
            Shell.ActionMode.NORMAL | Shell.ActionMode.OVERVIEW | Shell.ActionMode.POPUP,
            () => this.open());

        this._slice = appSlice();
        settings.connectObject('changed::cpu-alerts', () => this._sync(), this);
        this._sync();
    }

    open(appId = null) {
        const argv = ['hypede-tasks'];
        if (appId)
            argv.push('--select', appId);
        try {
            Gio.Subprocess.new(argv, Gio.SubprocessFlags.NONE);
        } catch (e) {
            Main.notifyError(_('Could not open the task manager'), e.message);
        }
    }

    _sync() {
        const on = this._settings.get_boolean('cpu-alerts') && this._slice !== null;
        if (on && !this._timer) {
            this._timer = GLib.timeout_add_seconds(GLib.PRIORITY_LOW, CHECK_SECONDS, () => {
                this._check().catch(e => console.warn(`HypeDE: task watch: ${e.message}`));
                return GLib.SOURCE_CONTINUE;
            });
        } else if (!on && this._timer) {
            GLib.source_remove(this._timer);
            this._timer = 0;
            this._usage.clear();
            this._busy.clear();
        }
    }

    async _check() {
        const now = GLib.get_monotonic_time();
        const seconds = this._lastCheck ? (now - this._lastCheck) / 1e6 : CHECK_SECONDS;
        this._lastCheck = now;

        const units = [];
        const enumerator = await this._slice.enumerate_children_async('standard::name,standard::type',
            Gio.FileQueryInfoFlags.NONE, GLib.PRIORITY_LOW, null);
        for (;;) {
            // eslint-disable-next-line no-await-in-loop
            const infos = await enumerator.next_files_async(64, GLib.PRIORITY_LOW, null);
            if (!infos.length)
                break;
            for (const info of infos) {
                const name = info.get_name();
                if (info.get_file_type() === Gio.FileType.DIRECTORY && /\.(scope|service)$/.test(name))
                    units.push(name);
            }
        }

        const seen = new Set();
        await Promise.all(units.map(async unit => {
            let text;
            try {
                const [bytes] = await this._slice.get_child(unit).get_child('cpu.stat')
                    .load_contents_async(null);
                text = new TextDecoder().decode(bytes);
            } catch {
                return;
            }
            const usage = Number(/^usage_usec (\d+)/m.exec(text)?.[1] ?? NaN);
            if (!Number.isFinite(usage))
                return;
            seen.add(unit);
            const previous = this._usage.get(unit);
            this._usage.set(unit, usage);
            if (previous === undefined)
                return;
            const cores = (usage - previous) / 1e6 / seconds;
            const busy = cores >= BUSY_CORE ? (this._busy.get(unit) ?? 0) + 1 : 0;
            this._busy.set(unit, busy);
            if (busy >= BUSY_CHECKS)
                this._maybeWarn(unit, cores, busy * CHECK_SECONDS / 60);
        }));
        for (const unit of [...this._usage.keys()]) {
            if (!seen.has(unit)) {
                this._usage.delete(unit);
                this._busy.delete(unit);
            }
        }
    }

    _maybeWarn(unit, cores, minutes) {
        const now = GLib.get_monotonic_time();
        if (now - (this._told.get(unit) ?? -Infinity) < REPEAT_AFTER)
            return;
        const id = appIdFromUnit(unit);
        const app = id ? Shell.AppSystem.get_default().lookup_app(`${id}.desktop`) : null;
        if (app && Shell.WindowTracker.get_default().focus_app === app)
            return;
        this._told.set(unit, now);

        const name = app?.get_name() ?? id ?? unit;
        const share = Math.round(100 * cores / this._cpus);
        const source = MessageTray.getSystemSource();
        const notification = new MessageTray.Notification({
            source,
            title: _('%s is using a lot of processor').format(name),
            body: ngettext('For %d minute it has used %d%% of the processor. Close it if you do not need it.',
                'For %d minutes it has used %d%% of the processor. Close it if you do not need it.',
                minutes).format(minutes, share),
            gicon: app?.get_icon() ?? Gio.ThemedIcon.new('utilities-system-monitor-symbolic'),
        });
        notification.addAction(_('Task Manager'), () => this.open(id));
        notification.addAction(_('End'), () => {
            try {
                Gio.Subprocess.new(['systemctl', '--user', 'stop', unit], Gio.SubprocessFlags.NONE);
            } catch (e) {
                Main.notifyError(_('Could not end %s').format(name), e.message);
            }
        });
        source.addNotification(notification);
    }

    destroy() {
        Main.wm.removeKeybinding('task-manager');
        this._settings.disconnectObject(this);
        if (this._timer)
            GLib.source_remove(this._timer);
        this._timer = 0;
    }
}
