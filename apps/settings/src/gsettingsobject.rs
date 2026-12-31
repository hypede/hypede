//! Мост между QML и GSettings.

use std::{cell::RefCell, collections::HashMap, pin::Pin};

use cxx_qt::{CxxQtThread, CxxQtType, Threading};
use cxx_qt_lib::{QObjectExt, QString, QStringList, QVariant, QVariantValue};
use gio::{SettingsBackend, SettingsSchema, SettingsSchemaKey, SettingsSchemaSource, glib, prelude::*};
use glib::{Variant, VariantTy};

use crate::values::{text, value};

#[cxx_qt::bridge]
pub mod qobject {
    unsafe extern "C++" {
        include!("cxx-qt-lib/qstring.h");
        type QString = cxx_qt_lib::QString;
        include!("cxx-qt-lib/qstringlist.h");
        type QStringList = cxx_qt_lib::QStringList;
        include!("cxx-qt-lib/qvariant.h");
        type QVariant = cxx_qt_lib::QVariant;
        include!("cxx-qt-lib/common.h");
    }

    extern "RustQt" {
        #[qobject]
        #[qml_element]
        #[qml_uncreatable]
        #[qproperty(bool, valid, READ, CONSTANT)]
        #[qproperty(QString, schema_id, cxx_name = "schemaId", READ, CONSTANT)]
        #[qproperty(i32, revision, READ, NOTIFY = revision_changed)]
        type GSettingsObject = super::GSettingsObjectRust;

        #[qsignal]
        #[cxx_name = "revisionChanged"]
        fn revision_changed(self: Pin<&mut GSettingsObject>);

        #[qsignal]
        fn changed(self: Pin<&mut GSettingsObject>, key: &QString);

        #[qinvokable]
        #[cxx_name = "hasKey"]
        fn has_key(self: &GSettingsObject, key: &QString) -> bool;

        #[qinvokable]
        fn value(self: &GSettingsObject, key: &QString) -> QVariant;

        #[qinvokable]
        #[cxx_name = "setValue"]
        fn set_value(self: &GSettingsObject, key: &QString, value: &QVariant) -> bool;

        #[qinvokable]
        fn reset(self: &GSettingsObject, key: &QString);

        /// Значения ключа-перечисления
        #[qinvokable]
        fn choices(self: &GSettingsObject, key: &QString) -> QStringList;

        /// Раскладки клавиатуры a(ss) в виде «xkb:us», «ibus:anthy»
        #[qinvokable]
        fn tuples(self: &GSettingsObject, key: &QString) -> QStringList;

        #[qinvokable]
        #[cxx_name = "setTuples"]
        fn set_tuples(self: &GSettingsObject, key: &QString, items: &QStringList) -> bool;
    }

    extern "RustQt" {
        #[qobject]
        #[qml_element]
        #[qml_singleton]
        type GSettingsHub = super::GSettingsHubRust;

        /// «Настройки» сами записали значение
        #[qsignal]
        fn written(self: Pin<&mut GSettingsHub>);

        #[qinvokable]
        fn schema(self: Pin<&mut GSettingsHub>, schema_id: &QString) -> *mut GSettingsObject;

        #[qinvokable]
        #[cxx_name = "schemaAt"]
        fn schema_at(self: Pin<&mut GSettingsHub>, schema_id: &QString, path: &QString) -> *mut GSettingsObject;

        #[qinvokable]
        #[cxx_name = "hasSchema"]
        fn has_schema(self: &GSettingsHub, schema_id: &QString) -> bool;
    }

    impl cxx_qt::Threading for GSettingsObject {}
    impl cxx_qt::Threading for GSettingsHub {}

    #[namespace = "rust::cxxqtlib1"]
    unsafe extern "C++" {
        #[cxx_name = "make_unique"]
        fn new_object() -> UniquePtr<GSettingsObject>;
    }
}

use qobject::{GSettingsHub, GSettingsObject};

struct Settings {
    schema: SettingsSchema,
    settings: gio::Settings,
}

#[derive(Default)]
pub struct GSettingsObjectRust {
    valid: bool,
    schema_id: QString,
    revision: i32,
    inner: Option<Settings>,
    hub: Option<Box<CxxQtThread<GSettingsHub>>>,
}

