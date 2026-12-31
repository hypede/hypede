// Лаунчер в духе Chrome OS

import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import Meta from 'gi://Meta';
import GObject from 'gi://GObject';
import Gio from 'gi://Gio';
import Pango from 'gi://Pango';
import Shell from 'gi://Shell';
import St from 'gi://St';

import * as DND from 'resource:///org/gnome/shell/ui/dnd.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PanelMenu from 'resource:///org/gnome/shell/ui/panelMenu.js';
import * as BoxPointer from 'resource:///org/gnome/shell/ui/boxpointer.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';
import * as Util from 'resource:///org/gnome/shell/misc/util.js';
import {AppMenu} from 'resource:///org/gnome/shell/ui/appMenu.js';
import {gettext as _} from 'resource:///org/gnome/shell/extensions/extension.js';

import {evaluate as calculate, looksLikeMath} from './calculator.js';
import {loadRecentFiles, describeWhen} from './recent.js';
import {getFileIndex, destroyFileIndex, normalize as normalizeName} from './filesearch.js';
import {appIcon as plateIcon} from './iconplate.js';
import {addSecondaryClick, blurOn, openApp, PRIMARY_AND_MIDDLE} from './util.js';
import {getAssistant} from './assistant.js';
import {findActions, prefetchActions} from './actions.js';
import {Backdrop} from './backdrop.js';
import {appIcon, installApp, installedFrom, searchApps, sourceName, uninstallApp} from './appstore.js';

const RESULT_ICON_SIZE = 32;
const MAX_APP_RESULTS = 6;
const MAX_FILE_RESULTS = 5;
const MAX_SETTINGS_RESULTS = 3;
const MAX_CONTINUE_ITEMS = 4;
const MIN_CONTINUE_ITEMS = 3;
const MIN_CONTINUE_ITEMS_FULLSCREEN = 2;
const MIN_RECENT_APPS = 4;
const MAX_RECENT_APPS = 5;
const BUBBLE_MAX_HEIGHT = 688;

const SETTINGS_APP_ID = 'dev.hypede.Settings.desktop';
const FILES_APP_ID = 'dev.hypede.Files.desktop';

const MENU_SIDE = {
    bottom: St.Side.BOTTOM,
    top: St.Side.TOP,
    left: St.Side.LEFT,
    right: St.Side.RIGHT,
};

// Разделы «Настроек» HypeDE, которые можно найти прямо из лаунчера
const SETTINGS_PAGES = [
    {id: 'network', icon: 'network-wireless-symbolic',
        name: () => _('Network'), keywords: 'network wifi wi-fi ethernet vpn internet proxy сеть интернет'},
    {id: 'bluetooth', icon: 'bluetooth-active-symbolic',
        name: () => _('Bluetooth'), keywords: 'bluetooth headphones mouse наушники блютуз'},
    {id: 'devices', icon: 'input-mouse-symbolic',
        name: () => _('Device'), keywords: 'device mouse touchpad keyboard display monitor resolution scale sound printer устройство мышь клавиатура экран монитор разрешение масштаб звук принтер'},
    {id: 'personalization', icon: 'preferences-desktop-wallpaper-symbolic',
        name: () => _('Personalization'), keywords: 'wallpaper theme dark light accent font icons cursor обои тема тёмная светлая акцент шрифт значки курсор персонализация'},
    {id: 'shelf', icon: 'view-app-grid-symbolic',
        name: () => _('Shelf and launcher'), keywords: 'shelf panel taskbar dock launcher position autohide полка панель задач лаунчер положение скрывать'},
    {id: 'lockscreen', icon: 'system-lock-screen-symbolic',
        name: () => _('Lock screen'), keywords: 'lock screen clock password блокировка экран часы пароль'},
    {id: 'privacy', icon: 'security-high-symbolic',
        name: () => _('Security and privacy'), keywords: 'privacy security lock screen firewall приватность безопасность блокировка'},
    {id: 'apps', icon: 'view-app-grid-symbolic',
        name: () => _('Apps'), keywords: 'apps default applications autostart flatpak notifications приложения по умолчанию автозапуск уведомления'},
    {id: 'assistant', icon: 'hypede-assistant-symbolic',
        name: () => _('AI assistant'), keywords: 'ai assistant chat claude gemini chatgpt mistral grok deepseek ии помощник нейросеть'},
    {id: 'accessibility', icon: 'org.gnome.Settings-accessibility-symbolic',
        name: () => _('Accessibility'), keywords: 'accessibility zoom contrast screen reader большой текст контраст доступность'},
    {id: 'system', icon: 'preferences-system-symbolic',
        name: () => _('System preferences'), keywords: 'system date time language power users storage services startup система дата время язык питание пользователи хранилище службы автозапуск'},
    {id: 'about', icon: 'help-about-symbolic',
        name: () => _('About HypeDE'), keywords: 'about version system info о системе версия'},
];

function _normalize(text) {
    return text.toLocaleLowerCase().normalize('NFKD').replace(/[̀-ͯ]/g, '');
}

const EN = "qwertyuiop[]asdfghjkl;'zxcvbnm,.`";
const RU = 'йцукенгшщзхъфывапролджэячсмитьбюё';
const UK = "йцукенгшщзхїфівапролджєячсмитьбю'";

// Ничего не нашлось — возможно, набрано не в той раскладке: «ашкуащч» → «firefox»
function _withLayout(text, find) {
    const found = find(text);
    if (found.length || text.length < 3)
        return found;
    return find([...text.toLocaleLowerCase()].map(c => RU[EN.indexOf(c)] ?? EN[RU.indexOf(c)] ?? EN[UK.indexOf(c)] ?? c).join(''));
}

function _launchUri(uri) {
    try {
        Gio.AppInfo.launch_default_for_uri(uri,
            global.create_app_launch_context(0, -1));
    } catch (e) {
        Main.notifyError(_('Could not open'), e.message);
    }
}

function _spawnApp(appId, args) {
    const app = Shell.AppSystem.get_default().lookup_app(appId);
    const exe = app?.get_app_info()?.get_executable();
    Util.spawn([exe ?? appId.replace(/\.desktop$/, ''), ...args]);
}

