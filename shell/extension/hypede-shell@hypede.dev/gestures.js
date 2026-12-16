// Жесты тачпада

import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {isDesktopWindow} from './util.js';

const DISTANCE = 300;
const THRESHOLD = 0.3;
const TIME = 220;
// Свой жест решается раньше, чем GNOME начинает свой
const DECIDE = 12;
// Сколько пикселей тачпада на одну вкладку
const TAB_STEP = 110;
const BROWSERS = /chrom|firefox|brave|vivaldi|edge|opera|epiphany|webkit|zen|librewolf|floorp|yandex/i;

// Сигнал, на котором жесты GNOME слушают тачпад
function gnomeTouchpadSignal() {
    try {
        const bytes = Gio.resources_lookup_data('/org/gnome/shell/ui/swipeTracker.js', 0);
        const text = new TextDecoder().decode(bytes.get_data());
        return /'((?:captured-)?event)::touchpad'/.exec(text)?.[0].slice(1, -1) ?? null;
    } catch {
        return null;
    }
}

function focusedBrowser() {
    const win = global.display.focus_window;
    if (!win)
        return false;
    const app = Shell.WindowTracker.get_default().get_window_app(win);
    return BROWSERS.test(`${win.get_wm_class() ?? ''} ${app?.get_id() ?? ''}`);
}

export class Gestures {
    constructor(settings, launcher) {
        this._settings = settings;
        this._launcher = launcher;
        this._hidden = [];
        this._gnome = [
            Main.overview._swipeTracker?._touchpadGesture,
            Main.wm._workspaceAnimation?._swipeTracker?._touchpadGesture,
        ].filter(g => typeof g?._handleEvent === 'function');
        this._signal = gnomeTouchpadSignal();
        if (!this._signal)
            this._gnome = [];
        for (const gesture of this._gnome)
            global.stage.disconnectObject(gesture);
        global.stage.connectObject('captured-event', (a, event) => this._event(a, event), this);
    }

    _event(actor, event) {
        if (event.type() !== Clutter.EventType.TOUCHPAD_SWIPE)
            return Clutter.EVENT_PROPAGATE;
        const phase = event.get_gesture_phase();
        const fingers = event.get_touchpad_gesture_finger_count();
        const [dx, dy] = event.get_gesture_motion_delta_unaccelerated();
        if (phase === Clutter.TouchpadGesturePhase.BEGIN)
            this._skip = fingers < 3 || !this._settings.get_boolean('touchpad-gestures');
        const phases = {
            [Clutter.TouchpadGesturePhase.BEGIN]: 'begin',
            [Clutter.TouchpadGesturePhase.UPDATE]: 'update',
            [Clutter.TouchpadGesturePhase.END]: 'end',
            [Clutter.TouchpadGesturePhase.CANCEL]: 'cancel',
        };
        if (!this._skip && this.swipe(phases[phase], dx, dy, fingers))
            return Clutter.EVENT_STOP;
        let result = Clutter.EVENT_PROPAGATE;
        for (const gesture of this._gnome) {
            if (gesture._handleEvent(actor, event) === Clutter.EVENT_STOP)
                result = Clutter.EVENT_STOP;
        }
        return result;
    }

    swipe(phase, dx = 0, dy = 0, fingers = 4) {
        if (phase === 'begin') {
            this._end(false);
            this._sumX = this._sumY = 0;
            this._kind = null;
            this._fingers = fingers;
            this._active = Main.actionMode === Shell.ActionMode.NORMAL || this._launcher.isOpen ||
                Main.overview.visible;
            this._mine = this._active ? null : false;
            return false;
        }
        if (!this._active)
            return false;
        if (phase === 'update') {
            this._sumX += dx;
            this._sumY += dy;
            if (this._mine === null && Math.hypot(this._sumX, this._sumY) > DECIDE)
                this._decide();
            if (!this._mine)
                return false;
            if (this._kind === 'tabs')
                this._tabs();
            else if (this._kind)
                this._update(Math.max(0, (this._up ? -this._sumY : this._sumY) / DISTANCE));
            return true;
        }
        const mine = this._mine;
        this._end(phase === 'end' && this._progress > THRESHOLD);
        return !!mine;
    }

    // Чей жест
    _decide() {
        const vertical = Math.abs(this._sumY) > Math.abs(this._sumX);
        const up = this._sumY < 0;
        const three = this._fingers === 3;
        this._mine = false;
        if (vertical && Main.overview.visible)
            return;
        if (vertical && three && up)
            return;
        if (!vertical && !(three && focusedBrowser()))
            return;
        if (!vertical) {
            this._mine = true;
            this._kind = 'tabs';
            this._tabSteps = 0;
            return;
        }
        if (three && !up && this._launcher.isOpen)
            return;
        this._mine = true;
        this._start(up ? 'up' : 'down');
    }

