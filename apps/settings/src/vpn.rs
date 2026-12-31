//! Импорт и настройка VPN через nmcli.

use std::{
    collections::hash_map::RandomState,
    env,
    fs::{self, DirBuilder, File, OpenOptions},
    hash::BuildHasher,
    io::{self, Read, Write},
    os::unix::fs::{DirBuilderExt, OpenOptionsExt},
    path::{Path, PathBuf},
    process::Command,
};

use cxx_qt_lib::{QString, QUrl};

use crate::values::tr;

/// Название вида VPN для человека.
pub fn title(kind: &str, service: &str) -> &'static str {
    if kind == "wireguard" {
        return "WireGuard";
    }
    match service.rsplit('.').next().unwrap_or_default() {
        "openvpn" => "OpenVPN",
        "vpnc" => "Cisco (vpnc)",
        "openconnect" => "OpenConnect",
        "l2tp" => "L2TP",
        "pptp" => "PPTP",
        "strongswan" => "IPsec (strongSwan)",
        "libreswan" => "IPsec (Libreswan)",
        "fortisslvpn" => "Fortinet SSL",
        "sstp" => "SSTP",
        _ => "VPN",
    }
}

/// Запускает nmcli и возвращает вывод или текст ошибки.
pub fn nmcli(args: &[&str]) -> Result<String, String> {
    let output = Command::new("nmcli").args(args).output().map_err(|_| message("nmcli is not installed"))?;
    let out = String::from_utf8_lossy(&output.stdout).into_owned();
    if output.status.success() {
        return Ok(out);
    }
    let error = String::from_utf8_lossy(&output.stderr).trim().to_owned();
    Err(if error.is_empty() { out } else { error })
}

/// Путь из диалога выбора файла: он присылает file://.
pub fn local_path(file: &QString) -> PathBuf {
    let url = QUrl::from(file);
    let path = if url.is_local_file() { url.to_local_file_or_default() } else { file.clone() };
    path.to_string().into()
}

/// Добавляет VPN из файла и возвращает его имя.
pub fn import_file(path: &Path) -> Result<String, String> {
    if !path.is_file() {
        return Err(message("The file was not found"));
    }
    let name = path.file_stem().unwrap_or_default().to_string_lossy();
    let types = types_for(path);
    if types == ["wireguard"] && *name != interface_name(&name) {
        let config = fs::read(path).map_err(|_| message("Could not save the settings"))?;
        return import_config(&name, &config);
    }
    import(path, &name, types)?;
    Ok(name.into_owned())
}

/// Добавляет WireGuard по тексту настроек и возвращает имя подключения.
pub fn import_wireguard(name: &str, config: &str) -> Result<String, String> {
    if !config.contains("[Interface]") || !config.contains("PrivateKey") {
        return Err(message("These are not WireGuard settings: they need [Interface] with PrivateKey and a [Peer]"));
    }
    let name = match name.trim() {
        "" => "WireGuard",
        name => name,
    };
    import_config(name, config.as_bytes())
}

/// WireGuard берёт имя сетевого интерфейса из имени файла, поэтому настройки идут через временный файл.
fn import_config(name: &str, config: &[u8]) -> Result<String, String> {
    let dir = PrivateDir::new().map_err(|_| message("Could not save the settings"))?;
    let path = dir.write(&format!("{}.conf", interface_name(name)), config);
    import(&path.map_err(|_| message("Could not save the settings"))?, name, &["wireguard"])?;
    Ok(name.to_owned())
}

fn import(path: &Path, name: &str, types: &[&str]) -> Result<(), String> {
    let file = path.to_string_lossy();
    let mut result = Err(String::new());
    for kind in types {
        result = nmcli(&["connection", "import", "type", kind, "file", &file]);
        if result.is_ok() {
            break;
        }
    }
    let wireguard = types == ["wireguard"];
    let output = result.map_err(|error| {
        let last = error.rsplit('\n').next().unwrap_or_default().trim();
        if !wireguard && error.to_lowercase().contains("plugin") {
            message("Install the NetworkManager plugin for this VPN, for example networkmanager-openvpn")
        } else if last.is_empty() {
            message("Could not add the VPN")
        } else {
            last.to_owned()
        }
    })?;
    if let Some(uuid) = find_uuid(&output) {
        let mut modify = vec!["connection", "modify", uuid, "connection.id", name];
        if wireguard {
            modify.extend(["connection.autoconnect", "no"]);
        }
        // VPN уже добавлен: если переименовать не вышло, он останется с именем от nmcli
        let _ = nmcli(&modify);
    }
    Ok(())
}