// Подпись плитки в две строки
export const TileLabel = GObject.registerClass(
class TileLabel extends St.Label {
    _init(text, styleClass = 'hypede-launcher-app-label') {
        super._init({text, style_class: styleClass, x_align: Clutter.ActorAlign.CENTER});
        this.clutter_text.set({
            line_wrap: true,
            line_wrap_mode: Pango.WrapMode.WORD_CHAR,
            line_alignment: Pango.Alignment.CENTER,
            ellipsize: Pango.EllipsizeMode.END,
        });
    }

    // Высота текста целиком
    vfunc_get_preferred_height() {
        const [, natural] = super.vfunc_get_preferred_height(this.get_theme_node().get_width());
        return [natural, natural];
    }
});

// Одна плитка приложения в сетке
const AppTile = GObject.registerClass(
class AppTile extends St.Button {
    _init(app, launcher, iconSize, showLabel) {
        super._init({
            style_class: 'hypede-launcher-app',
            can_focus: true,
            track_hover: true,
            button_mask: PRIMARY_AND_MIDDLE,
            accessible_name: app.get_name(),
            y_align: Clutter.ActorAlign.START,
        });
        this.app = app;
        this._launcher = launcher;
        this._iconSize = iconSize;
        this._delegate = this;

        const box = new St.BoxLayout({
            orientation: Clutter.Orientation.VERTICAL,
            x_align: Clutter.ActorAlign.CENTER,
        });
        this._icon = new St.Bin({
            style_class: 'hypede-launcher-app-icon',
            child: plateIcon(app, iconSize),
            x_align: Clutter.ActorAlign.CENTER,
        });
        box.add_child(this._icon);
        if (showLabel)
            box.add_child(new TileLabel(app.get_name()));
        else
            this.add_style_class_name('no-label');
        this.set_child(box);

        this._draggable = DND.makeDraggable(this, {timeoutThreshold: 200});
        this._draggable.connect('drag-begin', () => this._launcher.close());

        this.connect('clicked', (_b, button) => this._activate(button));
        this.connect('popup-menu', () => this._popupMenu());
        addSecondaryClick(this, () => this._popupMenu());
    }

    getDragActor() {
        return plateIcon(this.app, this._iconSize);
    }

    getDragActorSource() {
        return this._icon;
    }

    _activate(button) {
        const event = Clutter.get_current_event();
        const ctrl = event &&
            (event.get_state() & Clutter.ModifierType.CONTROL_MASK) !== 0;
        if ((ctrl || button === Clutter.BUTTON_MIDDLE) &&
            this.app.can_open_new_window())
            this.app.open_new_window(-1);
        else
            openApp(this.app);
        this._launcher.close();
    }

    _popupMenu() {
        this._launcher.showAppMenu(this, this.app);
    }
});

// Папки режима «По папкам»
const N_ = x => x;
const FOLDERS = [
    [N_('Internet'), ['Network', 'WebBrowser', 'Email', 'Chat', 'InstantMessaging']],
    [N_('Media'), ['AudioVideo', 'Audio', 'Video', 'Player', 'Music']],
    [N_('Graphics'), ['Graphics', 'Photography']],
    [N_('Office'), ['Office', 'TextEditor', 'WordProcessor', 'Spreadsheet']],
    [N_('Development'), ['Development', 'IDE']],
    [N_('Games'), ['Game']],
    [N_('System'), ['System', 'Settings', 'Monitor', 'Security', 'PackageManager', 'HardwareSettings']],
    [N_('Utilities'), []],
];

function folderOf(app) {
    const cats = (app.get_app_info()?.get_categories() ?? '').split(';');
    return (FOLDERS.find(([, keys]) => keys.some(k => cats.includes(k))) ?? FOLDERS[FOLDERS.length - 1])[0];
}

// Папка
const FolderTile = GObject.registerClass(
class FolderTile extends St.Button {
    _init(name, apps, iconSize, showLabel, open) {
        super._init({style_class: 'hypede-launcher-app', can_focus: true, track_hover: true, accessible_name: _(name),
            y_align: Clutter.ActorAlign.START});
        const grid = new St.Widget({style_class: 'hypede-launcher-folder-icon', layout_manager: new Clutter.GridLayout(), width: iconSize, height: iconSize,
            x_align: Clutter.ActorAlign.CENTER});
        const mini = Math.round((iconSize - 16) / 2);
        apps.slice(0, 4).forEach((app, i) => grid.layout_manager.attach(app.create_icon_texture(mini), i % 2, Math.floor(i / 2), 1, 1));
        const box = new St.BoxLayout({orientation: Clutter.Orientation.VERTICAL, x_align: Clutter.ActorAlign.CENTER});
        box.add_child(new St.Bin({style_class: 'hypede-launcher-app-icon', child: grid}));
        if (showLabel)
            box.add_child(new TileLabel(_(name)));
        this.set_child(box);
        this.connect('clicked', () => open(this));
    }
});

// Строка результата поиска
const ResultRow = GObject.registerClass(
class ResultRow extends St.Button {
    _init({icon, gicon, iconName, title, subtitle, activate}) {
        super._init({
            style_class: 'hypede-launcher-result',
            can_focus: true,
            track_hover: true,
            x_expand: true,
            accessible_name: title,
        });
        this._activateFunc = activate;

        const box = new St.BoxLayout({style_class: 'hypede-launcher-result-box', x_expand: true});
        let iconActor = icon;
        if (!iconActor) {
            iconActor = new St.Icon({icon_size: RESULT_ICON_SIZE});
            if (gicon)
                iconActor.gicon = gicon;
            else
                iconActor.icon_name = iconName ?? 'system-search-symbolic';
        }
        box.add_child(new St.Bin({
            style_class: 'hypede-launcher-result-icon',
            child: iconActor,
            y_align: Clutter.ActorAlign.CENTER,
        }));

        const texts = new St.BoxLayout({
            orientation: Clutter.Orientation.VERTICAL,
            y_align: Clutter.ActorAlign.CENTER,
            x_expand: true,
        });
        const titleLabel = new St.Label({text: title, style_class: 'hypede-launcher-result-title'});
        titleLabel.clutter_text.ellipsize = Pango.EllipsizeMode.END;
        texts.add_child(titleLabel);
        if (subtitle) {
            const sub = new St.Label({text: subtitle, style_class: 'hypede-launcher-result-subtitle'});
            sub.clutter_text.ellipsize = Pango.EllipsizeMode.END;
            texts.add_child(sub);
        }
        box.add_child(texts);
        this.set_child(box);

        this.connect('clicked', () => this.activate());
    }

    activate() {
        this._activateFunc();
    }
});

