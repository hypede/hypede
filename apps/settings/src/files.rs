//! Пути и картинки.

use std::{
    collections::HashSet,
    fs, iter,
    path::{Path, PathBuf},
};

use cxx_qt_lib::{QString, QStringList, QUrl};
use gio::glib;

use crate::qt;

pub const DATA_DIR: &str = env!("HYPEDE_DATADIR");

/// Каталоги данных: сначала пользователя, затем системы.
pub fn data_dirs() -> impl Iterator<Item = PathBuf> {
    iter::once(glib::user_data_dir()).chain(glib::system_data_dirs())
}

pub fn qstring(path: &Path) -> QString {
    QString::from(&*path.to_string_lossy())
}

pub fn strings(items: impl IntoIterator<Item = impl AsRef<str>>) -> QStringList {
    items.into_iter().map(|item| QString::from(item.as_ref())).collect()
}

/// Путь из адреса, который пришёл из QML.
pub fn local_path(url: &QUrl) -> PathBuf {
    PathBuf::from(url.to_local_file().unwrap_or_else(|| url.to_qstring()).to_string())
}

pub fn file_url(path: &Path) -> QString {
    QUrl::from_local_file(&qstring(path)).to_qstring()
}

/// Видимые записи каталога по алфавиту.
pub fn entries(dir: &Path) -> Vec<PathBuf> {
    let mut paths: Vec<_> = fs::read_dir(dir)
        .into_iter()
        .flatten()
        .flatten()
        .filter(|entry| !entry.file_name().as_encoded_bytes().starts_with(b"."))
        .map(|entry| entry.path())
        .collect();
    paths.sort();
    paths
}

pub fn file_name(path: &Path) -> String {
    path.file_name().unwrap_or_default().to_string_lossy().into_owned()
}

/// Картинки каталога и `depth` уровней подкаталогов, которые умеет открывать Qt.
fn images(dir: &Path, extensions: &[&str], depth: usize) -> Vec<PathBuf> {
    let entries = entries(dir);
    let is_image = |path: &PathBuf| {
        let extension = path.extension().unwrap_or_default().to_string_lossy().to_lowercase();
        path.is_file() && extensions.contains(&&*extension)
    };
    let mut found: Vec<_> = entries.iter().filter(|p| is_image(p)).cloned().collect();
    if depth > 0 {
        found.extend(entries.iter().filter(|p| p.is_dir()).flat_map(|p| images(p, extensions, depth - 1)));
    }
    found
}

