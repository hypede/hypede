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
import {ConnectShortcut} from './connect.js';
import {TabletMode} from './tablet.js';
import {Snow} from './snow.js';
import {NewYear} from './newyear.js';
import {CalendarEvents, CalendarLook} from './calendar.js';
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
import {DesktopHints} from './hints.js';
import {Parts} from './safe.js';

// Запущены ли мы в сеансе HypeDE
function inHypeDESession() {
    return GLib.getenv('HYPEDE_SESSION') === '1' ||
        Main.sessionMode.currentMode.startsWith('hypede');
}

export default class HypeDEShellExtension extends Extension {
    enable() {
        const s = this._settings = this.getSettings();
        const session = inHypeDESession();
        if (session)
            GLib.unsetenv('MALLOC_ARENA_MAX');

        this._parts = new Parts(this);
        this._parts.start([
            ['_guard', session && (() => new ExtensionGuard(this.uuid, this.getSettings('dev.hypede.session')))],
            ['_locker', session && (() => setupLocker())],
            ['_battery', () => new BatterySaver(s)],
            ['_style', () => new StyleManager(s)],
            ['_decoration', () => new DecorationSync()],
            ['_appTheme', () => new AppTheme()],
            ['_assistant', () => new Assistant()],
            ['_launcher', () => new Launcher(s)],
            ['_shelf', () => new Shelf(s, this._launcher)],
            ['_island', () => new IslandBridge(s, this._shelf)],
            ['_overview', () => new OverviewTweaks(s, this._launcher)],
            ['_gestures', () => new Gestures(s, this._launcher)],
            ['_notifications', () => new NotificationTweaks(s)],
            ['_windows', () => new WindowAnimations(s)],
            ['_corners', () => new WindowCorners(s)],
            ['_live', () => new LiveWallpaper(s)],
            ['_desktop', () => new Desktop(s)],
            ['_widgets', () => new Widgets(s)],
            ['_extras', () => new Extras(s)],
            ['_edge', () => new EdgePanel(s, this._extras)],
            ['_hype', () => new HypeFeatures(s)],
            ['_keyboard', () => new KeyboardControl(s, this._shelf)],
            ['_tiling', () => new AutoTiling(s)],
            ['_adaptive', () => new AdaptiveWallpaper(s)],
            ['_index', () => new FileIndexSearch(s)],
            ['_snap', () => new SnapLayouts(s)],
            ['_modes', () => new FocusModes(s)],
            ['_session', () => new SessionKeeper(s)],
            ['_quickSettings', () => new ChromeQuickSettings(s)],
            ['_settingsLinks', () => new SettingsLinks()],
            ['_menuBlur', () => new MenuBlur(s)],
            ['_connectShortcut', () => new ConnectShortcut()],
            ['_tablet', () => new TabletMode(s)],
            ['_snow', () => new Snow(s)],
            ['_newYear', () => new NewYear(s)],
            ['_calendarEvents', () => new CalendarEvents(s)],
            ['_calendarLook', () => new CalendarLook()],
            ['_lock', () => new LockScreen(s, this._shelf)],
            ['_tasks', () => new TaskWatch(s)],
            ['_osd', () => new OsdBubble(s, this._shelf)],
            ['_trayCount', () => new TrayNotifications()],
            ['_batteryTime', () => new BatteryTime()],
            ['_lowBattery', () => new LowBattery(s)],
            ['_loading', () => new LoadingIndicators(s)],
            ['_hints', () => new DesktopHints(s)],
            ['_scale', session && (() => new FirstScale(s))],
            ['_greeting', session && (() => new Greeting(s))],
        ]);
    }

    disable() {
        this._parts?.destroy();
        this._parts = null;
        this._settings = null;
    }
}
