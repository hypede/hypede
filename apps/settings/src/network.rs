//! Сеть: NetworkManager по D-Bus. Импорт и настройка VPN — в `vpn.rs`.

use std::{
    collections::{BTreeMap, HashMap},
    pin::Pin,
    process::Command,
    sync::mpsc::{Sender, channel},
    thread,
    time::Duration,
};

use cxx_qt::{CxxQtThread, CxxQtType, Threading};
use cxx_qt_lib::{QString, QVariant};
use zbus::{ObjectPath, OwnedObjectPath, Variant};

use crate::{
    bus::{Bus, Objects, Props, batch, error_text, get, path, timed_out},
    values::{List, list, map, text, tr, value},
    vpn,
};

#[cxx_qt::bridge]
pub mod qobject {
    unsafe extern "C++" {
        include!("cxx-qt-lib/qstring.h");
        type QString = cxx_qt_lib::QString;
        include!("cxx-qt-lib/core/qlist/qlist_QVariant.h");
        type QList_QVariant = cxx_qt_lib::QList<cxx_qt_lib::QVariant>;
    }

    extern "RustQt" {
        #[qobject]
        #[qml_element]
        #[qml_singleton]
        #[qproperty(bool, available, READ, NOTIFY = changed)]
        #[qproperty(bool, wifi_enabled, cxx_name = "wifiEnabled", READ, WRITE = set_wifi_enabled, NOTIFY = changed)]
        #[qproperty(bool, wifi_hardware, cxx_name = "wifiHardwareEnabled", READ, NOTIFY = changed)]
        #[qproperty(QList_QVariant, devices, READ, NOTIFY = changed)]
        #[qproperty(QList_QVariant, vpns, READ, NOTIFY = changed)]
        #[qproperty(bool, importing, READ, NOTIFY = changed)]
        type Network = super::NetworkRust;

        #[qsignal]
        fn changed(self: Pin<&mut Network>);

        #[qsignal]
        fn failed(self: Pin<&mut Network>, message: &QString);

        #[qsignal]
        #[cxx_name = "vpnAdded"]
        fn vpn_added(self: Pin<&mut Network>, name: &QString);

        #[cxx_name = "setWifiEnabled"]
        fn set_wifi_enabled(self: Pin<&mut Network>, enabled: bool);

        /// Сети, которые видит адаптер.
        #[qinvokable]
        fn networks(self: &Network, device: &QString) -> QList_QVariant;

        #[qinvokable]
        fn scan(self: &Network, device: &QString);

        #[qinvokable]
        #[cxx_name = "connectTo"]
        fn connect_to(self: Pin<&mut Network>, device: &QString, ssid: &QString, password: &QString);

        #[qinvokable]
        #[cxx_name = "connectTo"]
        fn connect_to_hidden(
            self: Pin<&mut Network>,
            device: &QString,
            ssid: &QString,
            password: &QString,
            hidden: bool,
        );

        #[qinvokable]
        #[cxx_name = "disconnectDevice"]
        fn disconnect_device(self: &Network, device: &QString);

        #[qinvokable]
        #[cxx_name = "setDeviceEnabled"]
        fn set_device_enabled(self: &Network, device: &QString, enabled: bool);

        #[qinvokable]
        #[cxx_name = "activateDevice"]
        fn activate_device(self: &Network, device: &QString);

        #[qinvokable]
        fn forget(self: &Network, ssid: &QString);

        #[qinvokable]
        #[cxx_name = "setVpnActive"]
        fn set_vpn_active(self: &Network, connection: &QString, active: bool);

        /// Добавить VPN из файла настроек.
        #[qinvokable]
        #[cxx_name = "importVpn"]
        fn import_vpn(self: Pin<&mut Network>, file: &QString);

        /// Добавить WireGuard по тексту настроек.
        #[qinvokable]
        #[cxx_name = "addWireGuard"]
        fn add_wireguard(self: Pin<&mut Network>, name: &QString, config: &QString);

        #[qinvokable]
        #[cxx_name = "removeVpn"]
        fn remove_vpn(self: &Network, connection: &QString);

        /// Подключать VPN само.
        #[qinvokable]
        #[cxx_name = "setVpnAutoconnect"]
        fn set_vpn_autoconnect(self: &Network, connection: &QString, enabled: bool);
    }

    impl cxx_qt::Threading for Network {}
    impl cxx_qt::Initialize for Network {}
}

