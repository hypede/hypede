//! Сведения о системе и переключатели, которым не нужен целый модуль KDE.

use std::{cell::RefCell, collections::HashMap, env, fs, io, pin::Pin, process::Output, thread, time::Duration};

use cxx_qt::{CxxQtThread, CxxQtType, Threading};
use cxx_qt_lib::{QString, QStringList, QTimeZone, QUrl};
use gio::glib;
use zbus::{Connection, OwnedVariant, Proxy, block_on, export::ordered_stream::OrderedStreamExt, proxy::MethodFlags};

use crate::{
    HYPEDE_RELEASE,
    account::{UserProxy, current_user},
    apps::{self, App},
    dconf,
    files::{self, DATA_DIR, file_url, local_path, qstring, strings},
    process, qt, storage, themes,
    values::{List, Map, list, map, text, tr, value},
};

#[cxx_qt::bridge]
pub mod qobject {
    unsafe extern "C++" {
        include!("cxx-qt-lib/qstring.h");
        type QString = cxx_qt_lib::QString;
        include!("cxx-qt-lib/qstringlist.h");
        type QStringList = cxx_qt_lib::QStringList;
        include!("cxx-qt-lib/qurl.h");
        type QUrl = cxx_qt_lib::QUrl;
        include!("cxx-qt-lib/core/qlist/qlist_QVariant.h");
        type QList_QVariant = cxx_qt_lib::QList<cxx_qt_lib::QVariant>;
        include!("cxx-qt-lib/core/qmap/qmap_QString_QVariant.h");
        type QMap_QString_QVariant = cxx_qt_lib::QMap<cxx_qt_lib::QMapPair_QString_QVariant>;
    }

