//! Bluetooth: BlueZ по D-Bus и агент, который спрашивает код при сопряжении.

use std::{
    pin::Pin,
    sync::mpsc::{Sender, channel},
    thread,
    time::Duration,
};

use cxx_qt::{CxxQtThread, CxxQtType, Threading};
use cxx_qt_lib::{QString, QVariant};
use gio::glib::CollationKey;
use zbus::{MatchRule, Message, ObjectPath, OwnedObjectPath, Variant};

use crate::{
    bus::{Bus, Objects, Props, batch, error_name, error_text, get, path},
    values::{List, Map, list, map, text, value},
};

#[cxx_qt::bridge]
pub mod qobject {
    unsafe extern "C++" {
        include!("cxx-qt-lib/qstring.h");
        type QString = cxx_qt_lib::QString;
        include!("cxx-qt-lib/core/qlist/qlist_QVariant.h");
        type QList_QVariant = cxx_qt_lib::QList<cxx_qt_lib::QVariant>;
        include!("cxx-qt-lib/core/qmap/qmap_QString_QVariant.h");
        type QMap_QString_QVariant = cxx_qt_lib::QMap<cxx_qt_lib::QMapPair_QString_QVariant>;
    }

    extern "RustQt" {
        #[qobject]
        #[qml_element]
        #[qml_singleton]
        #[qproperty(bool, available, READ, NOTIFY = changed)]
        #[qproperty(QList_QVariant, adapters, READ, NOTIFY = changed)]
        #[qproperty(QString, adapter, READ, WRITE = set_adapter, NOTIFY = changed)]
        #[qproperty(QList_QVariant, devices, READ, NOTIFY = changed)]
        #[qproperty(QMap_QString_QVariant, request, READ, NOTIFY = request_changed)]
        type Bluetooth = super::BluetoothRust;

        #[qsignal]
        fn changed(self: Pin<&mut Bluetooth>);

        #[qsignal]
        #[cxx_name = "requestChanged"]
        fn request_changed(self: Pin<&mut Bluetooth>);

        #[qsignal]
        fn failed(self: Pin<&mut Bluetooth>, message: &QString);

        #[cxx_name = "setAdapter"]
        fn set_adapter(self: Pin<&mut Bluetooth>, path: QString);

        #[qinvokable]
        #[cxx_name = "setPowered"]
        fn set_powered(self: &Bluetooth, adapter: &QString, powered: bool);

        #[qinvokable]
        #[cxx_name = "setDiscoverable"]
        fn set_discoverable(self: &Bluetooth, adapter: &QString, discoverable: bool);

        #[qinvokable]
        #[cxx_name = "setAlias"]
        fn set_alias(self: &Bluetooth, adapter: &QString, alias: &QString);

        /// Поиск идёт, пока страница открыта.
        #[qinvokable]
        #[cxx_name = "setDiscovery"]
        fn set_discovery(self: Pin<&mut Bluetooth>, on: bool);

        #[qinvokable]
        fn pair(self: &Bluetooth, device: &QString);

        #[qinvokable]
        #[cxx_name = "connectDevice"]
        fn connect_device(self: &Bluetooth, device: &QString);

        #[qinvokable]
        #[cxx_name = "disconnectDevice"]
        fn disconnect_device(self: &Bluetooth, device: &QString);

        #[qinvokable]
        fn remove(self: &Bluetooth, device: &QString);

        #[qinvokable]
        #[cxx_name = "answer"]
        fn answer_empty(self: Pin<&mut Bluetooth>, accept: bool);

        #[qinvokable]
        fn answer(self: Pin<&mut Bluetooth>, accept: bool, value: &QString);
    }

    impl cxx_qt::Threading for Bluetooth {}
    impl cxx_qt::Initialize for Bluetooth {}
}

const SERVICE: &str = "org.bluez";
const PATH: &str = "/org/bluez";
const ADAPTER: &str = "org.bluez.Adapter1";
const DEVICE: &str = "org.bluez.Device1";
const BATTERY: &str = "org.bluez.Battery1";
const AGENT_MANAGER: &str = "org.bluez.AgentManager1";
const AGENT: &str = "org.bluez.Agent1";
const AGENT_PATH: &str = "/dev/hypede/Settings/BluetoothAgent";
const RFKILL: &str = "org.gnome.SettingsDaemon.Rfkill";
const RFKILL_PATH: &str = "/org/gnome/SettingsDaemon/Rfkill";

