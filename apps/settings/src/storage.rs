//! Диски и место на них.

use std::{
    collections::{HashMap, HashSet},
    fs,
    path::{Path, PathBuf},
};

use crate::files::file_name;

const SKIP_TYPES: [&str; 7] = ["tmpfs", "devtmpfs", "overlay", "squashfs", "efivarfs", "ramfs", "rootfs"];
const SKIP_ROOTS: [&str; 9] = ["/boot", "/snap", "/var/lib", "/efi", "/dev", "/proc", "/sys", "/var/run", "/var/lock"];

#[derive(Debug, PartialEq)]
struct Mount {
    root: String,
    device: String,
}

pub struct Volume {
    pub path: String,
    /// Метка диска, а если её нет — путь
    pub name: String,
    pub total: u64,
    pub free: u64,
}

/// Восьмеричные коды в mountinfo: «\040» — пробел.
fn unescape(field: &str) -> String {
    let mut parts = field.split('\\');
    let mut bytes = parts.next().unwrap_or_default().as_bytes().to_vec();
    for part in parts {
        match part.get(..3).and_then(|code| u8::from_str_radix(code, 8).ok()) {
            Some(byte) => {
                bytes.push(byte);
                bytes.extend_from_slice(&part.as_bytes()[3..]);
            }
            None => {
                bytes.push(b'\\');
                bytes.extend_from_slice(part.as_bytes());
            }
        }
    }
    String::from_utf8_lossy(&bytes).into_owned()
}

/// Настоящие диски из /proc/self/mountinfo.
fn parse(mountinfo: &str) -> Vec<Mount> {
    let mount = |line: &str| {
        let (mount, source) = line.split_once(" - ")?;
        let root = unescape(mount.split(' ').nth(4)?);
        let mut source = source.split(' ');
        let kind = source.next()?;
        let device = unescape(source.next()?);
        let skip = SKIP_TYPES.contains(&kind) || SKIP_ROOTS.iter().any(|prefix| root.starts_with(prefix));
        (!skip).then_some(Mount { root, device })
    };
    mountinfo.lines().filter_map(mount).collect()
}

fn labels() -> HashMap<PathBuf, String> {
    let entries = fs::read_dir("/dev/disk/by-label").into_iter().flatten().flatten();
    entries.filter_map(|e| Some((e.path().canonicalize().ok()?, decode_label(&file_name(&e.path()))))).collect()
}

/// udev пишет особые знаки метки как «\x20».
fn decode_label(label: &str) -> String {
    let mut parts = label.split("\\x");
    let mut bytes = parts.next().unwrap_or_default().as_bytes().to_vec();
    for part in parts {
        if let Some(byte) = part.get(..2).and_then(|code| u8::from_str_radix(code, 16).ok()) {
            bytes.push(byte);
            bytes.extend_from_slice(&part.as_bytes()[2..]);
        }
    }
    String::from_utf8_lossy(&bytes).into_owned()
}

/// Каждый диск — один раз, в порядке подключения.
pub fn volumes() -> Vec<Volume> {
    let labels = labels();
    let mut devices = HashSet::new();
    let mut volumes = Vec::new();
    for Mount { root, device } in parse(&fs::read_to_string("/proc/self/mountinfo").unwrap_or_default()) {
        let Ok(stat) = rustix::fs::statvfs(&root) else { continue };
        if stat.f_blocks == 0 || !devices.insert(device.clone()) {
            continue;
        }
        let label = Path::new(&device).canonicalize().ok().and_then(|device| labels.get(&device));
        volumes.push(Volume {
            name: label.unwrap_or(&root).clone(),
            path: root,
            total: stat.f_blocks * stat.f_frsize,
            free: stat.f_bavail * stat.f_frsize,
        });
    }
    volumes
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn mountinfo() {
        let text = "22 1 0:21 / /proc rw - proc proc rw\n\
                    28 1 259:2 /@ / rw,noatime shared:1 - btrfs /dev/nvme0n1p2 rw,subvol=/@\n\
                    40 28 0:35 / /tmp rw - tmpfs tmpfs rw\n\
                    41 28 259:1 / /boot rw - vfat /dev/nvme0n1p1 rw\n\
                    50 28 8:1 / /run/media/me/My\\040disk rw - ext4 /dev/sda1 rw\n";
        let mount = |root: &str, device: &str| Mount { root: root.into(), device: device.into() };
        assert_eq!(parse(text), [mount("/", "/dev/nvme0n1p2"), mount("/run/media/me/My disk", "/dev/sda1")]);
    }

    #[test]
    fn labels_are_decoded() {
        assert_eq!(decode_label("My\\x20disk"), "My disk");
        assert_eq!(decode_label("Диск"), "Диск");
    }
}
