//! То из Qt и KDE, к чему нет привязок в cxx-qt-lib (реализация — в `qt.h`).

#[cxx::bridge(namespace = "qt")]
mod ffi {
    #[namespace = ""]
    unsafe extern "C++" {
        include!("cxx-qt-lib/qstring.h");
        type QString = cxx_qt_lib::QString;
        include!("cxx-qt-lib/qstringlist.h");
        type QStringList = cxx_qt_lib::QStringList;
        include!("cxx-qt-lib/qurl.h");
        type QUrl = cxx_qt_lib::QUrl;
    }

    unsafe extern "C++" {
        include!("hypede-settings/src/qt.h");
        #[cxx_name = "kfVersion"]
        fn kf_version() -> QString;
        #[cxx_name = "qtVersion"]
        fn qt_version() -> QString;
        #[cxx_name = "openUrl"]
        fn open_url(url: &QUrl) -> bool;
        #[cxx_name = "fontFamilies"]
        fn font_families() -> QStringList;
        #[cxx_name = "currentLocale"]
        fn current_locale() -> QString;
        #[cxx_name = "localeName"]
        fn locale_name(code: &QString) -> QString;
        #[cxx_name = "formatSample"]
        fn format_sample(code: &QString) -> QString;
        #[cxx_name = "formatSize"]
        fn format_size(bytes: i64) -> QString;
        #[cxx_name = "canReadImageFormat"]
        fn can_read_image_format(extension: &str) -> bool;
        #[cxx_name = "canReadImage"]
        fn can_read_image(path: &QString) -> bool;
        #[cxx_name = "saveAvatar"]
        fn save_avatar(source: &QString, dir: &QString) -> QString;
        fn setting(key: &QString) -> QString;
        #[cxx_name = "setSetting"]
        fn set_setting(key: &QString, value: &QString);
    }
}

pub use ffi::*;