#[derive(Default)]
pub struct BluetoothRust {
    available: bool,
    adapters: List,
    adapter: QString,
    devices: List,
    request: Map,
    state: State,
    question: Option<Question>,
    /// Вызов BlueZ, который ждёт ответа пользователя.
    pending: Option<Message>,
    discovery_wanted: bool,
    /// Адаптер, на котором поиск уже запущен.
    discovering_on: String,
    bus: Option<Bus>,
    events: Option<Sender<Event>>,
}

enum Event {
    State,
    /// BlueZ запустился (`true`) или вышел: агента и поиск нужно включить заново.
    Restarted(bool),
}

impl cxx_qt::Initialize for qobject::Bluetooth {
    fn initialize(mut self: Pin<&mut Self>) {
        let (events, queue) = channel();
        self.as_mut().rust_mut().events = Some(events.clone());
        let qt = self.qt_thread();
        thread::spawn(move || {
            // Сопряжение ждёт, пока пользователь сверит код
            let Ok(bus) = Bus::system(SERVICE, Duration::from_secs(60)) else { return };
            let restarted = events.clone();
            let _ = bus.listen(bus.owner_changes(), move |change| {
                let owner = change.body().deserialize::<(String, String, String)>().map(|(.., new)| new);
                restarted.send(Event::Restarted(owner.is_ok_and(|o| !o.is_empty()))).is_ok()
            });
            let _ = bus.listen(bus.signals(), move |_| events.send(Event::State).is_ok());
            let _ = serve_agent(&bus, qt.clone());
            register_agent(&bus, &qt);
            loop {
                let state = bus.objects("/").map(|o| State::new(&o)).unwrap_or_default();
                let handle = bus.clone();
                if qt.queue(move |bluetooth| bluetooth.show(handle, state)).is_err() {
                    return;
                }
                let Some(events) = batch(&queue, Duration::from_millis(200)) else { return };
                if events.iter().any(|e| matches!(e, Event::Restarted(_))) {
                    let _ = qt.queue(|mut b| b.as_mut().rust_mut().discovering_on.clear());
                }
                if events.iter().any(|e| matches!(e, Event::Restarted(true))) {
                    register_agent(&bus, &qt);
                }
            }
        });
    }
}

type Qt = CxxQtThread<qobject::Bluetooth>;

fn report(qt: &Qt, error: &zbus::Error) {
    let quiet = ["org.bluez.Error.AuthenticationCanceled", "org.bluez.Error.AlreadyExists"];
    if !quiet.contains(&error_name(error).as_str()) {
        let message = error_text(error);
        let _ = qt.queue(move |bluetooth| bluetooth.failed(&QString::from(&message)));
    }
}

fn register_agent(bus: &Bus, qt: &Qt) {
    let agent = ObjectPath::from_static_str_unchecked(AGENT_PATH);
    let registered = bus
        .call(PATH, AGENT_MANAGER, "RegisterAgent", &(&agent, "KeyboardDisplay"))
        .and_then(|_| bus.call(PATH, AGENT_MANAGER, "RequestDefaultAgent", &(&agent,)));
    if let Err(error) = registered {
        report(qt, &error);
    }
}

/// Вопросы BlueZ приходят обычными вызовами. Ответ на них даёт пользователь, поэтому
/// вызов уходит в поток Qt и ждёт там.
fn serve_agent(bus: &Bus, qt: Qt) -> zbus::Result<()> {
    let rule = MatchRule::builder().msg_type(zbus::message::Type::MethodCall).path(AGENT_PATH).interface(AGENT);
    bus.listen(rule, move |call| qt.queue(move |bluetooth| bluetooth.agent_called(call)).is_ok())
}

impl qobject::Bluetooth {
    fn show(mut self: Pin<&mut Self>, bus: Bus, state: State) {
        let mut this = self.as_mut().rust_mut();
        this.bus = Some(bus);
        this.state = state;
        let selected = this.adapter.to_string();
        if this.state.adapter(&selected).is_none() {
            this.adapter = this.state.adapters.first().map_or_else(QString::default, |a| QString::from(&a.path));
        }
        self.update();
    }

