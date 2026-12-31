//! Запуск: разбор аргументов, единственный экземпляр, тема. Само приложение Qt — в app.cpp.

use std::{
    env,
    sync::mpsc::{Sender, channel},
    thread,
    time::Duration,
};

use gio::prelude::*;
use zbus::{Connection, block_on, connection, interface};

use crate::{HYPEDE_RELEASE, gsettingsobject};

const SERVICE: &str = "dev.hypede.Settings";
const PATH: &str = "/dev/hypede/Settings";
const HELP: &str = "Usage: hypede-settings [options]
HypeDE Settings

Options:
  -h, --help       Displays help on commandline options.
  -v, --version    Displays version information.
  --page <page>    Page to open
  --kcm <module>   KDE settings module to open
  --search <text>  Text to search for";

#[cxx::bridge]
mod ffi {
    unsafe extern "C++" {
        include!("hypede-settings/src/app.h");
        type App;
        #[cxx_name = "startApp"]
        fn start_app(args: &[String], version: &str, icon_theme: &str) -> UniquePtr<App>;
        fn open(self: Pin<&mut App>, page: &str, kcm: &str, search: &str);
        fn exec(self: &App) -> i32;
        #[cxx_name = "setDark"]
        fn set_dark(dark: bool);
        #[cxx_name = "activatePage"]
        fn activate_page(page: &str, kcm: &str);
        #[cxx_name = "activateSearch"]
        fn activate_search(text: &str);
    }
}

#[derive(Debug, Default, PartialEq)]
struct Options {
    page: String,
    kcm: String,
    search: String,
}

#[derive(Debug, PartialEq)]
enum Action {
    Open(Options),
    Help,
    Version,
}

/// Ключи с одной чертой (`-platform`) и всё лишнее оставляет Qt.
fn parse(args: &[String]) -> Result<Action, String> {
    let mut options = Options::default();
    let mut args = args.iter();
    while let Some(arg) = args.next() {
        let long = match arg.as_str() {
            "-h" | "--help" => return Ok(Action::Help),
            "-v" | "--version" => return Ok(Action::Version),
            "--" => break,
            arg => match arg.strip_prefix("--") {
                Some(long) => long,
                None => continue,
            },
        };
        let (name, inline) = long.split_once('=').map_or((long, None), |(name, value)| (name, Some(value)));
        let target = match name {
            "page" => &mut options.page,
            "kcm" => &mut options.kcm,
            "search" => &mut options.search,
            _ => return Err(format!("Unknown option '{name}'.")),
        };
        let value = inline.or_else(|| args.next().map(String::as_str));
        *target = value.ok_or_else(|| format!("Missing value after '--{name}'."))?.to_owned();
    }
    Ok(Action::Open(options))
}

enum Request {
    Page(String, String),
    Search(String),
}

/// Приёмник вызовов от второго экземпляра. Они ждут в очереди, пока не откроется окно.
struct Activator(Sender<Request>);

#[interface(name = "dev.hypede.Settings", spawn = false)]
impl Activator {
    fn activate(&self, page: String, kcm: String) {
        let _ = self.0.send(Request::Page(page, kcm));
    }

    fn search(&self, text: String) {
        let _ = self.0.send(Request::Search(text));
    }
}

async fn serve(requests: Sender<Request>) -> zbus::Result<Connection> {
    connection::Builder::session()
        .serve_at(PATH, Activator(requests))
        .name(SERVICE)
        // По умолчанию zbus отбирает имя у того, кто его уже занял
        .allow_name_replacements(false)
        .replace_existing_names(false)
        .build()
        .await
}

/// Просит уже открытые «Настройки» показать страницу.
async fn activate(options: &Options) -> zbus::Result<()> {
    let bus = connection::Builder::session().method_timeout(Duration::from_secs(3)).build().await?;
    if options.search.is_empty() {
        bus.call_method(Some(SERVICE), PATH, Some(SERVICE), "Activate", &(&options.page, &options.kcm)).await?;
    } else {
        bus.call_method(Some(SERVICE), PATH, Some(SERVICE), "Search", &(&options.search)).await?;
    }
    Ok(())
}

fn sync_dark(settings: &gio::Settings) {
    ffi::set_dark(settings.string("color-scheme") == "prefer-dark");
}

pub fn run() -> i32 {
    let args: Vec<_> = env::args_os().map(|arg| arg.to_string_lossy().into_owned()).collect();
    let options = match parse(args.get(1..).unwrap_or_default()) {
        Ok(Action::Open(options)) => options,
        Ok(Action::Help) => {
            println!("{HELP}");
            return 0;
        }
        Ok(Action::Version) => {
            println!("hypede-settings {}", HYPEDE_RELEASE);
            return 0;
        }
        Err(error) => {
            eprintln!("{error}");
            return 1;
        }
    };

    if env::var("XDG_CURRENT_DESKTOP").is_ok_and(|desktops| desktops.split(':').any(|d| d == "HypeDE")) {
        // Безопасно: других потоков ещё нет
        unsafe { env::set_var("DCONF_PROFILE", "hypede") };
    }

    let (sender, requests) = channel();
    let _bus = match block_on(serve(sender)) {
        Err(zbus::Error::NameTaken) => {
            if let Err(error) = block_on(activate(&options)) {
                eprintln!("hypede-settings: {error}");
            }
            return 0;
        }
        bus => bus.ok(),
    };

    let interface = gsettingsobject::open("org.gnome.desktop.interface");
    let icon_theme = interface.as_ref().map(|s| s.string("icon-theme")).unwrap_or_default();
    let mut app = ffi::start_app(&args, HYPEDE_RELEASE, &icon_theme);
    match &interface {
        Some(settings) => {
            sync_dark(settings);
            settings.connect_changed(Some("color-scheme"), |settings, _| sync_dark(settings));
        }
        None => ffi::set_dark(false),
    }

    app.pin_mut().open(&options.page, &options.kcm, &options.search);
    thread::spawn(move || {
        for request in requests {
            match request {
                Request::Page(page, kcm) => ffi::activate_page(&page, &kcm),
                Request::Search(text) => ffi::activate_search(&text),
            }
        }
    });
    let status = app.exec();
    gio::Settings::sync();
    status
}

#[cfg(test)]
mod tests {
    use super::*;

    fn parse(args: &[&str]) -> Result<Action, String> {
        super::parse(&args.iter().map(|&a| a.to_owned()).collect::<Vec<_>>())
    }

    #[test]
    fn options() {
        let options = Options { page: "about".into(), search: "wi fi".into(), ..Default::default() };
        assert_eq!(parse(&["--page", "about", "-platform", "offscreen", "--search=wi fi"]), Ok(Action::Open(options)));
        assert_eq!(parse(&[]), Ok(Action::Open(Options::default())));
        assert_eq!(parse(&["--page", "x", "-v"]), Ok(Action::Version));
        assert!(parse(&["--page"]).is_err());
        assert!(parse(&["--nope"]).is_err());
    }
}
