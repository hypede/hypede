//! Конфигурация HypeDE: перенос из GNOME, экспорт, загрузка и сброс через dconf.

use std::{
    fs,
    path::{Path, PathBuf},
    process::Command,
    time::Duration,
};

use gio::glib;

use crate::process;

const HEADER: &str = "# Настройки HypeDE (dconf dump /). Загрузить: «Настройки → Система → Конфигурация HypeDE».\n";

/// Что переносить из обычного GNOME.
const FROM_GNOME: [&str; 14] = [
    "/org/gnome/desktop/input-sources/",
    "/org/gnome/desktop/peripherals/",
    "/org/gnome/desktop/a11y/",
    "/org/gnome/desktop/calendar/",
    "/org/gnome/desktop/privacy/",
    "/org/gnome/desktop/notifications/",
    "/org/gnome/desktop/sound/",
    "/org/gnome/desktop/session/",
    "/org/gnome/desktop/wm/keybindings/",
    "/org/gnome/settings-daemon/plugins/media-keys/",
    "/org/gnome/settings-daemon/plugins/power/",
    "/org/gnome/settings-daemon/plugins/color/",
    "/org/gnome/system/locale/",
    "/org/gnome/system/location/",
];

#[derive(Clone, Copy)]
enum Profile {
    Gnome,
    Hypede,
}

/// Вывод dconf или `None`, если он не сработал.
fn dconf(profile: Profile, args: &[&str], input: Vec<u8>) -> Option<Vec<u8>> {
    let mut command = Command::new("dconf");
    command.args(args);
    match profile {
        Profile::Gnome => command.env_remove("DCONF_PROFILE"),
        Profile::Hypede => command.env("DCONF_PROFILE", "hypede"),
    };
    let output = process::run(command, input, Duration::from_secs(10)).ok()?;
    output.status.success().then_some(output.stdout)
}

pub fn import_from_gnome() -> bool {
    let mut ok = true;
    for dir in FROM_GNOME {
        let dump = dconf(Profile::Gnome, &["dump", dir], Vec::new()).unwrap_or_default();
        if !dump.trim_ascii().is_empty() {
            ok &= dconf(Profile::Hypede, &["load", dir], dump).is_some();
        }
    }
    ok
}

pub fn export(file: &Path) -> Option<()> {
    let dump = dconf(Profile::Hypede, &["dump", "/"], Vec::new())?;
    fs::create_dir_all(file.parent()?).ok()?;
    fs::write(file, [HEADER.as_bytes(), &dump].concat()).ok()
}

pub fn import(file: &Path) -> Option<()> {
    dconf(Profile::Hypede, &["load", "/"], fs::read(file).ok()?).map(drop)
}

pub fn reset() -> bool {
    dconf(Profile::Hypede, &["reset", "-f", "/"], Vec::new()).is_some()
}

pub fn default_path() -> PathBuf {
    let documents = glib::user_special_dir(glib::UserDirectory::Documents);
    let documents = documents.unwrap_or_else(|| glib::home_dir().join("Documents"));
    let date = glib::DateTime::now_local().and_then(|now| now.format("%Y-%m-%d")).unwrap_or_default();
    documents.join(format!("hypede-settings-{date}.ini"))
}
