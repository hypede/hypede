// Плитка доступна только при установленном приложении Hype Connect.
import Shell from 'gi://Shell';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {QuickToggle, SystemIndicator} from 'resource:///org/gnome/shell/ui/quickSettings.js';
import {gettext as _} from 'resource:///org/gnome/shell/extensions/extension.js';

export class ConnectShortcut {
    constructor() {
        const app = Shell.AppSystem.get_default().lookup_app('dev.hypede.Connect.desktop');
        if (!app)
            return;
        this._indicator = new SystemIndicator();
        this._tile = new QuickToggle({
            title: _('Hype Connect'), iconName: 'phone-symbolic', toggleMode: false,
        });
        this._tile.connect('clicked', () => {
            Main.panel.closeQuickSettings();
            app.activate();
        });
        this._indicator.quickSettingsItems.push(this._tile);
        Main.panel.statusArea.quickSettings.addExternalIndicator(this._indicator);
    }

    destroy() {
        this._tile?.destroy();
        this._indicator?.destroy();
    }
}