fn message(text: &str) -> String {
    tr("Network", text).to_string()
}

/// Какие виды VPN пробовать для файла.
fn types_for(path: &Path) -> &'static [&'static str] {
    let mut head = Vec::new();
    if let Ok(file) = File::open(path) {
        let _ = file.take(64 * 1024).read_to_end(&mut head);
    }
    let extension = path.extension().unwrap_or_default().to_string_lossy().to_lowercase();
    detect(&String::from_utf8_lossy(&head), &extension)
}

fn detect(head: &str, extension: &str) -> &'static [&'static str] {
    if head.contains("[Interface]") && head.contains("PrivateKey") {
        &["wireguard"]
    } else if extension == "ovpn" || head.contains("\nremote ") || head.starts_with("client") {
        &["openvpn"]
    } else if extension == "pcf" {
        &["vpnc"]
    } else {
        &["openvpn", "vpnc", "openconnect", "strongswan", "l2tp", "pptp", "fortisslvpn"]
    }
}

/// Имя сетевого интерфейса: до 15 латинских букв, цифр, «-» и «_».
fn interface_name(name: &str) -> String {
    let result: String =
        name.chars().filter(|c| c.is_ascii_alphanumeric() || matches!(c, '-' | '_')).take(15).collect();
    if result.is_empty() { "wg0".into() } else { result }
}

/// UUID в скобках из ответа nmcli.
fn find_uuid(output: &str) -> Option<&str> {
    let is_uuid = |s: &&str| s.len() == 36 && s.chars().all(|c| c.is_ascii_hexdigit() || c == '-');
    output.split('(').skip(1).filter_map(|part| part.split_once(')')).map(|(uuid, _)| uuid).find(is_uuid)
}

/// Временная папка только для владельца. Удаляется вместе со значением.
struct PrivateDir(PathBuf);

impl PrivateDir {
    fn new() -> io::Result<Self> {
        let name = format!("hypede-settings-{:016x}", RandomState::new().hash_one(std::process::id()));
        let path = env::temp_dir().join(name);
        DirBuilder::new().mode(0o700).create(&path)?;
        Ok(Self(path))
    }

    fn write(&self, name: &str, contents: &[u8]) -> io::Result<PathBuf> {
        let path = self.0.join(name);
        OpenOptions::new().write(true).create_new(true).mode(0o600).open(&path)?.write_all(contents)?;
        Ok(path)
    }
}

impl Drop for PrivateDir {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

#[cfg(test)]
mod tests {
    use std::os::unix::fs::PermissionsExt;

    use super::*;

    #[test]
    fn type_is_detected_by_contents_and_extension() {
        assert_eq!(detect("[Interface]\nPrivateKey = x", "conf"), ["wireguard"]);
        assert_eq!(detect("dev tun\nremote vpn.example.com", "conf"), ["openvpn"]);
        assert_eq!(detect("", "ovpn"), ["openvpn"]);
        assert_eq!(detect("[main]", "pcf"), ["vpnc"]);
        assert_eq!(detect("", "conf").len(), 7);
    }

    #[test]
    fn interface_name_is_short_ascii() {
        assert_eq!(interface_name("Мой офис"), "wg0");
        assert_eq!(interface_name("My office-1"), "Myoffice-1");
        assert_eq!(interface_name("a-very-long-connection-name"), "a-very-long-con");
    }

    #[test]
    fn uuid_is_found_in_brackets() {
        let uuid = "0f3c1b9e-1111-2222-3333-444455556666";
        assert_eq!(find_uuid(&format!("Connection 'a (b)' ({uuid}) successfully added.")), Some(uuid));
        assert_eq!(find_uuid("Готово (да)"), None);
    }

    #[test]
    fn titles() {
        assert_eq!(title("wireguard", ""), "WireGuard");
        assert_eq!(title("vpn", "org.freedesktop.NetworkManager.openvpn"), "OpenVPN");
        assert_eq!(title("vpn", "org.example.other"), "VPN");
    }

    #[test]
    fn temporary_file_is_private_and_removed() {
        let dir = PrivateDir::new().unwrap();
        let path = dir.write("wg0.conf", b"secret").unwrap();
        let mode = |path: &Path| fs::metadata(path).unwrap().permissions().mode() & 0o777;
        assert_eq!((mode(&dir.0), mode(&path)), (0o700, 0o600));
        drop(dir);
        assert!(!path.exists());
    }
}