fn readable(extensions: &[&'static str]) -> Vec<&'static str> {
    extensions.iter().copied().filter(|extension| qt::can_read_image_format(extension)).collect()
}

/// Готовые аватары HypeDE. Одинаковые имена берутся из первого каталога.
pub fn avatars() -> Vec<PathBuf> {
    let dirs = std::env::var_os("HYPEDE_AVATAR_DIR").map(PathBuf::from).into_iter();
    let extensions = readable(&["png", "jpg", "jpeg", "svg", "webp"]);
    let mut names = HashSet::new();
    dirs.chain([Path::new(DATA_DIR).join("avatars")])
        .flat_map(|dir| images(&dir, &extensions, 0))
        .filter_map(|path| Some((path.file_name()?.to_owned(), path.canonicalize().ok()?)))
        .filter_map(|(name, path)| names.insert(name).then_some(path))
        .collect()
}

/// Обои из системы, HypeDE и свои.
pub fn wallpapers() -> Vec<PathBuf> {
    let dirs = std::env::var_os("HYPEDE_WALLPAPER_DIR").map(PathBuf::from).into_iter();
    let dirs = dirs
        .chain([Path::new(DATA_DIR).join("wallpapers")])
        .chain(data_dirs().flat_map(|base| [base.join("backgrounds"), base.join("hypede/wallpapers")]));
    let extensions = readable(&["png", "jpg", "jpeg", "webp", "svg", "jxl", "avif"]);
    let mut found: Vec<_> = dirs.flat_map(|dir| images(&dir, &extensions, 1)).collect();
    let mut seen = HashSet::new();
    found.retain(|path| !has_svg_twin(path) && path.canonicalize().is_ok_and(|real| seen.insert(real)));
    found
}

/// Рядом лежит та же картинка в SVG: показываем только её.
fn has_svg_twin(path: &Path) -> bool {
    path.extension().is_some_and(|extension| extension != "svg") && path.with_extension("svg").exists()
}

fn user_wallpaper_dir() -> PathBuf {
    glib::user_data_dir().join("hypede/wallpapers")
}

pub fn is_user_wallpaper(path: &Path) -> bool {
    let inside = |dir: PathBuf| path.canonicalize().is_ok_and(|file| file != dir && file.starts_with(dir));
    user_wallpaper_dir().canonicalize().is_ok_and(inside)
}

/// Копирует картинку к своим обоям; такую же второй раз не копирует.
pub fn add_wallpaper(source: &Path) -> Option<PathBuf> {
    if !source.is_file() || !qt::can_read_image(&qstring(source)) {
        return None;
    }
    if is_user_wallpaper(source) {
        return std::path::absolute(source).ok();
    }
    let dir = user_wallpaper_dir();
    fs::create_dir_all(&dir).ok()?;
    copy_unique(source, &dir)
}

fn copy_unique(source: &Path, dir: &Path) -> Option<PathBuf> {
    let stem = source.file_stem()?.to_string_lossy();
    let suffix = source.extension().map(|e| format!(".{}", e.to_string_lossy().to_lowercase())).unwrap_or_default();
    for n in 1..1000 {
        let name = if n == 1 { format!("{stem}{suffix}") } else { format!("{stem} ({n}){suffix}") };
        let target = dir.join(name);
        if !target.exists() {
            return fs::copy(source, &target).is_ok().then_some(target);
        }
        if same_content(source, &target) {
            return Some(target);
        }
    }
    None
}

fn same_content(a: &Path, b: &Path) -> bool {
    let size = |path: &Path| fs::metadata(path).map(|m| m.len()).ok();
    size(a) == size(b) && matches!((fs::read(a), fs::read(b)), (Ok(a), Ok(b)) if a == b)
}

/// Последнее значение `ключ=…` в файле настроек.
pub fn ini_value(path: &str, key: &str) -> Option<String> {
    find_ini_value(&fs::read_to_string(path).ok()?, key)
}

fn find_ini_value(text: &str, key: &str) -> Option<String> {
    text.lines().rev().find_map(|line| Some(line.trim().strip_prefix(key)?.strip_prefix('=')?.trim().to_owned()))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn last_ini_value_wins() {
        let text = "[Daemon]\n#Theme=no\nTheme=spinner\n Theme= hypede \nThemeDir=/x\n";
        assert_eq!(find_ini_value(text, "Theme").as_deref(), Some("hypede"));
        assert_eq!(find_ini_value(text, "Delay"), None);
    }

    #[test]
    fn wallpaper_copies_do_not_repeat() {
        let root = std::env::temp_dir().join(format!("hypede-settings-test-{}", std::process::id()));
        let (from, to) = (root.join("from"), root.join("to"));
        fs::create_dir_all(&from).unwrap();
        fs::create_dir_all(&to).unwrap();
        let source = from.join("Моё фото.JPG");
        fs::write(&source, "1").unwrap();
        assert_eq!(copy_unique(&source, &to), Some(to.join("Моё фото.jpg")));
        assert_eq!(copy_unique(&source, &to), Some(to.join("Моё фото.jpg")));
        fs::write(&source, "2").unwrap();
        assert_eq!(copy_unique(&source, &to), Some(to.join("Моё фото (2).jpg")));
        fs::remove_dir_all(&root).unwrap();
    }
}