    extern "RustQt" {
        #[qobject]
        #[qml_element]
        #[qml_singleton]
        #[qproperty(QString, app_version, cxx_name = "appVersion", READ, CONSTANT)]
        #[qproperty(QString, os_name, cxx_name = "osName", READ, CONSTANT)]
        #[qproperty(QString, os_logo, cxx_name = "osLogo", READ, CONSTANT)]
        #[qproperty(QString, kernel, READ, CONSTANT)]
        #[qproperty(QString, hostname, READ, CONSTANT)]
        #[qproperty(QString, qt_version, cxx_name = "qtVersion", READ, CONSTANT)]
        #[qproperty(QString, kf_version, cxx_name = "kfVersion", READ, CONSTANT)]
        #[qproperty(QString, shell_version, cxx_name = "shellVersion", READ, NOTIFY = shell_version_changed)]
        #[qproperty(bool, power_profiles_available, cxx_name = "powerProfilesAvailable", READ, NOTIFY = power_changed)]
        #[qproperty(QStringList, power_profiles, cxx_name = "powerProfiles", READ, NOTIFY = power_changed)]
        #[qproperty(QString, power_profile, cxx_name = "powerProfile", READ, WRITE = set_power_profile, NOTIFY = power_changed)]
        #[qproperty(bool, wifi_available, cxx_name = "wifiAvailable", READ, NOTIFY = wifi_changed)]
        #[qproperty(bool, wifi_enabled, cxx_name = "wifiEnabled", READ, WRITE = set_wifi_enabled, NOTIFY = wifi_changed)]
        #[qproperty(bool, in_hypede, cxx_name = "inHypeDE", READ, CONSTANT)]
        #[qproperty(QString, language, READ, WRITE = set_language, NOTIFY = language_changed)]
        #[qproperty(QString, timezone, READ, NOTIFY = time_changed)]
        #[qproperty(bool, ntp_available, cxx_name = "ntpAvailable", READ, NOTIFY = time_changed)]
        #[qproperty(bool, ntp, READ, WRITE = set_ntp, NOTIFY = time_changed)]
        type System = super::SystemRust;

        #[qsignal]
        #[cxx_name = "shellVersionChanged"]
        fn shell_version_changed(self: Pin<&mut System>);
        #[qsignal]
        #[cxx_name = "adminFinished"]
        fn admin_finished(self: Pin<&mut System>, action: &QString, ok: bool);
        #[qsignal]
        #[cxx_name = "processFinished"]
        fn process_finished(self: Pin<&mut System>, tag: &QString, ok: bool, out: &QString, err: &QString);
        #[qsignal]
        #[cxx_name = "powerChanged"]
        fn power_changed(self: Pin<&mut System>);
        #[qsignal]
        #[cxx_name = "wifiChanged"]
        fn wifi_changed(self: Pin<&mut System>);
        #[qsignal]
        #[cxx_name = "timeChanged"]
        fn time_changed(self: Pin<&mut System>);
        #[qsignal]
        #[cxx_name = "languageChanged"]
        fn language_changed(self: Pin<&mut System>);

        #[cxx_name = "setPowerProfile"]
        fn set_power_profile(self: Pin<&mut System>, profile: QString);
        #[cxx_name = "setWifiEnabled"]
        fn set_wifi_enabled(self: Pin<&mut System>, enabled: bool);
        #[cxx_name = "setNtp"]
        fn set_ntp(self: Pin<&mut System>, enabled: bool);
        /// Язык сеанса: применяется при следующем входе
        #[cxx_name = "setLanguage"]
        fn set_language(self: Pin<&mut System>, language: QString);

        // Программы

        #[qinvokable]
        #[cxx_name = "hasProgram"]
        fn has_program(self: &System, name: &QString) -> bool;
        #[qinvokable]
        fn run(self: &System, argv: &QStringList) -> bool;
        /// Запустить и дождаться
        #[qinvokable]
        #[cxx_name = "runSync"]
        fn run_sync(self: &System, argv: &QStringList) -> QMap_QString_QVariant;
        #[qinvokable]
        #[cxx_name = "runAsync"]
        fn run_async(self: &System, argv: &QStringList, tag: &QString);
        /// hypede-admin от имени администратора
        #[qinvokable]
        fn admin(self: &System, args: &QStringList);
        #[qinvokable]
        #[cxx_name = "openUrl"]
        fn open_url(self: &System, url: &QString) -> bool;
        #[qinvokable]
        #[cxx_name = "installedApps"]
        fn installed_apps(self: &System) -> QList_QVariant;
        #[qinvokable]
        #[cxx_name = "autostartEntries"]
        fn autostart_entries(self: &System) -> QList_QVariant;

        // Файлы

        /// Символьный значок из темы HypeDE
        #[qinvokable]
        #[cxx_name = "iconSource"]
        fn icon_source(self: &System, name: &QString) -> QString;
        /// Файл из данных HypeDE
        #[qinvokable]
        #[cxx_name = "dataUrl"]
        fn data_url(self: &System, relative: &QString) -> QString;
        #[qinvokable]
        fn wallpapers(self: &System) -> QStringList;
        #[qinvokable]
        #[cxx_name = "addWallpaper"]
        fn add_wallpaper(self: &System, file: &QUrl) -> QString;
        #[qinvokable]
        #[cxx_name = "isUserWallpaper"]
        fn is_user_wallpaper(self: &System, path: &QString) -> bool;
        #[qinvokable]
        #[cxx_name = "removeWallpaper"]
        fn remove_wallpaper(self: &System, path: &QString) -> bool;
        #[qinvokable]
        #[cxx_name = "clearRecentFiles"]
        fn clear_recent_files(self: &System) -> bool;
        #[qinvokable]
        fn storage(self: &System) -> QList_QVariant;
        #[qinvokable]
        #[cxx_name = "formatSize"]
        fn format_size(self: &System, bytes: f64) -> QString;
        #[qinvokable]
        #[cxx_name = "emptyTrash"]
        fn empty_trash(self: &System) -> bool;

        // Язык

        #[qinvokable]
        fn locales(self: &System) -> QStringList;
        #[qinvokable]
        #[cxx_name = "localeName"]
        fn locale_name(self: &System, code: &QString) -> QString;
        #[qinvokable]
        #[cxx_name = "formatSample"]
        fn format_sample(self: &System, code: &QString) -> QString;

        // Оформление и вход в систему

        #[qinvokable]
        #[cxx_name = "fontFamilies"]
        fn font_families(self: &System) -> QStringList;
        #[qinvokable]
        #[cxx_name = "iconThemes"]
        fn icon_themes(self: &System) -> QStringList;
        #[qinvokable]
        #[cxx_name = "cursorThemes"]
        fn cursor_themes(self: &System) -> QStringList;
        #[qinvokable]
        #[cxx_name = "soundThemes"]
        fn sound_themes(self: &System) -> QStringList;
        #[qinvokable]
        #[cxx_name = "gtkThemes"]
        fn gtk_themes(self: &System) -> QStringList;
        #[qinvokable]
        #[cxx_name = "plymouthThemes"]
        fn plymouth_themes(self: &System) -> QStringList;
        #[qinvokable]
        #[cxx_name = "plymouthTheme"]
        fn plymouth_theme(self: &System) -> QString;
        #[qinvokable]
        #[cxx_name = "displayManager"]
        fn display_manager(self: &System) -> QString;
        #[qinvokable]
        #[cxx_name = "autologinUser"]
        fn autologin_user(self: &System) -> QString;
        #[qinvokable]
        #[cxx_name = "userName"]
        fn user_name(self: &System) -> QString;

        // Конфигурация HypeDE

        #[qinvokable]
        #[cxx_name = "importFromGnome"]
        fn import_from_gnome(self: &System) -> bool;
        #[qinvokable]
        #[cxx_name = "exportConfig"]
        fn export_config(self: &System, file: &QUrl) -> bool;
        #[qinvokable]
        #[cxx_name = "importConfig"]
        fn import_config(self: &System, file: &QUrl) -> bool;
        #[qinvokable]
        #[cxx_name = "resetConfig"]
        fn reset_config(self: &System) -> bool;
        #[qinvokable]
        #[cxx_name = "defaultExportPath"]
        fn default_export_path(self: &System) -> QString;
    }