const SERVICE: &str = "org.freedesktop.NetworkManager";
const PATH: &str = "/org/freedesktop/NetworkManager";
const ROOT: &str = "/org/freedesktop";
const MANAGER: &str = SERVICE;
const DEVICE: &str = "org.freedesktop.NetworkManager.Device";
const WIRELESS: &str = "org.freedesktop.NetworkManager.Device.Wireless";
const ACCESS_POINT: &str = "org.freedesktop.NetworkManager.AccessPoint";
const ACTIVE: &str = "org.freedesktop.NetworkManager.Connection.Active";
const IP4: &str = "org.freedesktop.NetworkManager.IP4Config";
const SETTINGS_PATH: &str = "/org/freedesktop/NetworkManager/Settings";
const SETTINGS: &str = "org.freedesktop.NetworkManager.Settings";
const CONNECTION: &str = "org.freedesktop.NetworkManager.Settings.Connection";

// NMDeviceType, NMDeviceState и NMActiveConnectionState
const ETHERNET: u32 = 1;
const WIFI: u32 = 2;
const UNAVAILABLE: u32 = 20;
const DISCONNECTED: u32 = 30;
const ACTIVATED: u32 = 100;
const ACTIVE_ACTIVATING: u32 = 1;
const ACTIVE_ACTIVATED: u32 = 2;

// Флаги точки доступа
const AP_PRIVACY: u32 = 0x1;
const KEY_PSK: u32 = 0x100;
const KEY_8021X: u32 = 0x200;
const KEY_SAE: u32 = 0x400;
const KEY_OWE: u32 = 0x800;

const WIFI_CONNECTION: &str = "802-11-wireless";
const ETHERNET_CONNECTION: &str = "802-3-ethernet";

#[derive(Default)]
pub struct NetworkRust {
    available: bool,
    wifi_enabled: bool,
    wifi_hardware: bool,
    devices: List,
    vpns: List,
    importing: bool,
    state: State,
    bus: Option<Bus>,
    events: Option<Sender<Event>>,
}

/// Что перечитать.
#[derive(Clone, Copy, PartialEq)]
enum Event {
    State,
    /// Ещё и сохранённые подключения.
    Connections,
}

impl cxx_qt::Initialize for qobject::Network {
    fn initialize(mut self: Pin<&mut Self>) {
        let (events, queue) = channel();
        self.as_mut().rust_mut().wifi_hardware = true;
        self.as_mut().rust_mut().events = Some(events.clone());
        let qt = self.qt_thread();
        thread::spawn(move || {
            let Ok(bus) = Bus::system(SERVICE, Duration::from_secs(30)) else { return };
            let restarted = events.clone();
            let _ = bus.listen(bus.owner_changes(), move |_| restarted.send(Event::Connections).is_ok());
            let _ = bus.listen(bus.signals().path_namespace(ROOT), move |signal| {
                let event = match signal.header().interface().map(|i| i.as_str()) {
                    Some(SETTINGS | CONNECTION) => Event::Connections,
                    _ => Event::State,
                };
                events.send(event).is_ok()
            });

            let mut models = HashMap::new();
            let mut saved = read_connections(&bus);
            loop {
                let state = bus.objects(ROOT).ok().map(|objects| {
                    State::new(&objects, saved.clone(), |interface| {
                        models.entry(interface.to_owned()).or_insert_with(|| udev_model(interface)).clone()
                    })
                });
                let handle = bus.clone();
                if qt.queue(move |network| network.show(handle, state)).is_err() {
                    return;
                }
                let Some(events) = batch(&queue, Duration::from_millis(250)) else { return };
                if events.contains(&Event::Connections) {
                    saved = read_connections(&bus);
                }
            }
        });
    }
}

impl qobject::Network {
    fn show(mut self: Pin<&mut Self>, bus: Bus, state: Option<State>) {
        let mut this = self.as_mut().rust_mut();
        this.bus = Some(bus);
        this.available = state.is_some();
        if let Some(state) = &state {
            (this.wifi_enabled, this.wifi_hardware) = (state.wifi_enabled, state.wifi_hardware);
        }
        this.state = state.unwrap_or_default();
        this.devices = list(this.state.devices.iter().map(Device::to_qml));
        this.vpns = this.state.vpns();
        self.changed();
    }

    /// Вызов NetworkManager в фоне: ошибка уходит в `failed`, затем состояние читается заново.
    fn run<T>(&self, job: impl FnOnce(&Bus) -> zbus::Result<T> + Send + 'static) {
        let (Some(bus), Some(events)) = (self.bus.clone(), self.events.clone()) else { return };
        let qt = self.qt_thread();
        thread::spawn(move || {
            if let Err(error) = job(&bus)
                && !timed_out(&error)
            {
                report(&qt, error_text(&error));
            }
            let _ = events.send(Event::State);
        });
    }

