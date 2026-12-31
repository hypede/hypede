//! Темы оформления, заставка загрузки и вход в систему.

use std::{
    collections::HashSet,
    fs,
    path::{Path, PathBuf},
};

use gio::glib;

use crate::files::{data_dirs, entries, file_name, ini_value};

const PLYMOUTH: &str = "/usr/share/plymouth/themes";

/// Имена подходящих тем из `~/.icons` и каталогов `subdir`, без повторов.
fn scan(subdir: &str, accept: impl Fn(&Path) -> bool) -> Vec<String> {
    let dirs = [glib::home_dir().join(".icons")].into_iter().chain(data_dirs().map(|dir| dir.join(subdir)));
    let mut names = find(dirs, accept);
    names.sort_by_cached_key(|name| name.to_lowercase());
    names
}

fn find(dirs: impl Iterator<Item = PathBuf>, accept: impl Fn(&Path) -> bool) -> Vec<String> {
    let mut seen = HashSet::from(["default".to_owned(), "hicolor".to_owned()]);
    dirs.flat_map(|dir| entries(&dir))
        .filter(|theme| theme.is_dir() && accept(theme))
        .map(|theme| file_name(&theme))
        .filter(|name| seen.insert(name.clone()))
        .collect()
}

/// Тема значков — каталог с index.theme, в котором есть не только курсоры.
fn has_icons(theme: &Path) -> bool {
    let only_cursors = || {
        let dirs: Vec<_> = entries(theme).into_iter().filter(|path| path.is_dir()).collect();
        dirs.len() == 1 && dirs[0].ends_with("cursors")
    };
    theme.join("index.theme").exists() && !only_cursors()
}

pub fn icons() -> Vec<String> {
    scan("icons", has_icons)
}

pub fn cursors() -> Vec<String> {
    scan("icons", |theme| theme.join("cursors").exists())
}

pub fn sounds() -> Vec<String> {
    scan("sounds", |theme| theme.join("index.theme").exists())
}

/// Adwaita и HighContrast встроены в GTK: каталогов у них может не быть.
pub fn gtk() -> Vec<String> {
    let mut themes = scan("themes", |theme| theme.join("gtk-3.0").exists());
    for builtin in ["HighContrast", "Adwaita"] {
        if !themes.iter().any(|theme| theme == builtin) {
            themes.insert(0, builtin.to_owned());
        }
    }
    themes
}

pub fn plymouth() -> Vec<String> {
    entries(Path::new(PLYMOUTH))
        .iter()
        .map(|theme| (theme, file_name(theme)))
        .filter(|(theme, name)| theme.join(format!("{name}.plymouth")).exists())
        .map(|(_, name)| name)
        .filter(|name| !matches!(name.as_str(), "details" | "text"))
        .collect()
}

pub fn current_plymouth() -> String {
    ["/etc/plymouth/plymouthd.conf", "/usr/share/plymouth/plymouthd.defaults"]
        .iter()
        .filter_map(|path| ini_value(path, "Theme"))
        .find(|theme| !theme.is_empty())
        .unwrap_or_default()
}

pub fn display_manager() -> String {
    let service = fs::read_link("/etc/systemd/system/display-manager.service").unwrap_or_default();
    service.file_stem().unwrap_or_default().to_string_lossy().into_owned()
}

pub fn autologin_user() -> Option<String> {
    const GDM: &str = "/etc/gdm/custom.conf";
    match display_manager().as_str() {
        "gdm" if ini_value(GDM, "AutomaticLoginEnable")?.eq_ignore_ascii_case("true") => {
            ini_value(GDM, "AutomaticLogin")
        }
        "sddm" => ini_value("/etc/sddm.conf.d/hypede-autologin.conf", "User"),
        _ => None,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn cursor_theme_is_not_icon_theme() {
        let root = std::env::temp_dir().join(format!("hypede-settings-themes-{}", std::process::id()));
        for dir in ["Cursors/cursors", "Icons/cursors", "Icons/scalable", "default/scalable"] {
            fs::create_dir_all(root.join(dir)).unwrap();
        }
        for theme in ["Cursors", "Icons", "default"] {
            fs::write(root.join(theme).join("index.theme"), "").unwrap();
        }
        let twice = || [root.clone(), root.clone()].into_iter();
        assert_eq!(find(twice(), has_icons), ["Icons"]);
        assert_eq!(find(twice(), |theme| theme.join("cursors").exists()), ["Cursors", "Icons"]);
        fs::remove_dir_all(&root).unwrap();
    }
}
