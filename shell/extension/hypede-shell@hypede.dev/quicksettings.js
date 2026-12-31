// Быстрые настройки в духе Chrome OS 15x

import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {QuickToggle} from 'resource:///org/gnome/shell/ui/quickSettings.js';
import {gettext as _} from 'resource:///org/gnome/shell/extensions/extension.js';

export class ChromeQuickSettings {
    constructor(settings) {
        this._settings = settings;
        this._apply();
    }

    _apply() {
        this._menu = Main.panel.statusArea.quickSettings?.menu;
        if (!this._menu?._grid)
            return;
        this._menu.box.add_style_class_name('hypede-m3');
        // Без затемнения плиток
        this._menu._setDimmed = () => {};
        this._arrange();
    }

    // Порядок
    _arrange() {
        const grid = this._menu._grid;
        this._tilesGrid = grid;
        const sort = chrome => {
            const overlay = grid.layout_manager._overlay;
            const kids = [...grid];
            const is = (c, name) => c.has_style_class_name?.(name);
            const sliders = kids.filter(c => is(c, 'quick-slider'));
            const background = kids.filter(c => is(c, 'background-apps-quick-toggle'));
            const system = kids.filter(c => is(c, 'quick-settings-system-item'));
            const special = new Set([...sliders, ...background, ...system, overlay]);
            const tiles = kids.filter(c => !special.has(c));
            const order = chrome
                ? [...tiles, ...sliders, ...background, ...system, overlay]
                : [...system, ...sliders, ...tiles, overlay, ...background];
            for (const child of order.filter(Boolean))
                grid.set_child_above_sibling(child, null);
        };
        const reorder = () => sort(true);
        this._restoreOrder = () => sort(false);
        const footer = () => {
            const item = [...grid].find(c => c.has_style_class_name?.('quick-settings-system-item'));
            if (item && !this._footer)
                this._arrangeFooter(item);
        };
        this._capture = new QuickToggle({title: _('Screen capture'), iconName: 'screenshot-recorded-symbolic', toggleMode: false});
        this._capture.connect('clicked', () => {
            Main.panel.closeQuickSettings();
            Main.screenshotUI?.open();
        });
        this._menu.addItem(this._capture);
        reorder();
        footer();
        grid.connectObject('child-added', () => {
            GLib.idle_add(GLib.PRIORITY_DEFAULT, () => {
                if (this._tilesGrid === grid) {
                    reorder();
                    footer();
                }
                return GLib.SOURCE_REMOVE;
            });
        }, this);
    }

    // Ряд внизу
    _arrangeFooter(item) {
        const row = item.child;
        const kids = [...row];
        const by = name => kids.find(c => c.constructor.name === name);
        const shutdown = by('ShutdownItem'), screenshot = by('ScreenshotItem'), lock = by('LockItem');
        if (!shutdown)
            return;
        this._footer = {row, order: kids, hidden: [screenshot, lock].filter(Boolean)};
        const spacer = kids.filter(c => c.x_expand && c.constructor.name === 'Clutter_Actor').at(-1);
        const rest = kids.filter(c => c !== shutdown && c !== spacer);
        for (const child of [shutdown, spacer, ...rest].filter(Boolean))
            row.set_child_above_sibling(child, null);
        for (const button of this._footer.hidden) {
            button._hypedeWasVisible = button.visible;
            button.hide();
            button.connectObject('notify::visible', () => {
                if (button.visible)
                    button.hide();
            }, this);
        }
        if (lock && shutdown.menu?.addAction) {
            this._lockAction = shutdown.menu.addAction(_('Lock'), () => {
                Main.panel.closeQuickSettings();
                Main.screenShield?.lock(true);
            });
            shutdown.menu.moveMenuItem?.(this._lockAction, 0);
        }
        this._placePowerMenu(shutdown, item);
    }

    // Меню выключения — компактное, растёт вверх над кнопкой питания
    _placePowerMenu(shutdown, item) {
        const actor = shutdown.menu?.actor;
        if (!actor)
            return;
        const scale = St.ThemeContext.get_for_stage(global.stage).scale_factor;
        const above = new Clutter.BindConstraint({coordinate: Clutter.BindCoordinate.Y, source: item});
        // GNOME оставляет под сеткой место для меню, которые раскрываются вниз;
        // меню питания растёт вверх, поэтому место ему не нужно
        const reserve = this._menu._grid.layout_manager._overlay;
        const sync = () => {
            above.offset = -actor.height - 8 * scale;
            if (reserve)
                reserve.height = shutdown.menu.isOpen ? 0 : -1;
        };
        const header = shutdown.menu._header;
        header?.hide();
        this._power = {actor, box: shutdown.menu.box, header, reserve, old: actor.get_constraints(), above,
            x_align: actor.x_align, width: actor.width};
        actor.clear_constraints();
        actor.add_constraint(above);
        actor.set({x_align: Clutter.ActorAlign.START, width: 240 * scale});
        shutdown.menu.box.add_style_class_name('hypede-power-menu');
        actor.connectObject('notify::height', sync, this);
        sync();
    }

    _restorePowerMenu() {
        if (!this._power)
            return;
        const {actor, box, header, reserve, old, above, x_align, width} = this._power;
        header?.show();
        actor.disconnectObject(this);
        box.remove_style_class_name('hypede-power-menu');
        if (reserve)
            reserve.height = -1;
        actor.remove_constraint(above);
        old.forEach(c => actor.add_constraint(c));
        actor.set({x_align, width});
        this._power = null;
    }

    _unarrange() {
        if (!this._tilesGrid)
            return;
        const grid = this._tilesGrid;
        this._tilesGrid = null;
        grid.disconnectObject(this);
        this._capture?.destroy();
        this._capture = null;
        this._restoreOrder();
        this._restoreOrder = null;
        if (this._footer) {
            const {row, order, hidden} = this._footer;
            for (const button of hidden) {
                button.disconnectObject(this);
                button.visible = button._hypedeWasVisible ?? true;
            }
            for (const child of order) {
                if (child.get_parent() === row)
                    row.set_child_above_sibling(child, null);
            }
            this._footer = null;
        }
        this._lockAction?.destroy();
        this._lockAction = null;
        this._restorePowerMenu();
    }

    destroy() {
        this._menu?.box.remove_style_class_name('hypede-m3');
        delete this._menu?._setDimmed;
        this._unarrange();
    }
}