    fn activate(&self, connection: String, device: String) {
        self.run(move |bus| {
            let args = (object(&connection)?, object(&device)?, object("/")?);
            bus.call(PATH, MANAGER, "ActivateConnection", &args)
        });
    }

    fn set_wifi_enabled(mut self: Pin<&mut Self>, enabled: bool) {
        if !self.available || enabled == self.wifi_enabled {
            return;
        }
        self.as_mut().rust_mut().wifi_enabled = enabled;
        self.run(move |bus| bus.set(PATH, MANAGER, "WirelessEnabled", enabled.into()));
        self.changed();
    }

    fn networks(&self, device: &QString) -> List {
        self.state.networks(&device.to_string())
    }

    fn scan(&self, device: &QString) {
        let device = device.to_string();
        if self.state.device(&device).is_some_and(|d| d.wifi) {
            self.run(move |bus| bus.call(&device, WIRELESS, "RequestScan", &(HashMap::<&str, Variant>::new(),)));
        }
    }

    fn connect_to(self: Pin<&mut Self>, device: &QString, ssid: &QString, password: &QString) {
        self.connect_to_hidden(device, ssid, password, false);
    }

    fn connect_to_hidden(self: Pin<&mut Self>, device: &QString, ssid: &QString, password: &QString, hidden: bool) {
        let (device, ssid, password) = (device.to_string(), ssid.to_string(), password.to_string());
        let saved = self.state.saved_wifi(ssid.as_bytes()).map(|s| s.path.clone()).next();
        if let Some(saved) = &saved
            && password.is_empty()
        {
            self.activate(saved.clone(), device);
            return;
        }
        let point = self.state.strongest(&device, ssid.as_bytes());
        let Some(settings) = wifi_settings(&ssid, &password, hidden, point) else {
            self.failed(&tr("Network", "Enterprise networks are set up in the advanced connection settings"));
            return;
        };
        let point = point.map_or("/", |p| &p.path).to_owned();
        self.run(move |bus| {
            // Прежнее подключение с другим паролем больше не нужно
            let deleted = saved.map_or(Ok(()), |saved| delete(bus, &saved));
            let args = (settings, object(&device)?, object(&point)?);
            let added = bus.call(PATH, MANAGER, "AddAndActivateConnection", &args);
            deleted.and(added)
        });
    }

    fn disconnect_device(&self, device: &QString) {
        let device = device.to_string();
        self.run(move |bus| bus.call(&device, DEVICE, "Disconnect", &()));
    }

    fn set_device_enabled(&self, device: &QString, enabled: bool) {
        if !enabled {
            self.disconnect_device(device);
            return;
        }
        let device = device.to_string();
        self.run(move |bus| bus.set(&device, DEVICE, "Autoconnect", true.into()));
    }

    fn activate_device(&self, device: &QString) {
        self.activate("/".into(), device.to_string());
    }

    fn forget(&self, ssid: &QString) {
        for saved in self.state.saved_wifi(ssid.to_string().as_bytes()) {
            let path = saved.path.clone();
            self.run(move |bus| delete(bus, &path));
        }
    }

    fn set_vpn_active(&self, connection: &QString, active: bool) {
        let connection = connection.to_string();
        if active {
            self.activate(connection, "/".into());
            return;
        }
        for active in self.state.active.iter().filter(|a| a.connection == connection) {
            let path = active.path.clone();
            self.run(move |bus| bus.call(PATH, MANAGER, "DeactivateConnection", &(object(&path)?,)));
        }
    }

    fn import_vpn(self: Pin<&mut Self>, file: &QString) {
        let file = vpn::local_path(file);
        self.import(move || vpn::import_file(&file));
    }

    fn add_wireguard(self: Pin<&mut Self>, name: &QString, config: &QString) {
        let (name, config) = (name.to_string(), config.to_string());
        self.import(move || vpn::import_wireguard(&name, &config));
    }

    fn import(mut self: Pin<&mut Self>, job: impl FnOnce() -> Result<String, String> + Send + 'static) {
        self.as_mut().rust_mut().importing = true;
        let qt = self.qt_thread();
        thread::spawn(move || {
            let result = job();
            let _ = qt.queue(move |mut network| {
                network.as_mut().rust_mut().importing = false;
                match result {
                    Ok(name) => {
                        network.reload();
                        network.as_mut().vpn_added(&QString::from(&name));
                    }
                    Err(message) => network.as_mut().failed(&QString::from(&message)),
                }
                network.changed();
            });
        });
        self.changed();
    }

