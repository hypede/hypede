// Закрыт ли рабочий стол окнами

import Meta from 'gi://Meta';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';

import {isDesktopWindow} from './util.js';

// Монитор закрыт
const COVERED_SHARE = 0.85;
// Сетка точек, по которой считается закрытая доля монитора
const GRID_X = 32, GRID_Y = 18;
// Через сколько миллисекунд без мыши и клавиатуры обои замирают
const IDLE_PAUSE = 60 * 1000;

export class CoverWatcher {
    constructor(callback) {
        this._callback = callback;
        this._last = '';
        this._windows = new Map();
        const queue = () => this._queue();

        global.display.connectObject(
            'restacked', queue,
            'window-created', (_d, win) => this._track(win),
            'notify::focus-window', queue,
            this);
        global.workspace_manager.connectObject('active-workspace-changed', queue, this);
        Main.overview.connectObject('showing', queue, 'hidden', queue, this);
        Main.sessionMode.connectObject('updated', queue, this);
        Main.layoutManager.connectObject('monitors-changed', queue, this);
        for (const actor of global.get_window_actors())
            this._track(actor.meta_window);

        this._idle = false;
        this._idleMonitor = global.backend.get_core_idle_monitor?.() ?? null;
        this._idleWatch = this._idleMonitor?.add_idle_watch(IDLE_PAUSE, () => {
            this._idle = true;
            this._update();
            this._activeWatch = this._idleMonitor.add_user_active_watch(() => {
                this._activeWatch = 0;
                this._idle = false;
                this._update();
            });
        }) ?? 0;
        this._update();
    }

    _track(win) {
        if (this._windows.has(win))
            return;
        const ids = [
            win.connect('notify::maximized-horizontally', () => this._queue()),
            win.connect('notify::maximized-vertically', () => this._queue()),
            win.connect('notify::fullscreen', () => this._queue()),
            win.connect('notify::minimized', () => this._queue()),
            win.connect('workspace-changed', () => this._queue()),
            win.connect('position-changed', () => this._queue()),
            win.connect('size-changed', () => this._queue()),
            win.connect('unmanaged', () => {
                this._untrack(win);
                this._queue();
            }),
        ];
        this._windows.set(win, ids);
    }

    _untrack(win) {
        for (const id of this._windows.get(win) ?? [])
            win.disconnect(id);
        this._windows.delete(win);
    }

    _queue() {
        if (this._idleId)
            return;
        this._idleId = setTimeout(() => {
            this._idleId = 0;
            this._update();
        }, 150);
    }

    get covered() {
        return this._covered ?? [];
    }

    _update() {
        const monitors = Main.layoutManager.monitors;
        const hidden = this._idle || Main.overview.visible || Main.sessionMode.isLocked;
        const workspace = global.workspace_manager.get_active_workspace();
        const covered = monitors.map(() => hidden);
        if (!hidden) {
            const rects = monitors.map(() => []);
            for (const actor of global.get_window_actors()) {
                const win = actor.meta_window;
                if (!win || win.minimized || !win.located_on_workspace(workspace) || win.is_hidden())
                    continue;
                if (win.window_type !== Meta.WindowType.NORMAL || isDesktopWindow(win))
                    continue;
                const index = win.get_monitor();
                if (index < 0 || index >= monitors.length)
                    continue;
                if (win.fullscreen || (win.maximized_horizontally && win.maximized_vertically))
                    covered[index] = true;
                else
                    rects[index].push(win.get_frame_rect());
            }
            monitors.forEach((m, i) => {
                if (!covered[i] && rects[i].length)
                    covered[i] = coveredShare(m, rects[i]) >= COVERED_SHARE;
            });
        }
        const key = covered.join(',');
        if (key === this._last)
            return;
        this._last = key;
        this._covered = covered;
        this._callback(covered);
    }

    destroy() {
        if (this._idleId)
            clearTimeout(this._idleId);
        if (this._idleWatch)
            this._idleMonitor.remove_watch(this._idleWatch);
        if (this._activeWatch)
            this._idleMonitor.remove_watch(this._activeWatch);
        this._idleWatch = this._activeWatch = 0;
        global.display.disconnectObject(this);
        global.workspace_manager.disconnectObject(this);
        Main.overview.disconnectObject(this);
        Main.sessionMode.disconnectObject(this);
        Main.layoutManager.disconnectObject(this);
        for (const win of [...this._windows.keys()])
            this._untrack(win);
    }
}

// Какая доля монитора закрыта прямоугольниками окон
export function coveredShare(monitor, rects) {
    let hits = 0;
    for (let gy = 0; gy < GRID_Y; gy++) {
        const y = monitor.y + (gy + 0.5) * monitor.height / GRID_Y;
        for (let gx = 0; gx < GRID_X; gx++) {
            const x = monitor.x + (gx + 0.5) * monitor.width / GRID_X;
            if (rects.some(r => x >= r.x && x < r.x + r.width && y >= r.y && y < r.y + r.height))
                hits++;
        }
    }
    return hits / (GRID_X * GRID_Y);
}