// Раздел выдачи с заголовком
function _section(title) {
    const box = new St.BoxLayout({
        style_class: 'hypede-launcher-section',
        orientation: Clutter.Orientation.VERTICAL,
        x_expand: true,
    });
    if (title) {
        box.add_child(new St.Label({
            text: title,
            style_class: 'hypede-launcher-section-title',
        }));
    }
    return box;
}

// Содержимое лаунчера
const LauncherView = GObject.registerClass(
class LauncherView extends St.BoxLayout {
    _init(launcher, settings) {
        super._init({
            style_class: 'hypede-launcher',
            orientation: Clutter.Orientation.VERTICAL,
        });
        this._launcher = launcher;
        this._settings = settings;
        this._appSystem = Shell.AppSystem.get_default();
        this._appsDirty = true;
        this._results = [];
        this._selected = -1;
        this._fullscreen = false;

        this._entry = new St.Entry({
            style_class: 'hypede-launcher-search',
            hint_text: _('Search your device, apps, settings, web…'),
            can_focus: true,
            x_expand: true,
            primary_icon: new St.Icon({
                icon_name: 'system-search-symbolic',
                style_class: 'hypede-launcher-search-icon',
            }),
        });
        this._askIcon = new St.Icon({
            icon_name: 'hypede-assistant-symbolic',
            style_class: 'hypede-launcher-ask',
            reactive: true,
            track_hover: true,
        });
        this._entry.connect('secondary-icon-clicked', () => this._ask(this._entry.text));
        this._syncAssistant();
        this._entry.clutter_text.connect('text-changed', () => this._onTextChanged());
        this._entry.clutter_text.connect('key-press-event', this._onEntryKeyPress.bind(this));
        this._entry.clutter_text.connect('activate', () => this._activateSelected());
        this._entryBin = new St.Bin({
            style_class: 'hypede-launcher-search-bin',
            child: this._entry,
            x_expand: true,
        });
        this.add_child(this._entryBin);
        this._searchLine = new St.Widget({style_class: 'hypede-launcher-search-line', x_expand: true});
        this.add_child(this._searchLine);

        this._home = new St.BoxLayout({
            style_class: 'hypede-launcher-page',
            orientation: Clutter.Orientation.VERTICAL,
            x_expand: true,
        });
        this._continueSection = _section(_('Continue where you left off'));
        this._continueGrid = new St.Widget({
            style_class: 'hypede-launcher-continue',
            layout_manager: new Clutter.GridLayout({
                column_homogeneous: true,
                column_spacing: 8,
                row_spacing: 8,
            }),
            x_expand: true,
        });
        this._continueSection.add_child(this._continueGrid);
        this._home.add_child(this._continueSection);

        this._recentApps = new St.Widget({
            style_class: 'hypede-launcher-recent-apps',
            layout_manager: new Clutter.GridLayout({column_homogeneous: true}),
            x_expand: true,
        });
        this._home.add_child(this._recentApps);

        this._separator = new St.Widget({style_class: 'hypede-launcher-separator', x_expand: true});
        this._home.add_child(this._separator);

        this._folderHeader = new St.Button({style_class: 'hypede-launcher-folder-header', x_align: Clutter.ActorAlign.START, visible: false});
        this._folderHeader.connect('clicked', () => this._openFolder(null));
        this._home.add_child(this._folderHeader);

        this._grid = new St.Widget({
            style_class: 'hypede-launcher-grid',
            layout_manager: new Clutter.GridLayout({column_homogeneous: true}),
            x_expand: true,
        });
        this._home.add_child(this._grid);

        this._homeScroll = new St.ScrollView({
            style_class: 'hypede-launcher-scroll',
            hscrollbar_policy: St.PolicyType.NEVER,
            vscrollbar_policy: St.PolicyType.AUTOMATIC,
            overlay_scrollbars: true,
            x_expand: true,
            y_expand: true,
            child: this._home,
        });
        this.add_child(this._homeScroll);
        addSecondaryClick(this._homeScroll, () => {
            const [x, y] = global.get_pointer();
            const target = global.stage.get_actor_at_pos(Clutter.PickMode.REACTIVE, x, y);
            for (let a = target; a && a !== this._homeScroll; a = a.get_parent()) {
                if (a instanceof AppTile || a instanceof FolderTile)
                    return;
            }
            this._launcher.showLauncherMenu(x, y);
        });

        this._resultsBox = new St.BoxLayout({
            style_class: 'hypede-launcher-page',
            orientation: Clutter.Orientation.VERTICAL,
            x_expand: true,
        });
        this._resultsScroll = new St.ScrollView({
            style_class: 'hypede-launcher-scroll',
            hscrollbar_policy: St.PolicyType.NEVER,
            vscrollbar_policy: St.PolicyType.AUTOMATIC,
            overlay_scrollbars: true,
            x_expand: true,
            y_expand: true,
            child: this._resultsBox,
            visible: false,
        });
        this.add_child(this._resultsScroll);

        this._appSystem.connectObject('installed-changed',
            () => this._markDirty(), this);
        for (const key of ['launcher-columns', 'launcher-hidden-apps', 'launcher-icon-size',
            'launcher-show-labels', 'launcher-sort', 'launcher-style'])
            this._settings.connectObject(`changed::${key}`, () => this._markDirty(), this);
        this._settings.connectObject('changed::launcher-arrange', () => this._openFolder(null), this);
        this.connect('destroy', () => {
            for (const id of [this._warmId, this._gridChunkId, this._paintTimeout])
                if (id)
                    GLib.source_remove(id);
            this._cancelInstallSearch();
        });
        this._warmLater(3);
    }

    get entry() {
        return this._entry;
    }

    onOpen() {
        this._fullscreen = this._settings.get_string('launcher-style') === 'fullscreen';
        if (this._fullscreen)
            this.add_style_class_name('fullscreen');
        else
            this.remove_style_class_name('fullscreen');
        this._searchLine.visible = !this._fullscreen;

        try {
            this._updateSize();
            if (this._appsDirty || this._gridColumns !== this._metrics().columns || this._orderChanged())
                this._rebuildGrid();
            if (this._recentChanged())
                this._rebuildContinue();
            this._rebuildRecentApps();
            this._layoutForStyle();
            this._homeScroll.vadjustment.value = 0;
        } catch (e) {
            logError(e, 'HypeDE: launcher');
        }
        this._animateIn();
    }

    _markDirty() {
        this._appsDirty = true;
        this._warmLater();
    }

    // Сетку собираем заранее, в простое
    _warmLater(delay = 2) {
        if (this._warmId)
            return;
        this._warmId = GLib.timeout_add_seconds(GLib.PRIORITY_LOW, delay, () => {
            this._warmId = 0;
            if (this._appsDirty && Main.layoutManager.primaryMonitor)
                this._rebuildGrid();
            if (this._recentChanged())
                this._rebuildContinue();
            return GLib.SOURCE_REMOVE;
        });
    }

    _orderChanged() {
        if (this._settings.get_string('launcher-sort') !== 'usage')
            return false;
        return this._allApps().map(a => a.get_id()).join() !== this._gridOrder;
    }

    _recentChanged() {
        const file = Gio.File.new_for_path(GLib.build_filenamev([GLib.get_user_data_dir(), 'recently-used.xbel']));
        let stamp = 'none';
        try {
            stamp = String(file.query_info('time::modified', Gio.FileQueryInfoFlags.NONE, null).get_modification_date_time().to_unix());
        } catch {}
        stamp += `:${this._settings.get_boolean('show-recent-files')}:${this._fullscreen}`;
        if (stamp === this._recentStamp)
            return false;
        this._recentStamp = stamp;
        return true;
    }

    onClosed() {
        this._entry.text = '';
        if (this._folder) {
            this._folder = null;
            this._appsDirty = true;
        }
        this._gesture = false;
    }

    _layoutForStyle() {
        const full = this._fullscreen;
        const align = full ? Clutter.ActorAlign.CENTER : Clutter.ActorAlign.FILL;
        this._entry.x_expand = !full;
        this._entry.x_align = align;
        this._home.x_expand = !full;
        this._home.x_align = align;
        this._resultsBox.x_expand = !full;
        this._resultsBox.x_align = align;
        if (full) {
            const [, gridWidth] = this._grid.get_preferred_width(-1);
            this._continueGrid.width = gridWidth;
            this._resultsBox.width = Math.max(gridWidth, 600);
        } else {
            this._continueGrid.width = -1;
            this._resultsBox.width = -1;
        }
    }

    focusEntry() {
        global.stage.set_key_focus(this._entry);
    }

    // «Спросить Claude»
    _syncAssistant() {
        const assistant = getAssistant();
        const enabled = !!assistant?.enabled;
        this._entry.secondary_icon = enabled ? this._askIcon : null;
        if (enabled)
            this._askIcon.accessible_name = _('Ask %s').format(assistant.providerName);
    }

    _ask(text) {
        this._launcher.close();
        getAssistant()?.ask(text.trim());
    }

    // Появление вместе с пузырём
    _animateIn() {
        const rise = this._fullscreen ? 16 : 8;
        for (const actor of [this._entryBin, this._homeScroll, this._resultsScroll]) {
            actor.remove_all_transitions();
            actor.opacity = 255;
        }
        this.remove_all_transitions();
        this.set_pivot_point(this._fullscreen ? 0.5 : 0.0, this._fullscreen ? 0.5 : 1.0);
        this.opacity = 0;
        this.translation_y = rise;
        this.set_scale(this._fullscreen ? 1.02 : 0.95, this._fullscreen ? 1.02 : 0.95);
        if (this._gesture)
            return;
        if (this._paintId)
            global.stage.disconnect(this._paintId);
        if (this._paintTimeout)
            GLib.source_remove(this._paintTimeout);
        const start = () => {
            if (this._paintId)
                global.stage.disconnect(this._paintId);
            if (this._paintTimeout)
                GLib.source_remove(this._paintTimeout);
            this._paintId = 0;
            this._paintTimeout = 0;
            const duration = this._fullscreen ? 200 : 150;
            this.ease({opacity: 255, translation_y: 0, scale_x: 1, scale_y: 1, duration,
                mode: Clutter.AnimationMode.EASE_OUT_CUBIC});
        };
        this._paintId = global.stage.connect('after-paint', start);
        this._paintTimeout = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 120, () => {
            this._paintTimeout = 0;
            start();
            return GLib.SOURCE_REMOVE;
        });
    }

    // Жест тачпада
    gestureProgress(p) {
        const rise = this._fullscreen ? 16 : 8;
        const from = this._fullscreen ? 1.02 : 0.95;
        p = Math.min(1, Math.max(0, p));
        this.opacity = Math.round(255 * Math.min(1, p * 1.4));
        this.translation_y = rise * (1 - p);
        this.set_scale(from + (1 - from) * p, from + (1 - from) * p);
    }

    gestureEnd(open, onClosed) {
        this._gesture = false;
        // Как в Chrome OS: пузырь открывается за 150 мс, закрывается за 100
        const mode = Clutter.AnimationMode.EASE_OUT_CUBIC;
        if (open) {
            this.ease({opacity: 255, translation_y: 0, scale_x: 1, scale_y: 1, duration: 150, mode});
            return;
        }
        this.ease({opacity: 0, duration: 100, mode, onStopped: onClosed});
    }

    // Место на экране, ширина плитки и число колонок
    _metrics() {
        const area = Main.layoutManager.getWorkAreaForMonitor(Main.layoutManager.primaryIndex);
        const scale = St.ThemeContext.get_for_stage(global.stage).scale_factor;
        const width = area.width / scale;
        const narrow = !this._fullscreen && width <= 1200;
        const tile = this._settings.get_int('launcher-icon-size') + (this._fullscreen ? 80 : narrow ? 54 : 72);
        const fit = Math.floor((this._fullscreen ? width * 0.8 : width - 48) / tile);
        const columns = Math.min(fit, this._fullscreen ? 10 : this._settings.get_int('launcher-columns'));
        return {area, scale, narrow, tile, columns: Math.max(1, columns)};
    }

    _updateSize() {
        const {area, scale, narrow, tile, columns} = this._metrics();
        this[narrow ? 'add_style_class_name' : 'remove_style_class_name']('narrow');
        if (this._fullscreen) {
            this.set_size(area.width, area.height);
        } else {
            this.set_width(Math.max(narrow ? 544 : 648, columns * tile + 32) * scale);
            this.height = Math.min(BUBBLE_MAX_HEIGHT * scale, area.height - 48 * scale);
        }
    }

    // Сетка приложений

    _isHidden(appId) {
        return this._settings.get_strv('launcher-hidden-apps').includes(appId);
    }

    _allApps() {
        const apps = [];
        const seen = new Set();
        for (const info of this._appSystem.get_installed()) {
            if (!info.should_show() || this._isHidden(info.get_id()))
                continue;
            const app = this._appSystem.lookup_app(info.get_id());
            if (!app || seen.has(app.get_id()))
                continue;
            seen.add(app.get_id());
            apps.push(app);
        }
        LauncherView._collator ??= new Intl.Collator(undefined, {sensitivity: 'base', numeric: true});
        const byName = (a, b) => LauncherView._collator.compare(a.get_name(), b.get_name());
        if (this._settings.get_string('launcher-sort') === 'usage') {
            const usage = Shell.AppUsage.get_default();
            apps.sort((a, b) => usage.compare(a.get_id(), b.get_id()) || byName(a, b));
        } else {
            apps.sort(byName);
        }
        return apps;
    }

    // Первые ряды — сразу, остальное
    _rebuildGrid() {
        this._appsDirty = false;
        if (this._gridChunkId)
            GLib.source_remove(this._gridChunkId);
        this._gridChunkId = 0;
        this._grid.destroy_all_children();
        const layout = this._grid.layout_manager;
        const {columns} = this._metrics();
        this._gridColumns = columns;
        const iconSize = this._settings.get_int('launcher-icon-size');
        const showLabels = this._settings.get_boolean('launcher-show-labels');
        const all = this._allApps();
        this._gridOrder = all.map(a => a.get_id()).join();
        const arrange = this._settings.get_boolean('launcher-arrange');
        this._folderHeader.visible = !!this._folder;
        this._folderHeader.label = this._folder ? `‹  ${_(this._folder)}` : '';
        let apps = this._folder ? all.filter(a => folderOf(a) === this._folder) : all;
        if (arrange && !this._folder) {
            const groups = new Map(FOLDERS.map(([name]) => [name, []]));
            for (const app of all)
                groups.get(folderOf(app)).push(app);
            apps = [...groups].flatMap(([name, list]) => list.length > 1 ? [{name, list}] : list);
        }
        const tile = item => item.list
            ? new FolderTile(item.name, item.list, iconSize, showLabels, () => this._openFolder(item.name))
            : new AppTile(item, this._launcher, iconSize, showLabels);
        let i = 0;
        const add = count => {
            for (const end = Math.min(apps.length, i + count); i < end; i++)
                layout.attach(tile(apps[i]), i % columns, Math.floor(i / columns), 1, 1);
            return i < apps.length;
        };
        add(columns * 4);
        for (let c = apps.length; c < columns; c++)
            layout.attach(new St.Widget(), c, 0, 1, 1);
        if (i < apps.length) {
            this._gridChunkId = GLib.idle_add(GLib.PRIORITY_LOW, () => {
                if (add(columns * 2))
                    return GLib.SOURCE_CONTINUE;
                this._gridChunkId = 0;
                return GLib.SOURCE_REMOVE;
            });
        }
    }

    // Открыть папку или вернуться к общему виду
    _openFolder(name) {
        this._folder = name;
        this._rebuildGrid();
        if (!this.mapped)
            return;
        this._grid.get_children().forEach(tile => {
            tile.set_pivot_point(0.5, 0.5);
            tile.set_scale(0.9, 0.9);
            tile.opacity = 0;
            tile.ease({
                opacity: 255,
                scale_x: 1,
                scale_y: 1,
                duration: 200,
                mode: Clutter.AnimationMode.EASE_OUT_CUBIC,
            });
        });
    }

    // Недавние приложения

    _rebuildRecentApps() {
        const usage = Shell.AppUsage.get_default();
        const apps = this._settings.get_boolean('show-recent-files')
            ? usage.get_most_used().filter(app => app.get_app_info()?.should_show() && !this._isHidden(app.get_id()))
                .slice(0, MAX_RECENT_APPS)
            : [];
        const ids = apps.length >= MIN_RECENT_APPS ? apps.map(a => a.get_id()).join() : '';
        const {columns} = this._metrics();
        const iconSize = this._settings.get_int('launcher-icon-size');
        const showLabels = this._settings.get_boolean('launcher-show-labels');
        const key = [ids, columns, iconSize, showLabels].join();
        if (key !== this._recentAppsKey) {
            this._recentAppsKey = key;
            this._recentApps.destroy_all_children();
            if (ids) {
                const layout = this._recentApps.layout_manager;
                apps.slice(0, columns).forEach((app, i) =>
                    layout.attach(new AppTile(app, this._launcher, iconSize, showLabels), i, 0, 1, 1));
                for (let c = apps.length; c < columns; c++)
                    layout.attach(new St.Widget(), c, 0, 1, 1);
            }
        }
        this._recentApps.visible = !!ids;
        this._syncSeparator();
    }

    _syncSeparator() {
        this._separator.visible = this._continueSection.visible || this._recentApps.visible;
    }

    // «Продолжить с того же места»

    _rebuildContinue() {
        this._continueGrid.destroy_all_children();
        const show = this._settings.get_boolean('show-recent-files');
        let files = show ? loadRecentFiles(MAX_CONTINUE_ITEMS) : [];
        if (files.length < (this._fullscreen ? MIN_CONTINUE_ITEMS_FULLSCREEN : MIN_CONTINUE_ITEMS))
            files = [];
        this._continueSection.visible = files.length > 0;
        this._syncSeparator();

        const layout = this._continueGrid.layout_manager;
        const perRow = this._fullscreen ? 4 : 2;
        files.forEach((file, i) => {
            const chip = new St.Button({
                style_class: 'hypede-launcher-chip',
                can_focus: true,
                track_hover: true,
                x_expand: true,
                accessible_name: file.name,
            });
            const box = new St.BoxLayout({
                style_class: 'hypede-launcher-chip-box',
                x_expand: true,
                x_align: Clutter.ActorAlign.START,
            });
            box.add_child(new St.Icon({
                gicon: file.icon,
                icon_size: 20,
                style_class: 'hypede-launcher-chip-icon',
                y_align: Clutter.ActorAlign.CENTER,
            }));
            const texts = new St.BoxLayout({
                orientation: Clutter.Orientation.VERTICAL,
                x_expand: true,
                y_align: Clutter.ActorAlign.CENTER,
            });
            const name = new St.Label({text: file.name, style_class: 'hypede-launcher-chip-title'});
            name.clutter_text.ellipsize = Pango.EllipsizeMode.MIDDLE;
            texts.add_child(name);
            texts.add_child(new St.Label({
                text: describeWhen(file.when),
                style_class: 'hypede-launcher-chip-subtitle',
            }));
            box.add_child(texts);
            chip.set_child(box);
            chip.connect('clicked', () => {
                this._launcher.close();
                _launchUri(file.uri);
            });
            layout.attach(chip, i % perRow, Math.floor(i / perRow), 1, 1);
        });
    }

    // Поиск

    _onTextChanged() {
        const text = this._entry.text.trim();
        const searching = text.length > 0;
        const wasSearching = this._resultsScroll.visible;
        this._homeScroll.visible = !searching;
        this._resultsScroll.visible = searching;
        if (searching)
            this._search(text);
        else
            this._clearResults();

        if (searching !== wasSearching) {
            const page = searching ? this._resultsScroll : this._homeScroll;
            page.opacity = 0;
            page.ease({opacity: 255, duration: 160, mode: Clutter.AnimationMode.EASE_OUT_QUAD});
        }
    }

    _clearResults() {
        this._cancelInstallSearch();
        this._resultsBox.destroy_all_children();
        this._results = [];
        this._selected = -1;
    }

    // Установка программ

    _cancelInstallSearch() {
        if (this._installTimer)
            GLib.source_remove(this._installTimer);
        this._installTimer = 0;
        this._installCancel?.cancel();
        this._installCancel = null;
    }

    // Программы для установки ищутся в фоне и дописываются в выдачу, когда найдутся
    _searchInstall(text) {
        this._cancelInstallSearch();
        if (text.length < 3 || !this._settings.get_strv('launcher-search-providers').includes('install'))
            return;
        const cancellable = this._installCancel = new Gio.Cancellable();
        this._installTimer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 300, () => {
            this._installTimer = 0;
            searchApps(text, cancellable).then(found => {
                if (cancellable.is_cancelled() || this._entry.text.trim() !== text || !found.length)
                    return;
                const section = _section(_('Install'));
                for (const app of found) {
                    section.add_child(this._addResult({
                        gicon: appIcon(app),
                        title: app.name,
                        subtitle: [app.summary, sourceName(app)].filter(Boolean).join(' · '),
                        activate: () => {
                            this._launcher.close();
                            installApp(app);
                        },
                    }));
                }
                const after = this._sections?.get('apps') ?? this._sections?.get('web');
                const children = this._resultsBox.get_children();
                const index = after ? children.indexOf(after) + 1 : children.length;
                this._resultsBox.insert_child_at_index(section, index);
                const selected = this._results[this._selected];
                this._results = this._resultsBox.get_children()
                    .flatMap(child => child.get_children().filter(c => c instanceof ResultRow));
                this._selected = this._results.indexOf(selected);
            }).catch(e => console.warn(`HypeDE: app search: ${e.message}`));
            return GLib.SOURCE_REMOVE;
        });
    }

    _search(text) {
        this._clearResults();
        const providers = this._settings.get_strv('launcher-search-providers');
        providers.unshift('actions');
        providers.push('assistant');
        const sections = new Map();
        for (const provider of providers) {
            const section = this[`_search_${provider}`]?.(text, _normalize(text));
            if (section)
                sections.set(provider, section);
        }
        let order = [...sections.keys()];
        if (sections.has('web') && !sections.has('apps') && !sections.has('settings') &&
            !sections.get('files')?._matches)
            order = ['actions', 'calculator', 'web', ...order.filter(p => !['actions', 'calculator', 'web'].includes(p))];

        this._results = [];
        for (const provider of order) {
            const section = sections.get(provider);
            if (!section)
                continue;
            this._resultsBox.add_child(section);
            this._results.push(...section.get_children().filter(c => c instanceof ResultRow));
        }
        this._sections = sections;
        this._select(0);
        this._searchInstall(text);
    }

    _search_actions(text) {
        const actions = findActions(text);
        if (actions.length === 0)
            return null;
        const section = _section(_('Actions'));
        for (const action of actions) {
            section.add_child(this._addResult({...action, activate: () => {
                this._launcher.close();
                action.activate();
            }}));
        }
        return section;
    }

    // Калькулятор — первым
    _search_calculator(text) {
        if (!looksLikeMath(text))
            return null;
        const value = calculate(text);
        if (value === null)
            return null;
        const section = _section(null);
        section.add_child(this._addResult({
            iconName: 'accessories-calculator-symbolic',
            title: `= ${value}`,
            subtitle: _('Press Enter to copy the result'),
            activate: () => {
                St.Clipboard.get_default().set_text(St.ClipboardType.CLIPBOARD, `${value}`);
                this._launcher.close();
            },
        }));
        return section;
    }

    // Вопрос ИИ-помощнику — последней строкой
    _search_assistant(text) {
        const assistant = getAssistant();
        if (!assistant?.enabled)
            return null;
        const section = _section(null);
        section.add_child(this._addResult({
            iconName: 'hypede-assistant-symbolic',
            title: text,
            subtitle: _('Ask %s').format(assistant.providerName),
            activate: () => this._ask(text),
        }));
        return section;
    }

    _search_apps(text) {
        const apps = [];
        const seen = new Set();
        for (const group of _withLayout(text, t => Shell.AppSystem.search(t))) {
            for (const id of group) {
                const app = this._appSystem.lookup_app(id);
                if (!app || seen.has(id) || !app.get_app_info()?.should_show() || this._isHidden(id))
                    continue;
                seen.add(id);
                apps.push(app);
            }
        }
        if (apps.length === 0)
            return null;
        const section = _section(_('Apps'));
        apps.slice(0, MAX_APP_RESULTS).forEach(app => {
            section.add_child(this._addResult({
                icon: app.create_icon_texture(RESULT_ICON_SIZE),
                title: app.get_name(),
                subtitle: app.get_description() ?? '',
                activate: () => {
                    openApp(app);
                    this._launcher.close();
                },
            }));
        });
        return section;
    }

    _search_settings(_text, query) {
        if (!this._appSystem.lookup_app(SETTINGS_APP_ID))
            return null;
        const pages = _withLayout(query, q => SETTINGS_PAGES.filter(page =>
            _normalize(`${page.name()} ${page.keywords}`).includes(q)));
        if (pages.length === 0)
            return null;
        const section = _section(_('Settings'));
        pages.slice(0, MAX_SETTINGS_RESULTS).forEach(page => {
            section.add_child(this._addResult({
                iconName: page.icon,
                title: page.name(),
                subtitle: _('Settings'),
                activate: () => {
                    this._launcher.close();
                    _spawnApp(SETTINGS_APP_ID, ['--page', page.id]);
                },
            }));
        });
        return section;
    }

    // Файлы
    _search_files(text, query) {
        const seen = new Set();
        const found = [];
        for (const file of loadRecentFiles(MAX_FILE_RESULTS, name => normalizeName(name).includes(query))) {
            if (!seen.has(file.path)) {
                seen.add(file.path);
                found.push({path: file.path, name: file.name, parent: file.parentPath, gicon: file.icon});
            }
        }
        for (const {path, isDir} of getFileIndex().search(query, MAX_FILE_RESULTS * 2)) {
            if (found.length >= MAX_FILE_RESULTS)
                break;
            if (seen.has(path))
                continue;
            seen.add(path);
            const name = GLib.path_get_basename(path);
            const type = isDir ? 'inode/directory' : Gio.content_type_guess(name, null)[0];
            found.push({path, name, parent: GLib.path_get_dirname(path),
                gicon: Gio.content_type_get_symbolic_icon(type)});
        }

        const filesApp = this._appSystem.lookup_app(FILES_APP_ID);
        if (found.length === 0 && !filesApp)
            return null;
        const home = GLib.get_home_dir();
        const section = _section(_('Files'));
        section._matches = found.length;
        for (const file of found) {
            const parent = file.parent === home ? '~'
                : file.parent.startsWith(`${home}/`) ? `~${file.parent.slice(home.length)}` : file.parent;
            section.add_child(this._addResult({
                gicon: file.gicon,
                title: file.name,
                subtitle: parent,
                activate: () => {
                    this._launcher.close();
                    _launchUri(Gio.File.new_for_path(file.path).get_uri());
                },
            }));
        }
        if (filesApp) {
            section.add_child(this._addResult({
                gicon: filesApp.get_icon(),
                title: _('Search for “%s” in Files').format(text),
                subtitle: _('Search in the home folder'),
                activate: () => {
                    this._launcher.close();
                    _spawnApp(FILES_APP_ID, ['--search', text]);
                },
            }));
        }
        return section;
    }

    _search_web(text) {
        const template = this._settings.get_string('web-search-url');
        const url = template.replace('%s', encodeURIComponent(text));
        const browser = Gio.AppInfo.get_default_for_uri_scheme('https');
        let engine = '';
        try {
            engine = GLib.Uri.parse(url, GLib.UriFlags.NONE).get_host() ?? '';
        } catch {
        }
        engine = engine.replace(/^www\./, '').replace(/\.[a-z]+$/, '');
        engine = engine.charAt(0).toUpperCase() + engine.slice(1);
        const section = _section(_('Web'));
        section.add_child(this._addResult({
            gicon: browser?.get_icon() ?? null,
            iconName: 'web-browser-symbolic',
            title: text,
            // Translators: "Search with Google".
            subtitle: engine ? _('Search with %s').format(engine) : _('Search the web'),
            activate: () => {
                this._launcher.close();
                _launchUri(url);
            },
        }));
        return section;
    }

    _addResult(params) {
        return new ResultRow(params);
    }

    _select(index) {
        if (this._results.length === 0) {
            this._selected = -1;
            return;
        }
        index = Math.max(0, Math.min(index, this._results.length - 1));
        this._results[this._selected]?.remove_style_pseudo_class('selected');
        this._selected = index;
        const row = this._results[index];
        row.add_style_pseudo_class('selected');

        const adj = this._resultsScroll.vadjustment;
        const [, y] = row.get_transformed_position();
        const [, boxY] = this._resultsBox.get_transformed_position();
        const top = y - boxY;
        if (top < adj.value)
            adj.value = top;
        else if (top + row.height > adj.value + adj.page_size)
            adj.value = top + row.height - adj.page_size;
    }

    _activateSelected() {
        if (this._entry.text.trim().length === 0)
            return;
        this._results[this._selected]?.activate();
    }

    _onEntryKeyPress(_actor, event) {
        const symbol = event.get_key_symbol();
        const searching = this._entry.text.trim().length > 0;

        if (searching && symbol === Clutter.KEY_Down) {
            this._select(this._selected + 1);
            return Clutter.EVENT_STOP;
        }
        if (searching && symbol === Clutter.KEY_Up) {
            this._select(this._selected - 1);
            return Clutter.EVENT_STOP;
        }
        if (!searching && symbol === Clutter.KEY_Down) {
            const first = this._continueSection.visible
                ? this._continueGrid.get_first_child()
                : this._grid.get_first_child();
            first?.grab_key_focus();
            return Clutter.EVENT_STOP;
        }
        return Clutter.EVENT_PROPAGATE;
    }
});

