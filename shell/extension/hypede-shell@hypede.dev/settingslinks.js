// Ссылки «Настройки VPN», «Все сети», «Настройки Bluetooth»

import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Shell from 'gi://Shell';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {gettext as _} from 'resource:///org/gnome/shell/extensions/extension.js';

const PAGES = {
    'gnome-network-panel.desktop': 'network',
    'gnome-wifi-panel.desktop': 'network',
    'gnome-wwan-panel.desktop': 'network',
    'gnome-bluetooth-panel.desktop': 'bluetooth',
    'gnome-sound-panel.desktop': 'devices',
    'gnome-keyboard-panel.desktop': 'devices',
    'gnome-power-panel.desktop': 'system',
    'gnome-universal-access-panel.desktop': 'accessibility',
    'gnome-applications-panel.desktop': 'apps',
};

export function openSettings(page) {
    Main.overview.hide();
    Main.panel.closeQuickSettings();
    try {
        Gio.Subprocess.new(['hypede-settings', '--page', page], Gio.SubprocessFlags.NONE);
    } catch (e) {
        Main.notifyError(_('Could not open Settings'), e.message);
    }
}

export class SettingsLinks {
    constructor() {
        this._patched = new Map();
        this._scan();
        const quickSettings = Main.panel.statusArea.quickSettings;
        quickSettings?.menu?._grid?.connectObject('child-added', () => this._queueScan(), this);
        quickSettings?.menu?.connectObject('open-state-changed', (_m, open) => open && this._scan(), this);
    }

    _queueScan() {
        if (this._scanId)
            return;
        this._scanId = GLib.idle_add(GLib.PRIORITY_DEFAULT, () => {
            this._scanId = 0;
            this._scan();
            return GLib.SOURCE_REMOVE;
        });
    }

    // Все меню, где GNOME мог добавить ссылку на свои настройки
    _menus() {
        const menus = [];
        const grid = Main.panel.statusArea.quickSettings?.menu?._grid;
        for (const child of grid ?? []) {
            if (child.menu?._settingsActions)
                menus.push([child.menu, child]);
        }
        for (const indicator of Object.values(Main.panel.statusArea)) {
            if (indicator?.menu?._settingsActions)
                menus.push([indicator.menu, indicator]);
        }
        return menus;
    }

    _scan() {
        for (const [menu, owner] of this._menus()) {
            if (this._patched.has(menu))
                continue;
            const records = [];
            for (const [desktopFile, original] of Object.entries(menu._settingsActions)) {
                const page = PAGES[desktopFile];
                if (!page || !original || Shell.AppSystem.get_default().lookup_app(desktopFile))
                    continue;
                const replacement = menu.addAction(original.label.text, () => openSettings(page));
                menu.moveMenuItem(replacement, menu._getMenuItems().indexOf(original));
                records.push({original, replacement});
                let add = null;
                if (owner.constructor.name === 'NMVpnToggle') {
                    add = menu.addAction(_('Add VPN…'), () => openSettings('network'));
                    menu.moveMenuItem(add, menu._getMenuItems().indexOf(replacement));
                    records.push({original: null, replacement: add});
                }
                const sync = () => {
                    if (this._hiding)
                        return;
                    const wanted = original.visible;
                    original._hypedeVisible = wanted;
                    replacement.visible = wanted;
                    if (add)
                        add.visible = wanted;
                    if (wanted) {
                        this._hiding = true;
                        original.hide();
                        this._hiding = false;
                    }
                };
                original.connectObject('notify::visible', sync, this);
                sync();
            }
            this._patched.set(menu, records);
            menu.connectObject('destroy', () => this._patched.delete(menu), this);
        }
    }

    destroy() {
        if (this._scanId)
            GLib.source_remove(this._scanId);
        const quickSettings = Main.panel.statusArea.quickSettings;
        quickSettings?.menu?._grid?.disconnectObject(this);
        quickSettings?.menu?.disconnectObject(this);
        for (const [menu, records] of this._patched) {
            menu.disconnectObject?.(this);
            for (const {original, replacement} of records) {
                replacement.destroy();
                if (original) {
                    original.disconnectObject(this);
                    original.visible = original._hypedeVisible ?? true;
                    delete original._hypedeVisible;
                }
            }
        }
        this._patched.clear();
    }
}
