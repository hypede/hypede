//! Учётная запись: имя и фото через AccountsService.

use std::{fs, pin::Pin, thread};

use cxx_qt::{CxxQtThread, CxxQtType, Threading};
use cxx_qt_lib::{QString, QStringList, QUrl};
use gio::glib;
use zbus::{Connection, OwnedObjectPath, block_on, export::ordered_stream::OrderedStreamExt, proxy};

use crate::{
    files::{self, file_url, local_path, qstring, strings},
    qt,
    values::tr,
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
    }

    extern "RustQt" {
        #[qobject]
        #[qml_element]
        #[qml_singleton]
        #[qproperty(bool, available, READ, NOTIFY = changed)]
        #[qproperty(QString, login, READ, CONSTANT)]
        #[qproperty(QString, real_name, cxx_name = "realName", READ, NOTIFY = changed)]
        #[qproperty(QString, picture, READ, NOTIFY = changed)]
        #[qproperty(QString, choice, READ, NOTIFY = changed)]
        #[qproperty(QString, error, READ, NOTIFY = changed)]
        type Account = super::AccountRust;

        #[qsignal]
        fn changed(self: Pin<&mut Account>);

        /// Готовые картинки HypeDE
        #[qinvokable]
        fn builtins(self: &Account) -> QStringList;

        #[qinvokable]
        #[cxx_name = "setPicture"]
        fn set_picture(self: Pin<&mut Account>, file: &QUrl) -> bool;

        #[qinvokable]
        #[cxx_name = "setRealName"]
        fn set_real_name(self: &Account, name: &QString);
    }

    impl cxx_qt::Threading for Account {}
    impl cxx_qt::Initialize for Account {}
}

#[derive(Default)]
pub struct AccountRust {
    available: bool,
    login: QString,
    real_name: QString,
    /// Адрес текущего фото или пустая строка
    picture: QString,
    /// Из какой картинки сделано фото
    choice: QString,
    error: QString,
    revision: u32,
    user: Option<UserProxy<'static>>,
}

#[proxy(
    interface = "org.freedesktop.Accounts",
    default_service = "org.freedesktop.Accounts",
    default_path = "/org/freedesktop/Accounts"
)]
trait Accounts {
    fn find_user_by_id(&self, id: i64) -> zbus::Result<OwnedObjectPath>;
}

#[proxy(
    interface = "org.freedesktop.Accounts.User",
    default_service = "org.freedesktop.Accounts",
    default_path = "/org/freedesktop/Accounts"
)]
pub trait User {
    #[zbus(allow_interactive_auth)]
    fn set_icon_file(&self, path: &str) -> zbus::Result<()>;
    #[zbus(allow_interactive_auth)]
    fn set_language(&self, language: &str) -> zbus::Result<()>;
    #[zbus(allow_interactive_auth)]
    fn set_real_name(&self, name: &str) -> zbus::Result<()>;

    #[zbus(property(emits_changed_signal = "false"))]
    fn icon_file(&self) -> zbus::Result<String>;
    #[zbus(property(emits_changed_signal = "false"))]
    fn language(&self) -> zbus::Result<String>;
    #[zbus(property(emits_changed_signal = "false"))]
    fn real_name(&self) -> zbus::Result<String>;

    #[zbus(signal)]
    fn changed(&self) -> zbus::Result<()>;
}

/// Учётная запись того, кто запустил «Настройки».
pub async fn current_user(bus: &Connection) -> zbus::Result<UserProxy<'static>> {
    let id = rustix::process::getuid().as_raw();
    let path = AccountsProxy::new(bus).await?.find_user_by_id(id.into()).await?;
    UserProxy::builder(bus).path(path).build().await
}

struct Profile {
    name: String,
    icon: String,
}

impl Profile {
    async fn read(user: &UserProxy<'_>) -> Self {
        let name = user.real_name().await.unwrap_or_default();
        Self { name, icon: user.icon_file().await.unwrap_or_default() }
    }
}

async fn watch(qt: CxxQtThread<qobject::Account>) -> zbus::Result<()> {
    let user = current_user(&Connection::system().await?).await?;
    let mut changes = user.receive_changed().await?;
    let proxy = user.clone();
    let _ = qt.queue(move |mut account| {
        let mut this = account.as_mut().rust_mut();
        this.available = true;
        this.choice = qt::setting(&QString::from("account/picture"));
        this.user = Some(proxy);
    });
    loop {
        let profile = Profile::read(&user).await;
        let shown = qt.queue(move |account| account.show(profile));
        if shown.is_err() || changes.next().await.is_none() {
            return Ok(());
        }
    }
}

impl cxx_qt::Initialize for qobject::Account {
    fn initialize(mut self: Pin<&mut Self>) {
        self.as_mut().rust_mut().login = QString::from(&*glib::user_name().to_string_lossy());
        let qt = self.qt_thread();
        // Нет AccountsService — нет и блока с фото
        thread::spawn(move || block_on(watch(qt)));
    }
}

impl qobject::Account {
    fn show(mut self: Pin<&mut Self>, Profile { name, icon }: Profile) {
        let mut this = self.as_mut().rust_mut();
        this.real_name = QString::from(&name);
        this.picture = QString::default();
        if fs::metadata(&icon).is_ok_and(|file| file.is_file() && file.len() > 0) {
            this.revision += 1;
            // Файл тот же, а картинка новая: номер не даёт Image взять старую из кэша
            this.picture = QString::from(&format!("{}?{}", file_url(icon.as_ref()), this.revision));
        }
        self.changed();
    }

    fn builtins(&self) -> QStringList {
        strings(files::avatars().iter().map(|path| path.to_string_lossy()))
    }

    fn set_picture(mut self: Pin<&mut Self>, file: &QUrl) -> bool {
        let Some(user) = self.user.clone() else { return false };
        let source = qstring(&local_path(file));
        let target = qt::save_avatar(&source, &qstring(&glib::user_cache_dir().join("hypede")));
        if target.is_empty() {
            self.as_mut().rust_mut().error =
                tr("Account", "This picture can't be opened. Choose a PNG, JPEG, WebP or SVG.");
            self.changed();
            return false;
        }
        let (qt, target) = (self.qt_thread(), target.to_string());
        thread::spawn(move || {
            let result = block_on(user.set_icon_file(&target));
            let profile = block_on(Profile::read(&user));
            let _ = qt.queue(move |mut account| {
                if result.is_ok() {
                    qt::set_setting(&QString::from("account/picture"), &source);
                    account.as_mut().rust_mut().choice = source;
                }
                account.finish(result, profile);
            });
        });
        true
    }

    fn set_real_name(&self, name: &QString) {
        let name = name.to_string().trim().to_owned();
        let Some(user) = self.user.clone() else { return };
        if name == self.real_name.to_string() {
            return;
        }
        let qt = self.qt_thread();
        thread::spawn(move || {
            let result = block_on(user.set_real_name(&name));
            let profile = block_on(Profile::read(&user));
            let _ = qt.queue(move |account| account.finish(result, profile));
        });
    }

    fn finish(mut self: Pin<&mut Self>, result: zbus::Result<()>, profile: Profile) {
        self.as_mut().rust_mut().error = match result {
            Ok(()) => QString::default(),
            Err(error) => tr("Account", "Couldn't save: %1").arg(&QString::from(&message(error))),
        };
        self.show(profile);
    }
}

/// Текст ошибки без её имени на D-Bus.
fn message(error: zbus::Error) -> String {
    match error {
        zbus::Error::MethodError(_, Some(text), _) => text,
        error => error.to_string(),
    }
}