    fn reload(&self) {
        if let Some(events) = &self.events {
            let _ = events.send(Event::Connections);
        }
    }

    fn remove_vpn(&self, connection: &QString) {
        let connection = connection.to_string();
        let Some(vpn) = self.state.saved(&connection) else { return };
        let primaries = self.state.primaries(&vpn.uuid).map(|s| s.uuid.clone()).collect();
        let (uuid, qt) = (vpn.uuid.clone(), self.qt_thread());
        self.run(move |bus| {
            change_secondaries(&qt, primaries, "-connection.secondaries", &uuid);
            delete(bus, &connection)
        });
    }

    fn set_vpn_autoconnect(&self, connection: &QString, enabled: bool) {
        let Some(vpn) = self.state.saved(&connection.to_string()) else { return };
        let uuid = vpn.uuid.clone();
        let wireguard = vpn.kind == "wireguard";
        // Прочие VPN подключаются вместе с Wi‑Fi и Ethernet
        let primaries = self
            .state
            .saved
            .iter()
            .filter(|s| matches!(s.kind.as_str(), WIFI_CONNECTION | ETHERNET_CONNECTION))
            .filter(|s| s.secondaries.contains(&uuid) != enabled)
            .map(|s| s.uuid.clone())
            .collect();
        let qt = self.qt_thread();
        thread::spawn(move || {
            if wireguard {
                let enabled = if enabled { "yes" } else { "no" };
                if let Err(message) = vpn::nmcli(&["connection", "modify", &uuid, "connection.autoconnect", enabled]) {
                    report(&qt, message);
                }
            } else {
                let change = if enabled { "+connection.secondaries" } else { "-connection.secondaries" };
                change_secondaries(&qt, primaries, change, &uuid);
            }
            let _ = qt.queue(|network| network.reload());
        });
    }
}

fn report(qt: &CxxQtThread<qobject::Network>, message: String) {
    let _ = qt.queue(move |network| network.failed(&QString::from(&message)));
}

fn change_secondaries(qt: &CxxQtThread<qobject::Network>, primaries: Vec<String>, change: &str, vpn: &str) {
    for primary in primaries {
        if let Err(message) = vpn::nmcli(&["connection", "modify", &primary, change, vpn]) {
            report(qt, message);
        }
    }
}

fn delete(bus: &Bus, connection: &str) -> zbus::Result<()> {
    bus.call(connection, CONNECTION, "Delete", &()).map(drop)
}

fn object(path: &str) -> zbus::Result<ObjectPath<'_>> {
    ObjectPath::try_from(path)
}

#[derive(Default)]
struct State {
    wifi_enabled: bool,
    wifi_hardware: bool,
    devices: Vec<Device>,
    points: HashMap<String, AccessPoint>,
    active: Vec<Active>,
    saved: Vec<Saved>,
}

struct Device {
    path: String,
    wifi: bool,
    interface: String,
    /// Название из базы udev, может быть пустым.
    model: String,
    state: u32,
    autoconnect: bool,
    connection: String,
    activating: bool,
    address: String,
    points: Vec<String>,
    active_point: String,
}

struct AccessPoint {
    path: String,
    ssid: Vec<u8>,
    strength: u8,
    frequency: u32,
    privacy: bool,
    security: u32,
}

struct Active {
    path: String,
    connection: String,
    id: String,
    state: u32,
}

/// Сохранённое подключение.
#[derive(Clone, Default)]
struct Saved {
    path: String,
    id: String,
    kind: String,
    uuid: String,
    ssid: Vec<u8>,
    vpn_service: String,
    server: String,
    autoconnect: bool,
    secondaries: Vec<String>,
}

fn read_connections(bus: &Bus) -> Vec<Saved> {
    let paths: Vec<OwnedObjectPath> = bus.read(SETTINGS_PATH, SETTINGS, "ListConnections").unwrap_or_default();
    let read = |path: OwnedObjectPath| Some(Saved::new(&path, &bus.read(&path, CONNECTION, "GetSettings").ok()?));
    paths.into_iter().filter_map(read).collect()
}

