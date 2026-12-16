// Только для разработки
import GLib from 'gi://GLib';
import St from 'gi://St';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as ParentalControlsManager from 'resource:///org/gnome/shell/misc/parentalControlsManager.js';

export default class DevkitExtension extends Extension {
    enable() {
        global.context.unsafe_mode = true;
        if (GLib.getenv('HYPEDE_DEV_ANIMATIONS') === '1' && !this._uninhibited) {
            St.Settings.get().uninhibit_animations();
            this._uninhibited = true;
        }
        const manager = ParentalControlsManager.getDefault();
        manager._disabled = true;
        manager.emit('app-filter-changed');
    }

    disable() {
        global.context.unsafe_mode = false;
    }
}
