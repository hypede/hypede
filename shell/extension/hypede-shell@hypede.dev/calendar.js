// События календаря в меню даты

import * as Main from 'resource:///org/gnome/shell/ui/main.js';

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