impl Saved {
    fn new(path: &str, settings: &HashMap<String, Props>) -> Self {
        let empty = Props::new();
        let section = |name| settings.get(name).unwrap_or(&empty);
        let connection = section("connection");
        let kind: String = get(connection, "type").unwrap_or_default();
        let server = match kind.as_str() {
            "vpn" => vpn_server(&get(section("vpn"), "data").unwrap_or_default()),
            "wireguard" => get::<Vec<Props>>(section("wireguard"), "peers")
                .and_then(|peers| get(peers.first()?, "endpoint"))
                .unwrap_or_default(),
            _ => String::new(),
        };
        Self {
            path: path.to_owned(),
            id: get(connection, "id").unwrap_or_default(),
            kind,
            uuid: get(connection, "uuid").unwrap_or_default(),
            ssid: get(section(WIFI_CONNECTION), "ssid").unwrap_or_default(),
            vpn_service: get(section("vpn"), "service-type").unwrap_or_default(),
            server,
            autoconnect: get(connection, "autoconnect").unwrap_or(true),
            secondaries: get(connection, "secondaries").unwrap_or_default(),
        }
    }
}

/// Адрес сервера: у каждого плагина VPN он под своим именем.
fn vpn_server(data: &HashMap<String, String>) -> String {
    ["remote", "gateway", "host", "IPSec gateway", "address"]
        .iter()
        .filter_map(|key| data.get(*key)?.split([',', ' ']).next())
        .find(|server| !server.is_empty())
        .unwrap_or_default()
        .to_owned()
}

impl State {
    fn new(objects: &Objects, saved: Vec<Saved>, mut model: impl FnMut(&str) -> String) -> Self {
        let mut state = Self { wifi_hardware: true, saved, ..Self::default() };
        for (path, interfaces) in objects {
            if let Some(props) = interfaces.get(MANAGER) {
                state.wifi_enabled = get(props, "WirelessEnabled").unwrap_or_default();
                state.wifi_hardware = get(props, "WirelessHardwareEnabled").unwrap_or(true);
            }
            if let Some(props) = interfaces.get(ACCESS_POINT) {
                state.points.insert(path.clone(), AccessPoint::new(path, props));
            }
            if let Some(props) = interfaces.get(ACTIVE) {
                state.active.push(Active::new(path, props));
            }
        }
        for (path, interfaces) in objects {
            if let Some(props) = interfaces.get(DEVICE) {
                state.devices.extend(Device::new(path, props, interfaces.get(WIRELESS), objects, &state.active));
            }
        }
        for device in &mut state.devices {
            device.model = model(&device.interface);
        }
        state.devices.sort_by(|a, b| (!a.wifi, &a.interface).cmp(&(!b.wifi, &b.interface)));
        state
    }

    fn device(&self, path: &str) -> Option<&Device> {
        self.devices.iter().find(|d| d.path == path)
    }

    fn saved(&self, path: &str) -> Option<&Saved> {
        self.saved.iter().find(|s| s.path == path)
    }

    fn saved_wifi(&self, ssid: &[u8]) -> impl Iterator<Item = &Saved> {
        self.saved.iter().filter(move |s| s.kind == WIFI_CONNECTION && s.ssid == ssid)
    }

    /// Подключения, вместе с которыми включается этот VPN.
    fn primaries(&self, vpn: &str) -> impl Iterator<Item = &Saved> {
        self.saved.iter().filter(move |s| s.secondaries.iter().any(|uuid| uuid == vpn))
    }

    fn points_of(&self, device: &str) -> impl Iterator<Item = &AccessPoint> {
        self.device(device).into_iter().flat_map(|d| &d.points).filter_map(|path| self.points.get(path))
    }

    fn strongest(&self, device: &str, ssid: &[u8]) -> Option<&AccessPoint> {
        self.points_of(device).filter(|p| p.ssid == ssid).max_by_key(|p| p.strength)
    }

    /// Точки доступа адаптера: по одной на сеть, сначала подключённая, затем по силе сигнала.
    fn best_points(&self, device: &str) -> Vec<(&AccessPoint, bool)> {
        let active = self.device(device).and_then(|d| self.points.get(&d.active_point));
        let mut best = BTreeMap::<&[u8], &AccessPoint>::new();
        for point in self.points_of(device).filter(|p| !p.ssid.is_empty()) {
            let shown = best.entry(&point.ssid).or_insert(point);
            if shown.strength < point.strength || active.is_some_and(|a| a.path == point.path) {
                *shown = point;
            }
        }
        let is_active = |p: &AccessPoint| active.is_some_and(|a| a.ssid == p.ssid);
        let mut points: Vec<_> = best.into_values().map(|p| (p, is_active(p))).collect();
        points.sort_by_key(|(p, active)| (!active, u8::MAX - p.strength));
        points
    }

    fn networks(&self, device: &str) -> List {
        list(self.best_points(device).into_iter().map(|(point, active)| {
            map([
                ("ssid", text(&String::from_utf8_lossy(&point.ssid))),
                ("strength", value(i32::from(point.strength))),
                ("secure", value(point.secure())),
                ("enterprise", value(point.security & KEY_8021X != 0)),
                ("known", value(self.saved_wifi(&point.ssid).next().is_some())),
                ("active", value(active)),
                ("frequency", value(point.frequency)),
            ])
        }))
    }