    // Вкладки
    _tabs() {
        const steps = Math.trunc(-this._sumX / TAB_STEP);
        while (this._tabSteps !== steps) {
            const forward = steps > this._tabSteps;
            this._tabSteps += forward ? 1 : -1;
            this._pressTab(forward);
        }
    }

    _pressTab(forward) {
        this._keyboard ??= global.stage.context?.get_backend?.().get_default_seat()
            .create_virtual_device(Clutter.InputDeviceType.KEYBOARD_DEVICE);
        const k = this._keyboard;
        if (!k)
            return;
        const time = global.get_current_time() * 1000;
        const keys = forward ? [Clutter.KEY_Control_L, Clutter.KEY_Tab]
            : [Clutter.KEY_Control_L, Clutter.KEY_Shift_L, Clutter.KEY_Tab];
        for (const key of keys)
            k.notify_keyval(time, key, Clutter.KeyState.PRESSED);
        for (const key of [...keys].reverse())
            k.notify_keyval(time, key, Clutter.KeyState.RELEASED);
    }

    _start(direction) {
        this._up = direction === 'up';
        this._hidden = this._hidden.filter(e => e.win.minimized && e.win.get_compositor_private() === e.actor);
        if (direction === 'up' && this._hidden.length) {
            this._kind = 'restore';
            for (const e of [...this._hidden].reverse()) {
                Main.wm.skipNextEffect(e.actor);
                e.win.unminimize();
                e.actor.remove_all_transitions();
                this._place(e, 1);
            }
        } else if (direction === 'up') {
            this._kind = this._launcher.gestureBegin() ? 'launcher' : 'none';
        } else {
            this._kind = this._launcher.isOpen ? 'none' : 'desktop';
            if (this._kind === 'desktop')
                this._collect();
        }
        this._progress = 0;
    }

    _collect() {
        const ws = global.workspace_manager.get_active_workspace();
        this._windows = global.display.get_tab_list(Meta.TabList.NORMAL, ws)
            .filter(w => !w.minimized && !isDesktopWindow(w))
            .map(win => ({win, actor: win.get_compositor_private()}))
            .filter(e => e.actor);
        const monitor = Main.layoutManager.primaryMonitor;
        for (const e of this._windows) {
            e.actor.remove_all_transitions();
            const center = e.actor.x + e.actor.width / 2;
            e.dx = (center < monitor.x + monitor.width / 2 ? -1 : 1) * monitor.width * 0.35;
            e.dy = monitor.height * 0.45;
        }
    }

    _update(p) {
        this._progress = p;
        const t = Math.min(1, p);
        if (this._kind === 'launcher') {
            this._launcher.gestureUpdate(t);
        } else if (this._kind === 'desktop') {
            for (const e of this._windows)
                this._place(e, t);
        } else if (this._kind === 'restore') {
            for (const e of this._hidden)
                this._place(e, 1 - t);
        }
    }

    _place(e, t) {
        e.actor.translation_x = (e.dx ?? 0) * t;
        e.actor.translation_y = (e.dy ?? 0) * t;
        e.actor.opacity = Math.round(255 * (1 - t));
    }

    _ease(e, t, done) {
        e.actor.ease({
            translation_x: (e.dx ?? 0) * t,
            translation_y: (e.dy ?? 0) * t,
            opacity: Math.round(255 * (1 - t)),
            duration: TIME,
            mode: Clutter.AnimationMode.EASE_OUT_CUBIC,
            onStopped: done,
        });
    }

    _reset(e) {
        e.actor.translation_x = 0;
        e.actor.translation_y = 0;
        e.actor.opacity = 255;
    }

    _end(commit) {
        if (!this._active)
            return;
        this._active = false;
        this._mine = null;
        this._progress = 0;
        const kind = this._kind;
        this._kind = null;
        if (kind === 'launcher') {
            this._launcher.gestureEnd(commit);
        } else if (kind === 'desktop') {
            const list = this._windows;
            this._windows = [];
            for (const e of list) {
                this._ease(e, commit ? 1 : 0, () => {
                    if (!commit)
                        return;
                    Main.wm.skipNextEffect(e.actor);
                    e.win.minimize();
                    this._reset(e);
                });
            }
            if (commit)
                this._hidden = list;
        } else if (kind === 'restore') {
            const list = this._hidden;
            if (commit)
                this._hidden = [];
            for (const e of list) {
                this._ease(e, commit ? 0 : 1, () => {
                    if (commit)
                        return;
                    Main.wm.skipNextEffect(e.actor);
                    e.win.minimize();
                    this._reset(e);
                });
            }
            if (commit)
                list[0]?.win.activate(global.get_current_time());
        }
    }

    destroy() {
        this._end(false);
        global.stage.disconnectObject(this);
        for (const gesture of this._gnome)
            global.stage.connectObject(this._signal, gesture._handleEvent.bind(gesture), gesture);
        this._gnome = [];
        this._keyboard?.run_dispose?.();
        this._keyboard = null;
    }
}