// Кнопка-кольцо в углу полки
const LauncherButton = GObject.registerClass(
class LauncherButton extends PanelMenu.Button {
    _init(launcher, settings) {
        super._init(0.0, _('Launcher'), false);
        this._launcher = launcher;
        this._settings = settings;
        this.add_style_class_name('hypede-launcher-button');
        this._ring = new St.Widget({
            style_class: 'hypede-launcher-ring',
            y_align: Clutter.ActorAlign.CENTER,
            x_align: Clutter.ActorAlign.CENTER,
        });
        this.add_child(new St.Bin({style_class: 'hypede-launcher-ring-bin', child: this._ring}));

        this.menu.actor.add_style_class_name('hypede-launcher-menu');
        this.menu._boxPointer.setSourceAlignment(0.0);

        this.view = new LauncherView(launcher, settings);
        this.menu.box.add_child(this.view);

        const bin = this.menu._boxPointer.bin;
        bin.set_child(null);
        this._stack = new St.Widget({layout_manager: new Clutter.BinLayout()});
        this._backdrop = new Backdrop();
        this._stack.add_child(this._backdrop);
        this._stack.add_child(this.menu.box);
        for (const coordinate of [Clutter.BindCoordinate.POSITION, Clutter.BindCoordinate.SIZE])
            this._backdrop.add_constraint(new Clutter.BindConstraint({source: this.menu.box, coordinate}));
        bin.set_child(this._stack);
        this.menu._boxPointer.connectObject('notify::allocation', () => this._syncBackdropLater(), this);
        this.connect('destroy', () => {
            if (this._backdropLater)
                global.compositor.get_laters().remove(this._backdropLater);
            this._backdropLater = 0;
        });

        this.menu.connect('open-state-changed', (_menu, open) => {
            if (open)
                this._ring.add_style_pseudo_class('checked');
            else
                this._ring.remove_style_pseudo_class('checked');
            if (open) {
                if (this._settings.get_strv('launcher-search-providers').includes('files')) {
                    GLib.timeout_add(GLib.PRIORITY_LOW, 800, () => {
                        getFileIndex().refresh();
                        return GLib.SOURCE_REMOVE;
                    });
                }
                prefetchActions();
                try {
                    this._prepareOpen();
                    const {uiGroup, keyboardBox} = Main.layoutManager;
                    if (keyboardBox?.get_parent() === uiGroup && this.menu.actor.get_parent() === uiGroup)
                        uiGroup.set_child_above_sibling(keyboardBox, this.menu.actor);
                    this.view._syncAssistant();
                } catch (e) {
                    logError(e, 'HypeDE: launcher');
                }
                this.view.onOpen();
                GLib.idle_add(GLib.PRIORITY_DEFAULT, () => {
                    this.view.focusEntry();
                    return GLib.SOURCE_REMOVE;
                });
            } else {
                this.view.onClosed();
            }
        });
    }

    setShelf(shelf) {
        this._shelf = shelf;
        const side = MENU_SIDE[shelf.position] ?? St.Side.BOTTOM;
        this.menu._arrowSide = side;
        this.menu._boxPointer.updateArrowSide(side);
    }

    _prepareOpen() {
        const boxPointer = this.menu._boxPointer;
        if (this._shelf?.actor)
            boxPointer.setPosition(this._shelf.actor, 0.0);

        const fullscreen = this._settings.get_string('launcher-style') === 'fullscreen';
        if (fullscreen)
            this.menu.actor.add_style_class_name('fullscreen');
        else
            this.menu.actor.remove_style_class_name('fullscreen');

        this._backdrop.visible = blurOn(this._settings, 'launcher-blur');
        this._syncBackdropLater();
    }

    _syncBackdropLater() {
        if (this._backdropLater || !this._backdrop.visible)
            return;
        this._backdropLater = global.compositor.get_laters().add(Meta.LaterType.BEFORE_REDRAW, () => {
            this._backdropLater = 0;
            let radius = 0;
            try {
                radius = this.menu.box.get_theme_node().get_border_radius(St.Corner.TOPLEFT);
            } catch {}
            this._backdrop.setCornerRadius(radius);
            this._backdrop.sync();
            return GLib.SOURCE_REMOVE;
        });
    }
});