    fn update(mut self: Pin<&mut Self>) {
        let mut this = self.as_mut().rust_mut();
        let adapter = this.adapter.to_string();
        this.available = !this.state.adapters.is_empty();
        this.adapters = list(this.state.adapters.iter().map(Adapter::to_qml));
        this.devices = list(this.state.listed(&adapter).into_iter().map(Device::to_qml));
        self.as_mut().update_discovery();
        self.changed();
    }

    fn set_adapter(mut self: Pin<&mut Self>, path: QString) {
        if path != self.adapter && self.state.adapter(&path.to_string()).is_some() {
            self.as_mut().rust_mut().adapter = path;
            self.update();
        }
    }

    /// Вызов BlueZ в фоне: ошибка уходит в `failed`, затем состояние читается заново.
    fn run<T>(&self, job: impl FnOnce(&Bus) -> zbus::Result<T> + Send + 'static) {
        let (Some(bus), Some(events)) = (self.bus.clone(), self.events.clone()) else { return };
        let qt = self.qt_thread();
        thread::spawn(move || {
            if let Err(error) = job(&bus) {
                report(&qt, &error);
            }
            let _ = events.send(Event::State);
        });
    }

    fn set(&self, path: &QString, name: &'static str, value: impl Into<Variant<'static>>) {
        let (path, value) = (path.to_string(), value.into());
        self.run(move |bus| bus.set(&path, ADAPTER, name, value));
    }

    fn set_powered(&self, adapter: &QString, powered: bool) {
        if !powered {
            self.set(adapter, "Powered", false);
            return;
        }
        let adapter = adapter.to_string();
        self.run(move |bus| {
            // Режим «в самолёте» держит адаптер выключенным. Без gnome-settings-daemon его и нет
            let _ = Bus::session(RFKILL, Duration::from_secs(2))
                .and_then(|rfkill| rfkill.set(RFKILL_PATH, RFKILL, "BluetoothAirplaneMode", false.into()));
            bus.set(&adapter, ADAPTER, "Powered", true.into())
        });
    }

    fn set_discoverable(&self, adapter: &QString, discoverable: bool) {
        self.set(adapter, "Discoverable", discoverable);
    }

    fn set_alias(&self, adapter: &QString, alias: &QString) {
        let alias = alias.to_string();
        if !alias.trim().is_empty() {
            self.set(adapter, "Alias", alias.trim().to_owned());
        }
    }

    fn set_discovery(mut self: Pin<&mut Self>, on: bool) {
        self.as_mut().rust_mut().discovery_wanted = on;
        self.update_discovery();
    }

    fn update_discovery(mut self: Pin<&mut Self>) {
        let adapter = self.adapter.to_string();
        let powered = self.state.adapter(&adapter).is_some_and(|a| a.powered);
        let wanted = if self.discovery_wanted && powered { adapter } else { String::new() };
        if wanted == self.discovering_on {
            return;
        }
        let old = std::mem::replace(&mut self.as_mut().rust_mut().discovering_on, wanted.clone());
        let old = Some(old).filter(|old| self.state.adapter(old).is_some());
        self.run(move |bus| {
            if let Some(old) = old {
                // Поиск мог уже закончиться сам
                let _ = bus.call(&old, ADAPTER, "StopDiscovery", &());
            }
            if !wanted.is_empty() {
                bus.call(&wanted, ADAPTER, "StartDiscovery", &())?;
            }
            Ok(())
        });
    }

    fn pair(&self, device: &QString) {
        let device = device.to_string();
        let qt = self.qt_thread();
        self.run(move |bus| {
            bus.call(&device, DEVICE, "Pair", &())?;
            // Код на экране больше не нужен
            let _ = qt.queue(|bluetooth| {
                if matches!(bluetooth.question, Some(Question::Display(_))) {
                    bluetooth.ask(None, "");
                }
            });
            if let Err(error) = bus.set(&device, DEVICE, "Trusted", true.into()) {
                report(&qt, &error);
            }
            bus.call(&device, DEVICE, "Connect", &())
        });
    }

