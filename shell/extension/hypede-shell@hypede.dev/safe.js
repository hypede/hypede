// Части оболочки по отдельности: сбой одной после обновления GNOME не выключает остальные

import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as MessageTray from 'resource:///org/gnome/shell/ui/messageTray.js';
import {gettext as _} from 'resource:///org/gnome/shell/extensions/extension.js';

export class Parts {
    constructor(owner) {
        this._owner = owner;
        this._started = [];
        this.failed = [];
    }

    start(list) {
        for (const [name, make] of list) {
            if (!make)
                continue;
            try {
                this._owner[name] = make();
                this._started.push(name);
            } catch (e) {
                console.error(`HypeDE: часть ${name} не запустилась`, e);
                this.failed.push(name.slice(1));
            }
        }
        if (!this.failed.length)
            return;
        if (Main.layoutManager._startingUp)
            Main.layoutManager.connectObject('startup-complete', () => this._report(), this);
        else
            this._report();
    }

    _report() {
        Main.layoutManager.disconnectObject(this);
        const source = MessageTray.getSystemSource();
        source.addNotification(new MessageTray.Notification({
            source,
            title: _('Some HypeDE features are off'),
            body: _('These parts did not start with this version of GNOME: %s. Update HypeDE with “sudo pacman -Syu”.')
                .format(this.failed.join(', ')),
            iconName: 'dialog-warning-symbolic',
        }));
    }

    destroy() {
        Main.layoutManager.disconnectObject(this);
        for (const name of this._started.reverse()) {
            try {
                this._owner[name]?.destroy?.();
            } catch (e) {
                console.error(`HypeDE: часть ${name} не остановилась`, e);
            }
            this._owner[name] = null;
        }
    }
}