    fn vpns(&self) -> List {
        let vpns = self.saved.iter().filter(|s| matches!(s.kind.as_str(), "vpn" | "wireguard"));
        list(vpns.map(|vpn| {
            let state = self.active.iter().find(|a| a.connection == vpn.path).map_or(0, |a| a.state);
            let autoconnect =
                if vpn.kind == "vpn" { self.primaries(&vpn.uuid).next().is_some() } else { vpn.autoconnect };
            map([
                ("path", text(&vpn.path)),
                ("uuid", text(&vpn.uuid)),
                ("name", text(&vpn.id)),
                ("type", text(&vpn.kind)),
                ("kind", text(vpn::title(&vpn.kind, &vpn.vpn_service))),
                ("server", text(&vpn.server)),
                ("active", value(state == ACTIVE_ACTIVATED)),
                ("activating", value(state == ACTIVE_ACTIVATING)),
                ("autoconnect", value(autoconnect)),
            ])
        }))
    }
}

impl Device {
    /// Адаптеры, которые показывают «Настройки»: Wi‑Fi и Ethernet под управлением NetworkManager.
    fn new(
        device: &str,
        props: &Props,
        wireless: Option<&Props>,
        objects: &Objects,
        active: &[Active],
    ) -> Option<Self> {
        let kind: u32 = get(props, "DeviceType")?;
        if !matches!(kind, ETHERNET | WIFI) || !get(props, "Managed").unwrap_or(true) {
            return None;
        }
        let connection = path(props, "ActiveConnection");
        let active = active.iter().find(|a| a.path == connection);
        let address = objects
            .get(&path(props, "Ip4Config"))
            .and_then(|interfaces| get::<Vec<Props>>(interfaces.get(IP4)?, "AddressData"))
            .and_then(|addresses| get(addresses.first()?, "address"));
        let points: Option<Vec<OwnedObjectPath>> = wireless.and_then(|w| get(w, "AccessPoints"));
        Some(Self {
            path: device.to_owned(),
            wifi: kind == WIFI,
            interface: get(props, "Interface").unwrap_or_default(),
            model: String::new(),
            state: get(props, "State").unwrap_or_default(),
            autoconnect: get(props, "Autoconnect").unwrap_or(true),
            connection: active.map(|a| a.id.clone()).unwrap_or_default(),
            activating: active.is_some_and(|a| a.state == ACTIVE_ACTIVATING),
            address: address.unwrap_or_default(),
            points: points.into_iter().flatten().map(|p| p.to_string()).collect(),
            active_point: wireless.map(|w| path(w, "ActiveAccessPoint")).unwrap_or_default(),
        })
    }

    fn to_qml(&self) -> QVariant {
        let name = match (self.model.as_str(), self.wifi) {
            ("", true) => tr("Network", "Wi‑Fi adapter"),
            ("", false) => tr("Network", "Ethernet adapter"),
            (model, _) => QString::from(model),
        };
        map([
            ("path", text(&self.path)),
            ("kind", text(if self.wifi { "wifi" } else { "ethernet" })),
            ("interface", text(&self.interface)),
            ("name", value(name)),
            ("state", value(self.state)),
            ("available", value(self.state > UNAVAILABLE)),
            ("connected", value(self.state == ACTIVATED)),
            ("connecting", value(self.state > DISCONNECTED && self.state < ACTIVATED)),
            ("connection", text(&self.connection)),
            ("activating", value(self.activating)),
            ("address", text(&self.address)),
            ("autoconnect", value(self.autoconnect)),
        ])
    }
}

impl AccessPoint {
    fn new(path: &str, props: &Props) -> Self {
        let flags = |key| get::<u32>(props, key).unwrap_or_default();
        Self {
            path: path.to_owned(),
            ssid: get(props, "Ssid").unwrap_or_default(),
            strength: get(props, "Strength").unwrap_or_default(),
            frequency: flags("Frequency"),
            privacy: flags("Flags") & AP_PRIVACY != 0,
            security: flags("WpaFlags") | flags("RsnFlags"),
        }
    }

    fn secure(&self) -> bool {
        (self.privacy || self.security != 0) && self.security != KEY_OWE
    }
}

impl Active {
    fn new(active: &str, props: &Props) -> Self {
        Self {
            path: active.to_owned(),
            connection: path(props, "Connection"),
            id: get(props, "Id").unwrap_or_default(),
            state: get(props, "State").unwrap_or_default(),
        }
    }
}