    fn device_call(&self, device: &QString, method: &'static str) {
        let device = device.to_string();
        self.run(move |bus| bus.call(&device, DEVICE, method, &()));
    }

    fn connect_device(&self, device: &QString) {
        self.device_call(device, "Connect");
    }

    fn disconnect_device(&self, device: &QString) {
        self.device_call(device, "Disconnect");
    }

    fn remove(&self, device: &QString) {
        let device = device.to_string();
        let adapter = self.state.device(&device).map_or_else(|| self.adapter.to_string(), |d| d.adapter.clone());
        self.run(move |bus| {
            bus.call(&adapter, ADAPTER, "RemoveDevice", &(ObjectPath::try_from(device.as_str())?,))
        });
    }

    // Агент

    fn agent_called(mut self: Pin<&mut Self>, call: Message) {
        let Some(bus) = self.bus.clone() else { return };
        match Request::parse(&call) {
            Some(Request::Cancel) => {
                self.as_mut().rust_mut().pending = None;
                self.ask(None, "");
            }
            Some(Request::Service(device)) if self.is_trusted(&device) => reply(&bus, call, Answer::Done),
            Some(Request::Ask(device, question)) => self.question(&bus, call, &device, question),
            Some(Request::Service(device)) => self.question(&bus, call, &device, Question::Authorize),
            None => reply(&bus, call, Answer::Error("org.freedesktop.DBus.Error.UnknownMethod", "Unknown method")),
        }
    }

    /// Новый вопрос отменяет прежний. Код для показа ответа не ждёт.
    fn question(mut self: Pin<&mut Self>, bus: &Bus, call: Message, device: &str, question: Question) {
        if let Some(old) = self.as_mut().rust_mut().pending.take() {
            reply(bus, old, Answer::Error("org.bluez.Error.Canceled", "Canceled"));
        }
        if matches!(question, Question::Display(_)) {
            reply(bus, call, Answer::Done);
        } else {
            self.as_mut().rust_mut().pending = Some(call);
        }
        let name = self.state.device(device).map(|d| d.name.clone()).unwrap_or_default();
        self.ask(Some(question), &name);
    }

    fn ask(mut self: Pin<&mut Self>, question: Option<Question>, device: &str) {
        let mut this = self.as_mut().rust_mut();
        this.request = Map::default();
        if let Some(question) = &question {
            let (kind, code) = question.to_qml();
            for (key, value) in [("kind", kind), ("device", device), ("code", code)] {
                this.request.insert(QString::from(key), text(value));
            }
        }
        this.question = question;
        self.request_changed();
    }

    fn is_trusted(&self, device: &str) -> bool {
        self.state.device(device).is_some_and(|d| d.paired && d.trusted && d.adapter == self.adapter.to_string())
    }

    fn answer_empty(self: Pin<&mut Self>, accept: bool) {
        self.answer(accept, &QString::default());
    }

    fn answer(mut self: Pin<&mut Self>, accept: bool, value: &QString) {
        let pending = self.as_mut().rust_mut().pending.take();
        if let (Some(bus), Some(call)) = (&self.bus, pending) {
            let answer = match self.question {
                _ if !accept => Answer::Error("org.bluez.Error.Rejected", "Rejected"),
                Some(Question::Pin) => Answer::Pin(value.to_string()),
                Some(Question::Passkey) => Answer::Passkey(value.to_string().trim().parse().unwrap_or(0)),
                _ => Answer::Done,
            };
            reply(bus, call, answer);
        }
        self.ask(None, "");
    }
}

/// Что BlueZ просит у агента.
#[derive(Debug, PartialEq)]
enum Request {
    Ask(String, Question),
    /// Устройство подключается к службе: доверенным можно без вопроса.
    Service(String),
    Cancel,
}

/// Вопрос пользователю.
#[derive(Debug, PartialEq)]
enum Question {
    Pin,
    Passkey,
    Display(String),
    Confirm(String),
    Authorize,
}

enum Answer {
    Done,
    Pin(String),
    Passkey(u32),
    Error(&'static str, &'static str),
}

