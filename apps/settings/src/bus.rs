//! D-Bus для модулей: вызовы, чтение свойств и подписка на сигналы.
//!
//! Вызовы ждут ответа, поэтому их место — в фоновом потоке.

use std::{
    collections::{BTreeMap, HashMap},
    io::ErrorKind,
    iter,
    sync::mpsc::Receiver,
    thread,
    time::Duration,
};

use zbus::{
    Connection, DBusError, DynamicType, Error, MatchRule, Message, MessageStream, OwnedObjectPath, OwnedVariant, Type,
    Variant, block_on,
    connection::Builder,
    export::{
        ordered_stream::OrderedStreamExt,
        serde::{Serialize, de::DeserializeOwned},
    },
    match_rule,
};

pub const PROPERTIES: &str = "org.freedesktop.DBus.Properties";

pub type Props = HashMap<String, OwnedVariant>;
/// Ответ GetManagedObjects: путь → интерфейс → свойства.
pub type Objects = BTreeMap<String, HashMap<String, Props>>;

/// Подключение к одной службе. Копии пользуются тем же соединением.
#[derive(Clone)]
pub struct Bus {
    connection: Connection,
    service: &'static str,
}

impl Bus {
    pub fn session(service: &'static str, timeout: Duration) -> zbus::Result<Self> {
        Self::connect(Builder::session(), service, timeout)
    }

    pub fn system(service: &'static str, timeout: Duration) -> zbus::Result<Self> {
        Self::connect(Builder::system(), service, timeout)
    }

    fn connect(builder: Builder<'_>, service: &'static str, timeout: Duration) -> zbus::Result<Self> {
        let connection = block_on(builder.method_timeout(timeout).build())?;
        Ok(Self { connection, service })
    }

    pub fn call<B>(&self, path: &str, interface: &str, method: &str, args: &B) -> zbus::Result<Message>
    where
        B: Serialize + DynamicType,
    {
        block_on(self.connection.call_method(Some(self.service), path, Some(interface), method, args))
    }

    /// Вызов без аргументов, ответ которого нужен.
    pub fn read<R>(&self, path: &str, interface: &str, method: &str) -> zbus::Result<R>
    where
        R: DeserializeOwned + Type,
    {
        self.call(path, interface, method, &())?.body().deserialize()
    }

    pub fn objects(&self, path: &str) -> zbus::Result<Objects> {
        let objects: HashMap<OwnedObjectPath, _> =
            self.read(path, "org.freedesktop.DBus.ObjectManager", "GetManagedObjects")?;
        Ok(objects.into_iter().map(|(path, interfaces)| (path.to_string(), interfaces)).collect())
    }

    pub fn set(&self, path: &str, interface: &str, name: &str, value: Variant<'_>) -> zbus::Result<()> {
        self.call(path, PROPERTIES, "Set", &(interface, name, value)).map(drop)
    }

    pub fn reply<B>(&self, call: &Message, body: &B) -> zbus::Result<()>
    where
        B: Serialize + DynamicType,
    {
        block_on(self.connection.reply(&call.header(), body))
    }

    pub fn reply_error(&self, call: &Message, name: &str, text: &str) -> zbus::Result<()> {
        block_on(self.connection.reply_error(&call.header(), name, &text))
    }

    /// Правило для сигналов этой службы.
    pub fn signals(&self) -> match_rule::Builder<'static> {
        MatchRule::builder().msg_type(zbus::message::Type::Signal).sender(self.service)
    }

    /// Служба запустилась, вышла или сменила владельца. Третий аргумент сигнала — новый владелец.
    pub fn owner_changes(&self) -> match_rule::Builder<'static> {
        MatchRule::builder()
            .msg_type(zbus::message::Type::Signal)
            .sender("org.freedesktop.DBus")
            .member("NameOwnerChanged")
            .arg(0, self.service)
    }

    /// Зовёт `on_message` для каждого сообщения, подходящего под правило, пока он возвращает `true`.
    pub fn listen(
        &self,
        rule: match_rule::Builder<'static>,
        mut on_message: impl FnMut(Message) -> bool + Send + 'static,
    ) -> zbus::Result<()> {
        let mut stream = block_on(MessageStream::for_match_rule(rule.build()?, &self.connection, None))?;
        thread::spawn(move || {
            block_on(async {
                while let Some(message) = stream.next().await {
                    if message.is_ok_and(|m| !on_message(m)) {
                        return;
                    }
                }
            });
        });
        Ok(())
    }
}

/// Ждёт событие и собирает в пачку всё, что пришло за `delay` после него.
pub fn batch<T>(events: &Receiver<T>, delay: Duration) -> Option<Vec<T>> {
    let first = events.recv().ok()?;
    thread::sleep(delay);
    Some(iter::once(first).chain(events.try_iter()).collect())
}

/// Свойство нужного типа; нет такого или тип другой — `None`.
pub fn get<T: TryFrom<OwnedVariant>>(props: &Props, key: &str) -> Option<T> {
    props.get(key)?.clone().try_into().ok()
}

/// Путь объекта из свойства, пустой — если его нет.
pub fn path(props: &Props, key: &str) -> String {
    get::<OwnedObjectPath>(props, key).map(|p| p.to_string()).unwrap_or_default()
}

/// Имя ошибки D-Bus, если её прислала служба.
pub fn error_name(error: &Error) -> String {
    match error {
        Error::MethodError(name, ..) => name.to_string(),
        Error::FDO(error) => error.name().to_string(),
        _ => String::new(),
    }
}

/// Текст ошибки для пользователя, без её имени.
pub fn error_text(error: &Error) -> String {
    match error {
        Error::MethodError(_, Some(text), _) => text.clone(),
        Error::FDO(inner) => inner.description().map_or_else(|| error.to_string(), str::to_owned),
        _ => error.to_string(),
    }
}

/// Служба не ответила вовремя.
pub fn timed_out(error: &Error) -> bool {
    matches!(error, Error::InputOutput(e) if e.kind() == ErrorKind::TimedOut)
        || error_name(error) == "org.freedesktop.DBus.Error.NoReply"
}

#[cfg(test)]
mod tests {
    use std::sync::mpsc::channel;

    use super::*;

    #[test]
    fn properties_are_read_by_type() {
        let props = Props::from([
            ("State".into(), OwnedVariant::from(100u32)),
            ("Device".into(), OwnedObjectPath::try_from("/a/b").unwrap().into_inner().into()),
        ]);
        assert_eq!(get::<u32>(&props, "State"), Some(100));
        assert_eq!(get::<bool>(&props, "State"), None);
        assert_eq!(get::<u32>(&props, "Missing"), None);
        assert_eq!(path(&props, "Device"), "/a/b");
        assert_eq!(path(&props, "State"), "");
    }

    #[test]
    fn events_are_batched() {
        let (events, queue) = channel();
        for i in 0..3 {
            events.send(i).unwrap();
        }
        assert_eq!(batch(&queue, Duration::ZERO), Some(vec![0, 1, 2]));
        drop(events);
        assert_eq!(batch(&queue, Duration::ZERO), None);
    }

    #[test]
    fn service_errors_lose_their_name() {
        let error = Error::FDO(Box::new(zbus::fdo::Error::AccessDenied("Нет прав".into())));
        assert_eq!(error_text(&error), "Нет прав");
        assert_eq!(error_name(&error), "org.freedesktop.DBus.Error.AccessDenied");
        assert!(!timed_out(&error));
        assert!(timed_out(&Error::from(std::io::Error::from(ErrorKind::TimedOut))));
    }
}
