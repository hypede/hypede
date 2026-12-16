// HypeDE Shell — превращает GNOME Shell в среду с обликом Chrome OS

import GLib from 'gi://GLib';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

import {ExtensionGuard} from './guard.js';
import {BatterySaver} from './battery.js';
import {TaskWatch} from './tasks.js';
import {StyleManager} from './style.js';
import {DecorationSync} from './decoration.js';
import {AppTheme} from './apptheme.js';
import {Shelf} from './shelf.js';
import {Launcher} from './launcher.js';
import {OverviewTweaks} from './overview.js';
import {NotificationTweaks} from './notifications.js';
import {WindowAnimations} from './windows.js';
import {WindowCorners} from './corners.js';
import {LiveWallpaper} from './livewallpaper.js';
import {Desktop} from './desktop.js';
import {Widgets} from './widgets.js';
import {Gestures} from './gestures.js';
import {IslandBridge} from './islandbridge.js';
import {Extras} from './extras.js';
import {HypeFeatures} from './hype.js';
import {KeyboardControl} from './keyboard.js';
import {SettingsLinks} from './settingslinks.js';
import {FocusModes} from './modes.js';
import {SessionKeeper} from './session.js';
import {AutoTiling} from './tiling.js';
import {AdaptiveWallpaper} from './adaptive.js';
import {FileIndexSearch} from './index.js';
import {SnapLayouts} from './snaplayouts.js';
import {ChromeQuickSettings} from './quicksettings.js';
import {MenuBlur} from './menublur.js';
import {TabletMode} from './tablet.js';
import {Snow} from './snow.js';
import {CalendarEvents} from './calendar.js';
import {EdgePanel} from './edgepanel.js';
import {Assistant} from './assistant.js';
import {Greeting} from './greeting.js';
import {LockScreen} from './lockscreen.js';
import {setupLocker} from './locker.js';
import {FirstScale} from './scale.js';
import {OsdBubble} from './osd.js';
import {TrayNotifications} from './traycount.js';
import {BatteryTime} from './batterytime.js';
import {LowBattery} from './lowbattery.js';
import {LoadingIndicators} from './loading.js';

// Запущены ли мы в сеансе HypeDE
function inHypeDESession() {
    return GLib.getenv('HYPEDE_SESSION') === '1' ||
        Main.sessionMode.currentMode.startsWith('hypede');
}

export default class HypeDEShellExtension extends Extension {
    enable() {
        this._settings = this.getSettings();

        if (inHypeDESession()) {
            GLib.unsetenv('MALLOC_ARENA_MAX');
            this._guard = new ExtensionGuard(this.uuid, this.getSettings('dev.hypede.session'));
            setupLocker();
        }

        this._battery = new BatterySaver(this._settings);
        this._style = new StyleManager(this._settings);
        this._decoration = new DecorationSync();
        this._appTheme = new AppTheme();
        this._assistant = new Assistant();
        this._launcher = new Launcher(this._settings);
        this._shelf = new Shelf(this._settings, this._launcher);
        this._island = new IslandBridge(this._settings, this._shelf);
        this._overview = new OverviewTweaks(this._settings, this._launcher);
        this._gestures = new Gestures(this._settings, this._launcher);
        this._notifications = new NotificationTweaks(this._settings);
        this._windows = new WindowAnimations(this._settings);
        this._corners = new WindowCorners(this._settings);
        this._live = new LiveWallpaper(this._settings);
        this._desktop = new Desktop(this._settings);
        this._widgets = new Widgets(this._settings);
        this._extras = new Extras(this._settings);
        this._edge = new EdgePanel(this._settings, this._extras);
        this._hype = new HypeFeatures(this._settings);
        this._keyboard = new KeyboardControl(this._settings, this._shelf);
        this._tiling = new AutoTiling(this._settings);
        this._adaptive = new AdaptiveWallpaper(this._settings);
        this._index = new FileIndexSearch(this._settings);
        this._snap = new SnapLayouts(this._settings);
        this._modes = new FocusModes(this._settings);
        this._session = new SessionKeeper(this._settings);
        this._quickSettings = new ChromeQuickSettings(this._settings);
        this._settingsLinks = new SettingsLinks();
        this._menuBlur = new MenuBlur(this._settings);
        this._tablet = new TabletMode(this._settings);
        this._snow = new Snow(this._settings);
        this._calendarEvents = new CalendarEvents(this._settings);
        this._lock = new LockScreen(this._settings, this._shelf);
        this._tasks = new TaskWatch(this._settings);
        this._osd = new OsdBubble(this._settings, this._shelf);
        this._trayCount = new TrayNotifications();
        this._batteryTime = new BatteryTime();
        this._lowBattery = new LowBattery(this._settings);
        this._loading = new LoadingIndicators(this._settings);
        if (inHypeDESession()) {
            this._scale = new FirstScale(this._settings);
            this._greeting = new Greeting(this._settings);
        }
    }

    disable() {
        for (const part of ['_greeting', '_scale', '_loading', '_lowBattery', '_batteryTime', '_trayCount', '_osd', '_tasks', '_lock', '_calendarEvents', '_snow', '_tablet', '_menuBlur', '_settingsLinks', '_quickSettings', '_session', '_modes', '_index', '_adaptive', '_snap', '_tiling', '_keyboard', '_hype', '_edge', '_extras', '_widgets', '_desktop', '_live', '_corners', '_windows', '_notifications', '_gestures', '_overview',
            '_island', '_shelf', '_launcher', '_assistant', '_style', '_appTheme', '_decoration', '_battery', '_guard']) {
            this[part]?.destroy();
            this[part] = null;
        }
        this._settings = null;
    }
}