#[derive(Default)]
pub struct GSettingsHubRust {
    cache: RefCell<HashMap<(String, String), *mut GSettingsObject>>,
}

fn find_schema(id: &str) -> Option<SettingsSchema> {
    SettingsSchemaSource::default()?.lookup(id, true)
}

fn open_schema(schema: &SettingsSchema, path: &str) -> Option<gio::Settings> {
    // Без пути схему без своего пути открыть нельзя: gio завершит программу
    if schema.path().is_none() && path.is_empty() {
        return None;
    }
    Some(gio::Settings::new_full(schema, SettingsBackend::NONE, (!path.is_empty()).then_some(path)))
}

/// Настройки по имени схемы, если она установлена.
pub fn open(id: &str) -> Option<gio::Settings> {
    open_schema(&find_schema(id)?, "")
}

impl GSettingsHub {
    fn schema(self: Pin<&mut Self>, schema_id: &QString) -> *mut GSettingsObject {
        self.schema_at(schema_id, &QString::default())
    }

    fn schema_at(mut self: Pin<&mut Self>, schema_id: &QString, path: &QString) -> *mut GSettingsObject {
        let key = (schema_id.to_string(), path.to_string());
        if let Some(&object) = self.cache.borrow().get(&key) {
            return object;
        }
        let mut object = qobject::new_object();
        object.pin_mut().open(&key.0, &key.1, self.qt_thread());
        // Объект с родителем QML не удаляет
        object.pin_mut().set_parent(self.as_mut());
        let object = object.into_raw();
        self.cache.borrow_mut().insert(key, object);
        object
    }

    fn has_schema(&self, schema_id: &QString) -> bool {
        find_schema(&schema_id.to_string()).is_some()
    }
}

impl GSettingsObject {
    fn open(mut self: Pin<&mut Self>, schema_id: &str, path: &str, hub: CxxQtThread<GSettingsHub>) {
        let qt = self.qt_thread();
        let mut this = self.as_mut().rust_mut();
        this.schema_id = QString::from(schema_id);
        this.hub = Some(Box::new(hub));
        let Some(schema) = find_schema(schema_id) else { return };
        let Some(settings) = open_schema(&schema, path) else { return };
        settings.connect_changed(None, move |_, key| {
            let key = QString::from(key);
            let _ = qt.queue(move |mut object| {
                object.as_mut().rust_mut().revision += 1;
                object.as_mut().changed(&key);
                object.revision_changed();
            });
        });
        this.valid = true;
        this.inner = Some(Settings { schema, settings });
    }

    /// Настройки и имя ключа, если такой ключ есть.
    fn find(&self, key: &QString) -> Option<(&Settings, String)> {
        let inner = self.inner.as_ref()?;
        let key = key.to_string();
        inner.schema.has_key(&key).then_some((inner, key))
    }

    fn has_key(&self, key: &QString) -> bool {
        self.find(key).is_some()
    }

    fn value(&self, key: &QString) -> QVariant {
        self.find(key).map(|(inner, key)| to_qt(&inner.settings.value(&key))).unwrap_or_default()
    }

    fn set_value(&self, key: &QString, value: &QVariant) -> bool {
        let Some((inner, key)) = self.find(key) else { return false };
        let schema_key = inner.schema.key(&key);
        let ok = from_qt(value, &schema_key.value_type())
            .is_some_and(|value| schema_key.range_check(&value) && inner.settings.set_value(&key, &value).is_ok());
        if ok && let Some(hub) = &self.hub {
            let _ = hub.queue(|hub| hub.written());
        }
        ok
    }

    fn reset(&self, key: &QString) {
        if let Some((inner, key)) = self.find(key) {
            inner.settings.reset(&key);
        }
    }

    fn choices(&self, key: &QString) -> QStringList {
        self.find(key).map(|(inner, key)| strings(enum_values(&inner.schema.key(&key)))).unwrap_or_default()
    }

    fn tuples(&self, key: &QString) -> QStringList {
        let pairs = self.find(key).and_then(|(inner, key)| inner.settings.value(&key).get::<Vec<(String, String)>>());
        strings(pairs.unwrap_or_default().into_iter().map(|(kind, id)| format!("{kind}:{id}")))
    }

