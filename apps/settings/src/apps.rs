//! Программы и автозапуск: файлы .desktop.

use std::{
    collections::{HashMap, HashSet},
    env, fs,
    path::{Path, PathBuf},
};

use gio::glib;

use crate::files::{data_dirs, entries, file_name};

type Entry = HashMap<String, String>;

pub struct App {
    pub id: String,
    pub name: String,
    pub icon: String,
    pub comment: String,
    /// Автозапуск из системного каталога
    pub system: bool,
}

fn parse(text: &str) -> Entry {
    let mut entry = Entry::new();
    let mut inside = false;
    for line in text.lines().map(str::trim) {
        if line.starts_with('[') {
            inside = line == "[Desktop Entry]";
        } else if inside
            && !line.starts_with('#')
            && let Some((key, value)) = line.split_once('=')
        {
            entry.insert(key.trim().to_owned(), value.trim().to_owned());
        }
    }
    entry
}

fn read(path: &Path) -> Entry {
    fs::read(path).map(|bytes| parse(&String::from_utf8_lossy(&bytes))).unwrap_or_default()
}

fn get<'a>(entry: &'a Entry, key: &str) -> &'a str {
    entry.get(key).map_or("", String::as_str)
}

/// Значение на языке `locale` («ru_RU»), иначе без перевода.
fn localized(entry: &Entry, key: &str, locale: &str) -> String {
    let language = locale.split('_').next().unwrap_or_default();
    [locale, language]
        .iter()
        .map(|variant| get(entry, &format!("{key}[{variant}]")))
        .find(|value| !value.is_empty())
        .unwrap_or_else(|| get(entry, key))
        .to_owned()
}

fn shown_in_hypede(entry: &Entry) -> bool {
    let mentions_us = |key| get(entry, key).split(';').any(|desktop| matches!(desktop, "HypeDE" | "GNOME"));
    (get(entry, "OnlyShowIn").is_empty() || mentions_us("OnlyShowIn")) && !mentions_us("NotShowIn")
}

fn app(entry: &Entry, id: String, locale: &str) -> App {
    App {
        id,
        name: localized(entry, "Name", locale),
        icon: get(entry, "Icon").to_owned(),
        comment: localized(entry, "Comment", locale),
        system: false,
    }
}

fn is_desktop_file(path: &Path) -> bool {
    path.extension().is_some_and(|e| e == "desktop") && path.is_file()
}

/// Файлы .desktop в каталоге и подкаталогах.
fn walk(dir: &Path, found: &mut Vec<PathBuf>) {
    for path in entries(dir) {
        if path.is_dir() && !path.is_symlink() {
            walk(&path, found);
        } else if is_desktop_file(&path) {
            found.push(path);
        }
    }
}

fn sorted(mut apps: Vec<App>) -> Vec<App> {
    apps.sort_by_cached_key(|app| app.name.to_lowercase());
    apps
}

pub fn installed(locale: &str) -> Vec<App> {
    let mut seen = HashSet::new();
    let mut apps = Vec::new();
    for base in data_dirs().map(|dir| dir.join("applications")) {
        let mut found = Vec::new();
        walk(&base, &mut found);
        for path in found {
            let id = path.strip_prefix(&base).unwrap_or(&path).to_string_lossy().replace('/', "-");
            if !seen.insert(id.clone()) {
                continue;
            }
            let entry = read(&path);
            let hidden = get(&entry, "NoDisplay") == "true" || get(&entry, "Hidden") == "true";
            if get(&entry, "Type") == "Application" && !hidden && shown_in_hypede(&entry) {
                apps.push(app(&entry, id, locale));
            }
        }
    }
    sorted(apps)
}

pub fn autostart(locale: &str) -> Vec<App> {
    let system = env::var("XDG_CONFIG_DIRS").unwrap_or_else(|_| "/etc/xdg".into());
    let system = system.split(':').filter(|dir| !dir.is_empty()).map(PathBuf::from);
    let mut seen = HashSet::new();
    let mut apps = Vec::new();
    for (i, dir) in [glib::user_config_dir()].into_iter().chain(system).enumerate() {
        for path in entries(&dir.join("autostart")).into_iter().filter(|path| is_desktop_file(path)) {
            let id = file_name(&path.with_extension(""));
            if !seen.insert(id.clone()) {
                continue;
            }
            let entry = read(&path);
            let off = get(&entry, "Hidden") == "true"
                || get(&entry, "X-GNOME-Autostart-enabled") == "false"
                || get(&entry, "X-GNOME-HiddenUnderSystemd") == "true";
            if off || !shown_in_hypede(&entry) {
                continue;
            }
            let mut app = App { system: i > 0, ..app(&entry, id, locale) };
            if app.name.is_empty() {
                app.name = app.id.clone();
            }
            apps.push(app);
        }
    }
    sorted(apps)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn desktop_entry() {
        let entry = parse(
            "[Desktop Entry]\nName=Files\n# Name=No\nName[ru]=Файлы\nExec=app a=b\n[Desktop Action new]\nName=New\n",
        );
        assert_eq!(localized(&entry, "Name", "ru_RU"), "Файлы");
        assert_eq!(localized(&entry, "Name", "de_DE"), "Files");
        assert_eq!(get(&entry, "Exec"), "app a=b");
        assert_eq!(localized(&entry, "Comment", "ru_RU"), "");
    }

    #[test]
    fn desktops() {
        let shown = |text: &str| shown_in_hypede(&parse(&format!("[Desktop Entry]\n{text}")));
        assert!(shown(""));
        assert!(shown("OnlyShowIn=KDE;GNOME;"));
        assert!(!shown("OnlyShowIn=KDE;"));
        assert!(!shown("NotShowIn=HypeDE;"));
        assert!(shown("NotShowIn=KDE"));
    }
}
