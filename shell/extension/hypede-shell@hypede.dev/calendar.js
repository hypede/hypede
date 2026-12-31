// Календарь в меню даты: события и вид

import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {Calendar} from 'resource:///org/gnome/shell/ui/calendar.js';
import {InjectionManager} from 'resource:///org/gnome/shell/extensions/extension.js';

export class CalendarEvents {
    constructor(settings) {
        this._settings = settings;
        settings.connectObject('changed::calendar-events', () => this._sync(), this);
        Main.sessionMode.connectObject('updated', () => this._sync(), this);
        this._sync();
    }

    _sync() {
        const on = this._settings.get_boolean('calendar-events') && !Main.sessionMode.isLocked;
        const dateMenu = Main.panel.statusArea.dateMenu;
        if (!dateMenu || Main.sessionMode.showCalendarEvents === on)
            return;
        Main.sessionMode.showCalendarEvents = on;
        dateMenu._sessionUpdated();
    }

    destroy() {
        this._settings.disconnectObject(this);
        Main.sessionMode.disconnectObject(this);
    }
}

// Числа без нуля и стрелки месяцев
export class CalendarLook {
    constructor() {
        this._injections = new InjectionManager();
        this._injections.overrideMethod(Calendar.prototype, '_rebuildCalendar', rebuild => function () {
            rebuild.call(this);
            this._buttons.forEach(b => (b.label = b.label.replace(/^0/, '')));
        });
        this._injections.overrideMethod(Calendar.prototype, '_buildHeader', build => function () {
            build.call(this);
            this._backButton.icon_name = 'go-previous-symbolic';
            this._forwardButton.icon_name = 'go-next-symbolic';
        });
        this._refresh();
    }

    _refresh() {
        Main.panel.statusArea.dateMenu?._calendar?._onSettingsChange?.();
    }

    destroy() {
        this._injections.clear();
        this._refresh();
    }
}