    fn set_tuples(&self, key: &QString, items: &QStringList) -> bool {
        let Some((inner, key)) = self.find(key) else { return false };
        let pairs = parse_pairs(items.iter().map(QString::to_string)).to_variant();
        inner.schema.key(&key).value_type() == *pairs.type_() && inner.settings.set_value(&key, &pairs).is_ok()
    }
}

fn strings(items: impl IntoIterator<Item = String>) -> QStringList {
    items.into_iter().map(|item| QString::from(&item)).collect()
}

fn parse_pairs(items: impl Iterator<Item = String>) -> Vec<(String, String)> {
    items
        .filter_map(|item| {
            let (kind, id) = item.split_once(':')?;
            (!kind.is_empty()).then(|| (kind.to_owned(), id.to_owned()))
        })
        .collect()
}

fn enum_values(key: &SettingsSchemaKey) -> Vec<String> {
    match key.range().get::<(String, Variant)>() {
        Some((kind, values)) if kind == "enum" => values.get().unwrap_or_default(),
        _ => Vec::new(),
    }
}

fn to_qt(variant: &Variant) -> QVariant {
    fn get<T: glib::variant::FromVariant + QVariantValue>(variant: &Variant) -> QVariant {
        variant.get::<T>().map(value).unwrap_or_default()
    }
    match variant.type_().as_str() {
        "b" => get::<bool>(variant),
        "i" => get::<i32>(variant),
        "u" => get::<u32>(variant),
        "x" => get::<i64>(variant),
        "t" => get::<u64>(variant),
        "d" => get::<f64>(variant),
        "s" => text(variant.str().unwrap_or_default()),
        "as" => value(strings(variant.get::<Vec<String>>().unwrap_or_default())),
        _ => text(&variant.print(false)),
    }
}

/// Приводит значение из QML к типу ключа.
fn from_qt(value: &QVariant, ty: &VariantTy) -> Option<Variant> {
    Some(match ty.as_str() {
        "b" => value.value_or_default::<bool>().to_variant(),
        "i" => value.value_or_default::<i32>().to_variant(),
        "u" => value.value_or_default::<u32>().to_variant(),
        "x" => value.value_or_default::<i64>().to_variant(),
        "t" => value.value_or_default::<u64>().to_variant(),
        "d" => value.value_or_default::<f64>().to_variant(),
        "s" => value.value_or_default::<QString>().to_string().to_variant(),
        "as" => value.value_or_default::<QStringList>().iter().map(QString::to_string).collect::<Vec<_>>().to_variant(),
        _ => return None,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn numbers_take_type_of_key() {
        let cast = |qt: QVariant, ty| from_qt(&qt, VariantTy::new(ty).unwrap()).map(|v| v.print(true).to_string());
        assert_eq!(cast(value(2.0), "i").as_deref(), Some("2"));
        assert_eq!(cast(value(3), "u").as_deref(), Some("uint32 3"));
        assert_eq!(cast(value(1), "d").as_deref(), Some("1.0"));
        assert_eq!(cast(text("да"), "s").as_deref(), Some("'да'"));
        assert_eq!(cast(value(strings(["a".into(), "b".into()])), "as").as_deref(), Some("['a', 'b']"));
        assert_eq!(cast(value(1), "(ii)"), None);
    }

    #[test]
    fn variants_become_qt_values() {
        assert_eq!(to_qt(&true.to_variant()).value(), Some(true));
        assert_eq!(to_qt(&0.5.to_variant()).value(), Some(0.5));
        assert_eq!(to_qt(&vec!["a", "b"].to_variant()).value::<QStringList>().map(|l| l.len()), Some(2));
        assert_eq!(to_qt(&(1, 2).to_variant()), text("(1, 2)"));
    }

    #[test]
    fn pairs_need_kind() {
        let items = ["xkb:us+dvorak", "ibus:m17n:ru", ":x", "us"].map(str::to_owned);
        let pairs = [("xkb", "us+dvorak"), ("ibus", "m17n:ru")].map(|(a, b)| (a.to_owned(), b.to_owned()));
        assert_eq!(parse_pairs(items.into_iter()), pairs);
    }
}