impl Request {
    fn parse(call: &Message) -> Option<Self> {
        let header = call.header();
        let body = call.body();
        let device = || body.deserialize::<OwnedObjectPath>().ok().map(|d| d.to_string());
        let code = |code: u32| format!("{code:06}");
        let (device, question) = match header.member()?.as_str() {
            "Release" | "Cancel" => return Some(Self::Cancel),
            "AuthorizeService" => {
                let (device, _): (OwnedObjectPath, String) = body.deserialize().ok()?;
                return Some(Self::Service(device.to_string()));
            }
            "RequestPinCode" => (device()?, Question::Pin),
            "RequestPasskey" => (device()?, Question::Passkey),
            "RequestAuthorization" => (device()?, Question::Authorize),
            "DisplayPinCode" => {
                let (device, pin): (OwnedObjectPath, String) = body.deserialize().ok()?;
                (device.to_string(), Question::Display(pin))
            }
            "DisplayPasskey" => {
                let (device, passkey, _): (OwnedObjectPath, u32, u16) = body.deserialize().ok()?;
                (device.to_string(), Question::Display(code(passkey)))
            }
            "RequestConfirmation" => {
                let (device, passkey): (OwnedObjectPath, u32) = body.deserialize().ok()?;
                (device.to_string(), Question::Confirm(code(passkey)))
            }
            _ => return None,
        };
        Some(Self::Ask(device, question))
    }
}

impl Question {
    fn to_qml(&self) -> (&str, &str) {
        match self {
            Self::Pin => ("pin", ""),
            Self::Passkey => ("passkey", ""),
            Self::Display(code) => ("display", code),
            Self::Confirm(code) => ("confirm", code),
            Self::Authorize => ("authorize", ""),
        }
    }
}

fn reply(bus: &Bus, call: Message, answer: Answer) {
    let bus = bus.clone();
    thread::spawn(move || {
        // Если BlueZ уже не ждёт ответа, делать нечего
        let _ = match answer {
            Answer::Done => bus.reply(&call, &()),
            Answer::Pin(pin) => bus.reply(&call, &pin),
            Answer::Passkey(passkey) => bus.reply(&call, &passkey),
            Answer::Error(name, text) => bus.reply_error(&call, name, text),
        };
    });
}

#[derive(Default)]
struct State {
    adapters: Vec<Adapter>,
    devices: Vec<Device>,
}

struct Adapter {
    path: String,
    name: String,
    address: String,
    powered: bool,
    discoverable: bool,
    discovering: bool,
}

struct Device {
    path: String,
    adapter: String,
    name: String,
    address: String,
    icon: String,
    /// Устройство само назвало имя, а не только адрес.
    named: bool,
    paired: bool,
    connected: bool,
    trusted: bool,
    battery: Option<u8>,
    rssi: i16,
}

impl State {
    fn new(objects: &Objects) -> Self {
        let mut state = Self::default();
        for (path, interfaces) in objects {
            state.adapters.extend(interfaces.get(ADAPTER).map(|props| Adapter::new(path, props)));
            state.devices.extend(
                interfaces.get(DEVICE).map(|props| Device::new(path, props, interfaces.get(BATTERY))),
            );
        }
        state
    }

    fn adapter(&self, path: &str) -> Option<&Adapter> {
        self.adapters.iter().find(|a| a.path == path)
    }

    fn device(&self, path: &str) -> Option<&Device> {
        self.devices.iter().find(|d| d.path == path)
    }

    /// Устройства адаптера: подключённые, сопряжённые, затем найденные — от ближних к дальним.
    fn listed(&self, adapter: &str) -> Vec<&Device> {
        let mut devices: Vec<_> =
            self.devices.iter().filter(|d| d.adapter == adapter && (d.paired || d.named)).collect();
        devices.sort_by_cached_key(|d| {
            let (rank, distance) = match d {
                Device { connected: true, .. } => (0, 0),
                Device { paired: true, .. } => (1, 0),
                _ => (2, -i32::from(d.rssi)),
            };
            (rank, distance, CollationKey::from(&d.name))
        });
        devices
    }
}

impl Adapter {
    fn new(path: &str, props: &Props) -> Self {
        let flag = |key| get(props, key).unwrap_or_default();
        Self {
            path: path.to_owned(),
            name: get(props, "Alias").unwrap_or_default(),
            address: get(props, "Address").unwrap_or_default(),
            powered: flag("Powered"),
            discoverable: flag("Discoverable"),
            discovering: flag("Discovering"),
        }
    }

