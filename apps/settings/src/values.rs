//! Значения для QML: словари и списки QVariant.

use cxx_qt_lib::{QList, QMap, QMapPair_QString_QVariant, QString, QVariant, QVariantValue};

pub type Map = QMap<QMapPair_QString_QVariant>;
pub type List = QList<QVariant>;

pub fn text(value: &str) -> QVariant {
    QVariant::from(&QString::from(value))
}

pub fn value<T: QVariantValue>(value: T) -> QVariant {
    QVariant::from(&value)
}

/// Словарь: `map([("name", text("Динамик")), ("volume", value(0.5))])`.
pub fn map<const N: usize>(pairs: [(&str, QVariant); N]) -> QVariant {
    let mut map = Map::default();
    for (key, value) in pairs {
        map.insert(QString::from(key), value);
    }
    QVariant::from(&map)
}

pub fn list(items: impl IntoIterator<Item = QVariant>) -> List {
    let mut list = List::default();
    for item in items {
        list.append(item);
    }
    list
}

#[cxx::bridge]
mod ffi {
    unsafe extern "C++" {
        include!("cxx-qt-lib/qstring.h");
        type QString = cxx_qt_lib::QString;
        include!("hypede-settings/src/translate.h");
        fn translate(context: &str, text: &str) -> QString;
    }
}

/// Перевод строки. Строку нужно ещё записать в `messages.h`: lupdate не читает Rust.
pub fn tr(context: &str, text: &str) -> QString {
    ffi::translate(context, text)
}