export class Launcher {
    constructor(settings) {
        this._settings = settings;
        this._appMenuManager = null;

        this.button = new LauncherButton(this, settings);
        Main.panel.addToStatusArea('hypede-launcher', this.button, 0, 'left');

        global.display.connectObject('notify::focus-window', () => {
            if (global.display.focus_window)
                this.close();
        }, this);
    }

    onShelfChanged(shelf) {
        this.close();
        this.button.setShelf(shelf);
    }

    get isOpen() {
        return this.button.menu.isOpen;
    }

    open(initialText = '') {
        if (Main.sessionMode.isLocked)
            return;
        if (!this.button.menu.isOpen)
            this.button.menu.open(BoxPointer.PopupAnimation.FULL);
        if (initialText) {
            this.button.view.entry.text = initialText;
            this.button.view.entry.clutter_text.set_cursor_position(-1);
        }
    }

    close() {
        this._appMenu?.close();
        if (this.button.menu.isOpen)
            this.button.menu.close(BoxPointer.PopupAnimation.FULL);
    }

    // Жест
    gestureBegin() {
        if (this.isOpen || Main.sessionMode.isLocked)
            return false;
        this.button.view._gesture = true;
        this.open();
        this.button.view.gestureProgress(0);
        return true;
    }

    gestureUpdate(p) {
        this.button.view.gestureProgress(p);
    }