    impl cxx_qt::Threading for System {}
    impl cxx_qt::Initialize for System {}
}

use qobject::System;

/// Адрес интерфейса на системной шине.
#[derive(Clone, Copy)]
struct Service {
    name: &'static str,
    path: &'static str,
}

const POWER: [Service; 2] = [
    Service { name: "org.freedesktop.UPower.PowerProfiles", path: "/org/freedesktop/UPower/PowerProfiles" },
    Service { name: "net.hadess.PowerProfiles", path: "/net/hadess/PowerProfiles" },
];
const NETWORK: Service = Service { name: "org.freedesktop.NetworkManager", path: "/org/freedesktop/NetworkManager" };
const TIME: Service = Service { name: "org.freedesktop.timedate1", path: "/org/freedesktop/timedate1" };

pub struct SystemRust {
    app_version: QString,
    os_name: QString,
    os_logo: QString,
    kernel: QString,
    hostname: QString,
    qt_version: QString,
    kf_version: QString,
    shell_version: QString,
    power_profiles_available: bool,
    power_profiles: QStringList,
    power_profile: QString,
    wifi_available: bool,
    wifi_enabled: bool,
    in_hypede: bool,
    language: QString,
    timezone: QString,
    ntp_available: bool,
    ntp: bool,
    bus: Option<Connection>,
    power: Option<Service>,
    user: Option<UserProxy<'static>>,
    icons: RefCell<HashMap<String, QString>>,
}

impl Default for SystemRust {
    fn default() -> Self {
        let os = os_release();
        let os = |key: &str, default: &str| QString::from(os.get(key).map_or(default, String::as_str));
        let uname = rustix::system::uname();
        Self {
            app_version: QString::from(HYPEDE_RELEASE),
            os_name: os("PRETTY_NAME", "Linux"),
            os_logo: os("LOGO", "distributor-logo"),
            kernel: QString::from(&*uname.release().to_string_lossy()),
            hostname: QString::from(&*uname.nodename().to_string_lossy()),
            qt_version: qt::qt_version(),
            kf_version: qt::kf_version(),
            shell_version: QString::default(),
            power_profiles_available: false,
            power_profiles: QStringList::default(),
            power_profile: QString::default(),
            wifi_available: false,
            wifi_enabled: false,
            in_hypede: env::var("DCONF_PROFILE").is_ok_and(|profile| profile == "hypede"),
            language: QString::default(),
            timezone: QString::from(&*String::from_utf8_lossy(QTimeZone::system_time_zone_id().as_slice())),
            ntp_available: false,
            ntp: false,
            bus: None,
            power: None,
            user: None,
            icons: RefCell::default(),
        }
    }
}

fn os_release() -> HashMap<String, String> {
    let read = |path| fs::read_to_string(path).ok();
    parse_os_release(&read("/etc/os-release").or_else(|| read("/usr/lib/os-release")).unwrap_or_default())
}