type Settings = HashMap<&'static str, HashMap<&'static str, Variant<'static>>>;

/// Настройки нового подключения к Wi‑Fi. `None` — корпоративная сеть, её здесь не настроить.
fn wifi_settings(ssid: &str, password: &str, hidden: bool, point: Option<&AccessPoint>) -> Option<Settings> {
    let string = |s: &str| Variant::from(s.to_owned());
    let (security, wep) = match point {
        Some(point) => (point.security, point.security == 0 && point.privacy),
        // Скрытую сеть с паролем считаем обычной WPA
        None => (if password.is_empty() { 0 } else { KEY_PSK }, false),
    };
    if security & KEY_8021X != 0 {
        return None;
    }

    let mut wireless = HashMap::from([("ssid", Variant::from(ssid.as_bytes().to_vec()))]);
    if hidden {
        wireless.insert("hidden", true.into());
    }
    let mut secrets = HashMap::new();
    if wep {
        secrets.insert("key-mgmt", string("none"));
        if !password.is_empty() {
            // Ключ целиком (1) или фраза, из которой он получается (2)
            let kind: u32 = if matches!(password.chars().count(), 5 | 10 | 13 | 26) { 1 } else { 2 };
            secrets.insert("wep-key0", string(password));
            secrets.insert("wep-key-type", kind.into());
        }
    } else if security == KEY_OWE {
        secrets.insert("key-mgmt", string("owe"));
    } else if security != 0 {
        let sae = security & KEY_SAE != 0 && security & KEY_PSK == 0;
        secrets.insert("key-mgmt", string(if sae { "sae" } else { "wpa-psk" }));
        if !password.is_empty() {
            secrets.insert("psk", string(password));
        }
    }

    let connection = HashMap::from([("id", string(ssid)), ("type", string(WIFI_CONNECTION))]);
    let mut settings = HashMap::from([("connection", connection), (WIFI_CONNECTION, wireless)]);
    if !secrets.is_empty() {
        settings.insert("802-11-wireless-security", secrets);
    }
    Some(settings)
}

/// Имя адаптера из базы udev.
fn udev_model(interface: &str) -> String {
    let path = format!("/sys/class/net/{interface}");
    let output = Command::new("udevadm").args(["info", "-q", "property", &path]).output();
    output.map(|o| parse_model(&String::from_utf8_lossy(&o.stdout))).unwrap_or_default()
}

fn parse_model(properties: &str) -> String {
    ["ID_MODEL_FROM_DATABASE=", "ID_MODEL_ENC=", "ID_MODEL="]
        .iter()
        .flat_map(|key| properties.lines().filter_map(move |line| line.strip_prefix(key)))
        .map(|model| model.replace("\\x20", " ").trim().to_owned())
        .find(|model| !model.is_empty())
        .unwrap_or_default()
}

#[cfg(test)]
mod tests {
    use zbus::OwnedVariant;

    use super::*;