    gestureEnd(open) {
        this.button.view.gestureEnd(open, () => this.close());
    }

    toggle() {
        if (this.button.menu.isOpen)
            this.close();
        else
            this.open();
    }

    showAppMenu(sourceActor, app) {
        const menu = new AppMenu(sourceActor, St.Side.TOP, {
            favoritesSection: true,
            showSingleWindows: true,
        });
        menu.setApp(app);
        menu.connect('menu-closed', () => sourceActor.grab_key_focus());
        this._addUninstall(menu, app);
        this._showMenu(menu);
    }

    // Свободное место лаунчера: папки и порядок, как сортировка в Chrome OS
    showLauncherMenu(x, y) {
        Main.layoutManager.setDummyCursorGeometry(x, y, 0, 0);
        const menu = new PopupMenu.PopupMenu(Main.layoutManager.dummyCursor, 0, St.Side.TOP);
        const folders = new PopupMenu.PopupSwitchMenuItem(_('Arrange apps into folders'),
            this._settings.get_boolean('launcher-arrange'));
        folders.connect('toggled', (_item, on) => this._settings.set_boolean('launcher-arrange', on));
        menu.addMenuItem(folders);
        menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        const sort = this._settings.get_string('launcher-sort');
        for (const [value, label] of [['alphabetical', _('Sort by name')], ['usage', _('Most used first')]]) {
            const item = menu.addAction(label, () => this._settings.set_string('launcher-sort', value));
            item.setOrnament(value === sort ? PopupMenu.Ornament.CHECK : PopupMenu.Ornament.NONE);
        }
        this._showMenu(menu);
    }

    _showMenu(menu) {
        this._appMenu?.destroy();
        this._appMenu = menu;
        Main.uiGroup.add_child(menu.actor);
        this._appMenuManager ??= new PopupMenu.PopupMenuManager(this.button.view);
        this._appMenuManager.addMenu(menu);
        menu.open(BoxPointer.PopupAnimation.FULL);
    }

    // «Удалить», как в лаунчере Chrome OS: пункт появляется, когда понятно, откуда программа
    _addUninstall(menu, app) {
        const separator = new PopupMenu.PopupSeparatorMenuItem();
        const item = menu.addAction(_('Uninstall'), () => {
            uninstallApp(item._target);
            this.close();
        });
        menu.addMenuItem(separator, menu.numMenuItems - 1);
        separator.visible = item.visible = false;
        installedFrom(app).then(target => {
            if (!target || this._appMenu !== menu)
                return;
            item._target = target;
            separator.visible = item.visible = true;
        });
    }

    destroy() {
        destroyFileIndex();
        global.display.disconnectObject(this);
        this._settings.disconnectObject?.(this);
        this._appMenu?.destroy();
        this._appMenu = null;
        this.button.destroy();
        this.button = null;
    }
}