fn parse_os_release(text: &str) -> HashMap<String, String> {
    let pair = |line: &str| {
        let (key, value) = line.trim().split_once('=')?;
        let value = value.strip_prefix('"').and_then(|v| v.strip_suffix('"')).unwrap_or(value);
        Some((key.to_owned(), value.to_owned()))
    };
    text.lines().filter_map(pair).collect()
}

type Qt = CxxQtThread<System>;

impl cxx_qt::Initialize for System {
    fn initialize(self: Pin<&mut Self>) {
        let qt = self.qt_thread();
        thread::spawn({
            let qt = qt.clone();
            move || block_on(read_shell_version(qt))
        });
        thread::spawn(move || {
            let Ok(bus) = block_on(Connection::system()) else { return };
            let own = bus.clone();
            let _ = qt.queue(move |system| system.rust_mut().bus = Some(own));
            thread::scope(|scope| {
                scope.spawn(|| block_on(watch_power(&bus, &qt)));
                scope.spawn(|| block_on(watch_wifi(&bus, &qt)));
                scope.spawn(|| block_on(watch_time(&bus, &qt)));
                scope.spawn(|| block_on(read_language(&bus, &qt)));
            });
        });
    }
}

// Фоновые потоки

/// Читает состояние службы сразу и после каждого изменения её свойств. Службы нет — выходит.
async fn follow<T: Send + 'static>(
    bus: &Connection,
    qt: &Qt,
    service: Service,
    read: impl AsyncFn(&Proxy<'_>) -> zbus::Result<T>,
    show: fn(Pin<&mut System>, T),
) -> zbus::Result<()> {
    let proxy = proxy(bus, service).await?;
    let properties = Proxy::new(bus, service.name, service.path, "org.freedesktop.DBus.Properties").await?;
    let mut changes = properties.receive_signal_with_args("PropertiesChanged", &[(0, service.name)]).await?;
    let mut state = Some(read(&proxy).await?);
    loop {
        if let Some(state) = state.take()
            && qt.queue(move |system| show(system, state)).is_err()
        {
            return Ok(());
        }
        if changes.next().await.is_none() {
            return Ok(());
        }
        state = read(&proxy).await.ok();
    }
}

async fn proxy(bus: &Connection, service: Service) -> zbus::Result<Proxy<'static>> {
    zbus::proxy::Builder::new(bus)
        .destination(service.name)
        .path(service.path)
        .interface(service.name)
        .cache_properties(zbus::proxy::CacheProperties::No)
        .build()
        .await
}

async fn read_shell_version(qt: Qt) -> zbus::Result<()> {
    let bus = Connection::session().await?;
    let shell = proxy(&bus, Service { name: "org.gnome.Shell", path: "/org/gnome/Shell" }).await?;
    let version: String = shell.get_property("ShellVersion").await?;
    let _ = qt.queue(move |mut system| {
        system.as_mut().rust_mut().shell_version = QString::from(&version);
        system.shell_version_changed();
    });
    Ok(())
}

async fn watch_power(bus: &Connection, qt: &Qt) {
    for service in POWER {
        let read = async |proxy: &Proxy<'_>| {
            let active: String = proxy.get_property("ActiveProfile").await?;
            let profiles: Vec<HashMap<String, OwnedVariant>> = proxy.get_property("Profiles").await?;
            Ok((service, active, profile_names(profiles)))
        };
        let shown = follow(bus, qt, service, read, |mut system, (service, active, profiles)| {
            let mut this = system.as_mut().rust_mut();
            this.power = Some(service);
            this.power_profiles_available = true;
            this.power_profile = QString::from(&active);
            this.power_profiles = strings(profiles);
            system.power_changed();
        });
        if shown.await.is_ok() {
            return;
        }
    }
}

fn profile_names(profiles: Vec<HashMap<String, OwnedVariant>>) -> Vec<String> {
    profiles.into_iter().filter_map(|mut profile| profile.remove("Profile")?.try_into().ok()).collect()
}

async fn watch_wifi(bus: &Connection, qt: &Qt) -> zbus::Result<()> {
    let read = async |proxy: &Proxy<'_>| {
        let enabled: bool = proxy.get_property("WirelessEnabled").await?;
        Ok((enabled, proxy.get_property("WirelessHardwareEnabled").await.unwrap_or(false)))
    };
    follow(bus, qt, NETWORK, read, |mut system, (enabled, available)| {
        let mut this = system.as_mut().rust_mut();
        if (this.wifi_enabled, this.wifi_available) != (enabled, available) {
            (this.wifi_enabled, this.wifi_available) = (enabled, available);
            system.wifi_changed();
        }
    })
    .await
}