    fn props<const N: usize>(items: [(&str, Variant<'static>); N]) -> Props {
        items.into_iter().map(|(k, v)| (k.to_owned(), OwnedVariant::try_from(v).unwrap())).collect()
    }

    fn object_path(path: &str) -> OwnedObjectPath {
        OwnedObjectPath::try_from(path.to_owned()).unwrap()
    }

    fn point(path: &str, ssid: &str, strength: u8, privacy: bool, security: u32) -> AccessPoint {
        AccessPoint { path: path.into(), ssid: ssid.into(), strength, frequency: 2412, privacy, security }
    }

    fn state() -> State {
        let points = vec![object_path("/ap/1"), object_path("/ap/2"), object_path("/ap/3")];
        let ap = |ssid: &str, strength: u8| {
            props([
                ("Ssid", ssid.as_bytes().to_vec().into()),
                ("Strength", strength.into()),
                ("RsnFlags", KEY_PSK.into()),
            ])
        };
        let address = HashMap::from([("address".to_owned(), Variant::from("10.0.0.5".to_owned()))]);
        let objects = Objects::from([
            ("/ap/1".into(), HashMap::from([(ACCESS_POINT.into(), ap("Home", 40))])),
            ("/ap/2".into(), HashMap::from([(ACCESS_POINT.into(), ap("Home", 80))])),
            ("/ap/3".into(), HashMap::from([(ACCESS_POINT.into(), ap("Cafe", 90))])),
            ("/ip".into(), HashMap::from([(IP4.into(), props([("AddressData", vec![address].into())]))])),
            (
                "/active".into(),
                HashMap::from([(ACTIVE.into(), props([("Id", "Дом".to_owned().into()), ("State", 2u32.into())]))]),
            ),
            (
                "/device".into(),
                HashMap::from([
                    (
                        DEVICE.into(),
                        props([
                            ("DeviceType", WIFI.into()),
                            ("Interface", "wlan0".to_owned().into()),
                            ("State", ACTIVATED.into()),
                            ("ActiveConnection", object_path("/active").into_inner().into()),
                            ("Ip4Config", object_path("/ip").into_inner().into()),
                        ]),
                    ),
                    (
                        WIRELESS.into(),
                        props([
                            ("AccessPoints", points.into()),
                            ("ActiveAccessPoint", object_path("/ap/1").into_inner().into()),
                        ]),
                    ),
                ]),
            ),
        ]);
        State::new(&objects, Vec::new(), |_| "Intel".into())
    }

    #[test]
    fn device_is_read_with_its_connection() {
        let state = state();
        let device = &state.devices[0];
        assert_eq!((device.interface.as_str(), device.model.as_str()), ("wlan0", "Intel"));
        assert_eq!((device.connection.as_str(), device.address.as_str()), ("Дом", "10.0.0.5"));
        assert_eq!(device.points.len(), 3);
    }

    #[test]
    fn active_network_comes_first() {
        let state = state();
        let points: Vec<_> = state.best_points("/device").iter().map(|(p, a)| (p.ssid.clone(), *a)).collect();
        assert_eq!(points, [(b"Home".to_vec(), true), (b"Cafe".to_vec(), false)]);
        assert_eq!(state.strongest("/device", b"Home").unwrap().strength, 80);
        assert!(state.best_points("/other").is_empty());
    }

    #[test]
    fn saved_connection_is_parsed() {
        let data = HashMap::from([("remote".to_owned(), "vpn.example.com:1194, other".to_owned())]);
        let settings = HashMap::from([
            (
                "connection".to_owned(),
                props([
                    ("id", "Работа".to_owned().into()),
                    ("type", "vpn".to_owned().into()),
                    ("secondaries", vec!["u1".to_owned()].into()),
                ]),
            ),
            ("vpn".to_owned(), props([("data", data.into())])),
        ]);
        let saved = Saved::new("/1", &settings);
        assert_eq!((saved.id.as_str(), saved.server.as_str()), ("Работа", "vpn.example.com:1194"));
        assert_eq!(saved.secondaries, ["u1"]);
        assert!(saved.autoconnect);

        let peer = HashMap::from([("endpoint".to_owned(), Variant::from("1.2.3.4:51820".to_owned()))]);
        let settings = HashMap::from([
            ("connection".to_owned(), props([("type", "wireguard".to_owned().into())])),
            ("wireguard".to_owned(), props([("peers", vec![peer].into())])),
        ]);
        assert_eq!(Saved::new("/2", &settings).server, "1.2.3.4:51820");
    }

    #[test]
    fn security_picks_the_key_type() {
        let key = |password: &str, point: Option<&AccessPoint>| {
            let settings = wifi_settings("Net", password, false, point)?;
            let secrets = settings.get("802-11-wireless-security")?;
            Some(<&str>::try_from(&secrets["key-mgmt"]).unwrap().to_owned())
        };
        assert_eq!(key("", None), None);
        assert_eq!(key("12345678", None).as_deref(), Some("wpa-psk"));
        assert_eq!(key("x", Some(&point("/", "Net", 1, true, KEY_SAE))).as_deref(), Some("sae"));
        assert_eq!(key("x", Some(&point("/", "Net", 1, true, KEY_SAE | KEY_PSK))).as_deref(), Some("wpa-psk"));
        assert_eq!(key("", Some(&point("/", "Net", 1, true, KEY_OWE))).as_deref(), Some("owe"));
        assert_eq!(key("12345", Some(&point("/", "Net", 1, true, 0))).as_deref(), Some("none"));
        assert!(wifi_settings("Net", "x", false, Some(&point("/", "Net", 1, true, KEY_8021X))).is_none());
    }

    #[test]
    fn udev_model_prefers_the_database() {
        let properties = "ID_MODEL=0x1\nID_MODEL_ENC=Wireless\\x20AC\nID_MODEL_FROM_DATABASE=Wi-Fi 6 AX200 \n";
        assert_eq!(parse_model(properties), "Wi-Fi 6 AX200");
        assert_eq!(parse_model("ID_MODEL_ENC=Wireless\\x20AC\n"), "Wireless AC");
        assert_eq!(parse_model(""), "");
    }
}