    fn to_qml(&self) -> QVariant {
        map([
            ("path", text(&self.path)),
            ("name", text(&self.name)),
            ("address", text(&self.address)),
            ("interface", text(self.path.rsplit('/').next().unwrap_or_default())),
            ("powered", value(self.powered)),
            ("discoverable", value(self.discoverable)),
            ("discovering", value(self.discovering)),
        ])
    }
}

impl Device {
    fn new(device: &str, props: &Props, battery: Option<&Props>) -> Self {
        let flag = |key| get(props, key).unwrap_or(false);
        let string = |key| get::<String>(props, key);
        Self {
            path: device.to_owned(),
            adapter: path(props, "Adapter"),
            name: string("Alias").or_else(|| string("Address")).unwrap_or_default(),
            address: string("Address").unwrap_or_default(),
            icon: string("Icon").unwrap_or_default(),
            named: props.contains_key("Name"),
            paired: flag("Paired") || flag("Bonded"),
            connected: flag("Connected"),
            trusted: flag("Trusted"),
            battery: battery.and_then(|b| get(b, "Percentage")),
            rssi: get(props, "RSSI").unwrap_or(-1000),
        }
    }

    fn to_qml(&self) -> QVariant {
        map([
            ("path", text(&self.path)),
            ("name", text(&self.name)),
            ("address", text(&self.address)),
            ("icon", text(&self.icon)),
            ("paired", value(self.paired)),
            ("connected", value(self.connected)),
            ("trusted", value(self.trusted)),
            ("battery", value(self.battery.map_or(-1, i32::from))),
            ("rssi", value(i32::from(self.rssi))),
        ])
    }
}

#[cfg(test)]
mod tests {
    use zbus::{DynamicType, OwnedVariant, export::serde::Serialize};

    use super::*;

    fn device(name: &str, paired: bool, connected: bool, rssi: i16) -> Device {
        let props = [
            ("Alias", Variant::from(name.to_owned())),
            ("Name", Variant::from(name.to_owned())),
            ("Adapter", ObjectPath::try_from("/org/bluez/hci0").unwrap().into()),
            ("Paired", paired.into()),
            ("Connected", connected.into()),
            ("RSSI", rssi.into()),
        ];
        let props = props.map(|(k, v)| (k.to_owned(), OwnedVariant::try_from(v).unwrap()));
        Device::new(&format!("/org/bluez/hci0/{name}"), &Props::from(props), None)
    }

    #[test]
    fn devices_are_sorted() {
        let mut nameless = device("nameless", false, false, 0);
        nameless.named = false;
        let state = State {
            adapters: Vec::new(),
            devices: vec![
                device("far", false, false, -90),
                device("near", false, false, -40),
                device("paired", true, false, -90),
                device("connected", true, true, -90),
                nameless,
            ],
        };
        let names: Vec<_> = state.listed("/org/bluez/hci0").iter().map(|d| d.name.as_str()).collect();
        assert_eq!(names, ["connected", "paired", "near", "far"]);
        assert!(state.listed("/org/bluez/hci1").is_empty());
    }

    fn call<B: Serialize + DynamicType>(method: &str, body: &B) -> Option<Request> {
        Request::parse(&Message::method_call(AGENT_PATH, method).build(body).unwrap())
    }

    #[test]
    fn agent_calls_are_parsed() {
        let path = ObjectPath::try_from("/dev1").unwrap();
        let ask = |question| Some(Request::Ask("/dev1".into(), question));
        assert_eq!(call("RequestPinCode", &path), ask(Question::Pin));
        assert_eq!(call("RequestConfirmation", &(&path, 42u32)), ask(Question::Confirm("000042".into())));
        assert_eq!(call("DisplayPasskey", &(&path, 123456u32, 0u16)), ask(Question::Display("123456".into())));
        assert_eq!(call("AuthorizeService", &(&path, "uuid")), Some(Request::Service("/dev1".into())));
        assert_eq!(call("Cancel", &()), Some(Request::Cancel));
        assert_eq!(call("RequestConfirmation", &path), None);
        assert_eq!(call("Other", &()), None);
    }
}