async fn watch_time(bus: &Connection, qt: &Qt) -> zbus::Result<()> {
    let read = async |proxy: &Proxy<'_>| {
        let zone: String = proxy.get_property("Timezone").await?;
        let can_ntp = proxy.get_property("CanNTP").await.unwrap_or(false);
        Ok((zone, can_ntp, proxy.get_property("NTP").await.unwrap_or(false)))
    };
    follow(bus, qt, TIME, read, |mut system, (zone, can_ntp, ntp)| {
        let mut this = system.as_mut().rust_mut();
        this.timezone = QString::from(&zone);
        (this.ntp_available, this.ntp) = (can_ntp, ntp);
        system.time_changed();
    })
    .await
}

async fn read_language(bus: &Connection, qt: &Qt) -> zbus::Result<()> {
    let user = current_user(bus).await?;
    let language = user.language().await.unwrap_or_default();
    let _ = qt.queue(move |mut system| {
        let mut this = system.as_mut().rust_mut();
        this.language = QString::from(&language);
        this.user = Some(user);
        system.language_changed();
    });
    Ok(())
}

/// Вызов, на который может понадобиться разрешение polkit. Итог придёт сигналом службы.
fn call(
    bus: &Connection,
    service: Service,
    interface: &'static str,
    method: &'static str,
    body: impl zbus::export::serde::Serialize + zbus::DynamicType + Send + 'static,
) {
    let bus = bus.clone();
    thread::spawn(move || {
        let result: zbus::Result<Option<()>> = block_on(async {
            let proxy = Proxy::new(&bus, service.name, service.path, interface).await?;
            proxy.call_with_flags(method, MethodFlags::ALLOW_INTERACTIVE_AUTH, &body).await
        });
        if let Err(error) = result {
            eprintln!("hypede-settings: {interface}.{method}: {error}");
        }
    });
}

impl System {
    fn set_property(&self, service: Service, name: &'static str, value: OwnedVariant) {
        if let Some(bus) = &self.bus {
            call(bus, service, "org.freedesktop.DBus.Properties", "Set", (service.name, name, value));
        }
    }

    fn set_power_profile(mut self: Pin<&mut Self>, profile: QString) {
        let Some(service) = self.power.filter(|_| profile != self.power_profile) else { return };
        self.set_property(service, "ActiveProfile", zbus::Str::from(profile.to_string()).into());
        self.as_mut().rust_mut().power_profile = profile;
        self.power_changed();
    }

    fn set_wifi_enabled(mut self: Pin<&mut Self>, enabled: bool) {
        if !self.wifi_available || enabled == self.wifi_enabled {
            return;
        }
        self.set_property(NETWORK, "WirelessEnabled", enabled.into());
        self.as_mut().rust_mut().wifi_enabled = enabled;
        self.wifi_changed();
    }

    fn set_ntp(mut self: Pin<&mut Self>, enabled: bool) {
        if !self.ntp_available || enabled == self.ntp {
            return;
        }
        if let Some(bus) = &self.bus {
            call(bus, TIME, TIME.name, "SetNTP", (enabled, true));
        }
        self.as_mut().rust_mut().ntp = enabled;
        self.time_changed();
    }

    fn set_language(mut self: Pin<&mut Self>, language: QString) {
        let Some(user) = self.user.clone().filter(|_| language != self.language) else { return };
        let code = language.to_string();
        thread::spawn(move || block_on(user.set_language(&code)));
        self.as_mut().rust_mut().language = language;
        self.language_changed();
    }

    // Программы

    fn has_program(&self, name: &QString) -> bool {
        glib::find_program_in_path(name.to_string()).is_some()
    }

    fn run(&self, argv: &QStringList) -> bool {
        process::command(&args(argv)).is_some_and(process::detach)
    }

    fn run_sync(&self, argv: &QStringList) -> Map {
        let result = process::command(&args(argv)).map(|c| process::run(c, Vec::new(), Duration::from_secs(30)));
        let (ok, out, err) = result.map(summary).unwrap_or_default();
        let mut result = Map::default();
        result.insert(QString::from("ok"), value(ok));
        result.insert(QString::from("out"), text(&out));
        result.insert(QString::from("err"), text(&err));
        result
    }

