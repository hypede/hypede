//! «Настройки» HypeDE

mod account;
mod app;
mod apps;
mod bluetooth;
mod bus;
mod dconf;
mod displays;
mod files;
mod gsettingsobject;
mod network;
mod process;
mod qt;
mod sound;
mod storage;
mod system;
mod themes;
mod values;
mod vpn;

/// Версия выпуска с меткой (альфа, бета); её же читают Makefile и tools/iso.
const HYPEDE_RELEASE: &str = "1.0.3";

fn main() {
    std::process::exit(app::run());
}