    fn run_async(&self, argv: &QStringList, tag: &QString) {
        let Some(mut command) = process::command(&args(argv)) else { return };
        let (qt, tag) = (self.qt_thread(), tag.clone());
        thread::spawn(move || {
            let (ok, out, err) = summary(command.output());
            let _ = qt.queue(move |system| {
                system.process_finished(&tag, ok, &QString::from(&out), &QString::from(&err));
            });
        });
    }

    fn admin(&self, arguments: &QStringList) {
        let arguments = args(arguments);
        let action = QString::from(arguments.first().map_or("", String::as_str));
        let mut command = std::process::Command::new("pkexec");
        command.arg(concat!(env!("HYPEDE_LIBEXECDIR"), "/hypede-admin")).args(arguments);
        let qt = self.qt_thread();
        thread::spawn(move || {
            let ok = command.output().is_ok_and(|output| output.status.success());
            let _ = qt.queue(move |system| system.admin_finished(&action, ok));
        });
    }

    fn open_url(&self, url: &QString) -> bool {
        qt::open_url(&QUrl::from(url))
    }

    fn installed_apps(&self) -> List {
        let entry = |app: App| {
            map([
                ("id", text(&app.id)),
                ("name", text(&app.name)),
                ("icon", text(&app.icon)),
                ("comment", text(&app.comment)),
            ])
        };
        list(apps::installed(&qt::current_locale().to_string()).into_iter().map(entry))
    }

    fn autostart_entries(&self) -> List {
        let entry = |app: App| {
            map([
                ("id", text(&app.id)),
                ("name", text(&app.name)),
                ("icon", text(&app.icon)),
                ("comment", text(&app.comment)),
                ("system", value(app.system)),
            ])
        };
        list(apps::autostart(&qt::current_locale().to_string()).into_iter().map(entry))
    }

    // Файлы

    fn icon_source(&self, name: &QString) -> QString {
        let find = |name: &str| {
            let file = format!("icons/HypeDE/symbolic/{name}.svg");
            let path = files::data_dirs().map(|dir| dir.join(&file)).find(|path| path.exists());
            path.map_or_else(|| QString::from(name), |path| file_url(&path))
        };
        let name = name.to_string();
        self.icons.borrow_mut().entry(name).or_insert_with_key(|name| find(name)).clone()
    }

    fn data_url(&self, relative: &QString) -> QString {
        let path = std::path::Path::new(DATA_DIR).join(relative.to_string());
        if path.exists() { file_url(&path) } else { QString::default() }
    }

    fn wallpapers(&self) -> QStringList {
        strings(files::wallpapers().iter().map(|path| path.to_string_lossy()))
    }

    fn add_wallpaper(&self, file: &QUrl) -> QString {
        files::add_wallpaper(&local_path(file)).map(|path| qstring(&path)).unwrap_or_default()
    }

    fn is_user_wallpaper(&self, path: &QString) -> bool {
        files::is_user_wallpaper(path.to_string().as_ref())
    }

    fn remove_wallpaper(&self, path: &QString) -> bool {
        self.is_user_wallpaper(path) && fs::remove_file(path.to_string()).is_ok()
    }

    fn clear_recent_files(&self) -> bool {
        const EMPTY: &str = r#"<?xml version="1.0" encoding="UTF-8"?>
<xbel version="1.0" xmlns:bookmark="http://www.freedesktop.org/standards/desktop-bookmarks" xmlns:mime="http://www.freedesktop.org/standards/shared-mime-info"></xbel>
"#;
        fs::write(glib::user_data_dir().join("recently-used.xbel"), EMPTY).is_ok()
    }

    fn storage(&self) -> List {
        let home = glib::home_dir();
        list(storage::volumes().into_iter().map(|volume| {
            let name = match volume.path.as_str() {
                "/" => tr("System", "System"),
                path if path == "/home" || home == *path => tr("System", "Home"),
                _ => QString::from(&volume.name),
            };
            map([
                ("name", value(name)),
                ("path", text(&volume.path)),
                ("total", value(volume.total as f64)),
                ("free", value(volume.free as f64)),
            ])
        }))
    }

    fn format_size(&self, bytes: f64) -> QString {
        qt::format_size(bytes as i64)
    }

    fn empty_trash(&self) -> bool {
        std::process::Command::new("gio").args(["trash", "--empty"]).status().is_ok_and(|status| status.success())
    }

    // Язык

    fn locales(&self) -> QStringList {
        let output = std::process::Command::new("locale").arg("-a").output();
        strings(output.map(|output| parse_locales(&String::from_utf8_lossy(&output.stdout))).unwrap_or_default())
    }

    fn locale_name(&self, code: &QString) -> QString {
        qt::locale_name(&without_encoding(code))
    }

    fn format_sample(&self, code: &QString) -> QString {
        qt::format_sample(&without_encoding(code))
    }

    // Оформление и вход в систему

    fn font_families(&self) -> QStringList {
        qt::font_families()
    }

    fn icon_themes(&self) -> QStringList {
        strings(themes::icons())
    }

    fn cursor_themes(&self) -> QStringList {
        strings(themes::cursors())
    }

    fn sound_themes(&self) -> QStringList {
        strings(themes::sounds())
    }

    fn gtk_themes(&self) -> QStringList {
        strings(themes::gtk())
    }

    fn plymouth_themes(&self) -> QStringList {
        strings(themes::plymouth())
    }

    fn plymouth_theme(&self) -> QString {
        QString::from(&themes::current_plymouth())
    }

    fn display_manager(&self) -> QString {
        QString::from(&themes::display_manager())
    }

    fn autologin_user(&self) -> QString {
        QString::from(&themes::autologin_user().unwrap_or_default())
    }

    fn user_name(&self) -> QString {
        QString::from(&env::var("USER").unwrap_or_default())
    }

    // Конфигурация HypeDE

    fn import_from_gnome(&self) -> bool {
        dconf::import_from_gnome()
    }

    fn export_config(&self, file: &QUrl) -> bool {
        dconf::export(&local_path(file)).is_some()
    }

    fn import_config(&self, file: &QUrl) -> bool {
        dconf::import(&local_path(file)).is_some()
    }

    fn reset_config(&self) -> bool {
        self.in_hypede && dconf::reset()
    }

    fn default_export_path(&self) -> QString {
        qstring(&dconf::default_path())
    }
}

fn args(list: &QStringList) -> Vec<String> {
    list.iter().map(QString::to_string).collect()
}

/// Успех, вывод и ошибки программы.
fn summary(result: io::Result<Output>) -> (bool, String, String) {
    match result {
        Ok(output) => (
            output.status.success(),
            String::from_utf8_lossy(&output.stdout).into_owned(),
            String::from_utf8_lossy(&output.stderr).trim().to_owned(),
        ),
        Err(error) => (false, String::new(), error.to_string()),
    }
}

fn without_encoding(code: &QString) -> QString {
    QString::from(code.to_string().split('.').next().unwrap_or_default())
}

/// Языки из `locale -a`: «ru_RU.utf8» и «ru_RU» — один и тот же «ru_RU.UTF-8».
fn parse_locales(text: &str) -> Vec<String> {
    let names = text.lines().map(str::trim).filter_map(|line| line.split('.').next());
    let mut locales: Vec<_> =
        names.filter(|name| !matches!(*name, "" | "C" | "POSIX")).map(|name| format!("{name}.UTF-8")).collect();
    locales.sort();
    locales.dedup();
    locales
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn locales_are_normalized() {
        let text = "C\nC.utf8\nPOSIX\nru_RU.utf8\nde_DE\nde_DE.iso88591\n";
        assert_eq!(parse_locales(text), ["de_DE.UTF-8", "ru_RU.UTF-8"]);
    }

    #[test]
    fn os_release_quotes() {
        let os = parse_os_release("NAME=\"Arch Linux\"\nID=arch\n# x\nLOGO=\"\n");
        assert_eq!(os["NAME"], "Arch Linux");
        assert_eq!(os["ID"], "arch");
        assert_eq!(os["LOGO"], "\"");
    }

    #[test]
    fn profiles() {
        let profile = |name: &str| HashMap::from([("Profile".to_owned(), zbus::Str::from(name.to_owned()).into())]);
        assert_eq!(profile_names(vec![profile("balanced"), HashMap::new()]), ["balanced"]);
    }
}
