//! Мониторы: org.gnome.Mutter.DisplayConfig.

use std::{
    pin::Pin,
    sync::mpsc::{Sender, channel},
    thread,
    time::Duration,
};

use cxx_qt::{CxxQtType, Threading};
use cxx_qt_lib::{QString, QVariant};

use crate::{
    bus::{Bus, Props, batch, error_text, get},
    values::{List, Map, list, map, text, tr, value},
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
        #[qproperty(QList_QVariant, monitors, READ, NOTIFY = changed)]
        #[qproperty(bool, fractional_scaling, cxx_name = "fractionalScaling", READ, NOTIFY = changed)]
        #[qproperty(bool, mirrored, READ, NOTIFY = changed)]
        type Displays = super::DisplaysRust;

        #[qsignal]
        fn changed(self: Pin<&mut Displays>);

        #[qsignal]
        fn failed(self: Pin<&mut Displays>, message: &QString);

        /// Новые параметры одного монитора.
        #[qinvokable]
        fn apply(
            self: Pin<&mut Displays>,
            connector: &QString,
            mode_id: &QString,
            scale: f64,
            transform: i32,
            primary: bool,
        ) -> bool;

        /// Расположение нескольких мониторов.
        #[qinvokable]
        #[cxx_name = "applyLayout"]
        fn apply_layout(self: Pin<&mut Displays>, items: &QList_QVariant, mirror: bool) -> bool;

        #[qinvokable]
        fn refresh(self: &Displays);
    }

    impl cxx_qt::Threading for Displays {}
    impl cxx_qt::Initialize for Displays {}
}

const SERVICE: &str = "org.gnome.Mutter.DisplayConfig";
const PATH: &str = "/org/gnome/Mutter/DisplayConfig";

/// Применить и запомнить: Mutter спросит, оставить ли новые параметры.
const PERSISTENT: u32 = 2;

#[derive(Default)]
pub struct DisplaysRust {
    available: bool,
    monitors: List,
    fractional_scaling: bool,
    mirrored: bool,
    state: State,
    bus: Option<Bus>,
    events: Option<Sender<()>>,
}

impl cxx_qt::Initialize for qobject::Displays {
    fn initialize(mut self: Pin<&mut Self>) {
        let (events, queue) = channel();
        self.as_mut().rust_mut().events = Some(events.clone());
        let qt = self.qt_thread();
        thread::spawn(move || {
            let Ok(bus) = Bus::session(SERVICE, Duration::from_secs(5)) else { return };
            let changes = bus.signals().interface(SERVICE).member("MonitorsChanged");
            let _ = bus.listen(changes, move |_| events.send(()).is_ok());
            loop {
                let state = bus.read(PATH, SERVICE, "GetCurrentState").ok().map(|state: RawState| state.into());
                let handle = bus.clone();
                if qt.queue(move |displays| displays.show(handle, state)).is_err()
                    || batch(&queue, Duration::from_millis(50)).is_none()
                {
                    return;
                }
            }
        });
    }
}

impl qobject::Displays {
    fn show(mut self: Pin<&mut Self>, bus: Bus, state: Option<State>) {
        let mut this = self.as_mut().rust_mut();
        this.bus = Some(bus);
        this.available = state.is_some();
        this.state = state.unwrap_or_default();
        this.monitors = this.state.list();
        this.fractional_scaling = this.state.fractional();
        this.mirrored = this.state.logical.iter().any(|l| l.connectors.len() > 1);
        self.changed();
    }

    fn refresh(&self) {
        if let Some(events) = &self.events {
            let _ = events.send(());
        }
    }

    fn apply(
        self: Pin<&mut Self>,
        connector: &QString,
        mode_id: &QString,
        scale: f64,
        transform: i32,
        primary: bool,
    ) -> bool {
        if !self.available {
            return false;
        }
        let config = self.state.change(&connector.to_string(), &mode_id.to_string(), scale, transform as u32, primary);
        self.send(config)
    }

    fn apply_layout(mut self: Pin<&mut Self>, items: &List, mirror: bool) -> bool {
        if !self.available {
            return false;
        }
        let items: Vec<_> = items.iter().filter_map(Item::from_qml).collect();
        let config = if mirror { self.state.mirror(&items) } else { self.state.arrange(&items) };
        match config {
            Ok(config) => self.send(config),
            Err(message) => {
                self.as_mut().failed(&tr("Displays", message));
                false
            }
        }
    }

    /// QML сразу нужен ответ, применились ли параметры, поэтому здесь поток Qt ждёт Mutter.
    fn send(mut self: Pin<&mut Self>, config: Config) -> bool {
        let Some(bus) = &self.bus else { return false };
        let args = (self.state.serial, PERSISTENT, config, Props::new());
        match bus.call(PATH, SERVICE, "ApplyMonitorsConfig", &args) {
            Ok(_) => true,
            Err(error) => {
                self.as_mut().failed(&QString::from(&error_text(&error)));
                self.refresh();
                false
            }
        }
    }
}

// Ответ GetCurrentState и аргумент ApplyMonitorsConfig
type RawSpec = (String, String, String, String);
type RawMode = (String, i32, i32, f64, f64, Vec<f64>, Props);
type RawMonitor = (RawSpec, Vec<RawMode>, Props);
type RawLogical = (i32, i32, f64, u32, bool, Vec<RawSpec>, Props);
type RawState = (u32, Vec<RawMonitor>, Vec<RawLogical>, Props);
type Config = Vec<(i32, i32, f64, u32, bool, Vec<(String, String, Props)>)>;

#[derive(Default)]
struct State {
    serial: u32,
    /// Размеры на схеме делятся на масштаб.
    scaled_layout: bool,
    monitors: Vec<Monitor>,
    logical: Vec<Logical>,
}

struct Monitor {
    connector: String,
    name: String,
    builtin: bool,
    modes: Vec<Mode>,
}

struct Mode {
    id: String,
    width: i32,
    height: i32,
    refresh: f64,
    preferred_scale: f64,
    scales: Vec<f64>,
    current: bool,
    preferred: bool,
}

#[derive(Clone)]
struct Logical {
    x: i32,
    y: i32,
    scale: f64,
    transform: u32,
    primary: bool,
    connectors: Vec<String>,
}

/// Включённый монитор на схеме.
struct Item {
    connector: String,
    x: i32,
    y: i32,
}

impl Item {
    fn from_qml(item: &QVariant) -> Option<Self> {
        let item = item.value::<Map>()?;
        let get = |key: &str| item.get(&QString::from(key));
        if get("enabled").is_some_and(|e| !e.value_or_default::<bool>()) {
            return None;
        }
        let number = |key| get(key).map_or(0, |v| v.value_or_default());
        Some(Self { connector: get("connector")?.value::<QString>()?.to_string(), x: number("x"), y: number("y") })
    }
}

impl From<RawState> for State {
    fn from((serial, monitors, logical, props): RawState) -> Self {
        Self {
            serial,
            scaled_layout: get::<u32>(&props, "layout-mode").unwrap_or(1) == 1,
            monitors: monitors.into_iter().map(Monitor::from).collect(),
            logical: logical.into_iter().map(Logical::from).collect(),
        }
    }
}

impl From<RawMonitor> for Monitor {
    fn from(((connector, ..), modes, props): RawMonitor) -> Self {
        Self {
            connector,
            name: get(&props, "display-name").unwrap_or_default(),
            builtin: get(&props, "is-builtin").unwrap_or_default(),
            modes: modes.into_iter().map(Mode::from).collect(),
        }
    }
}

impl From<RawMode> for Mode {
    fn from((id, width, height, refresh, preferred_scale, scales, props): RawMode) -> Self {
        Self {
            id,
            width,
            height,
            refresh,
            preferred_scale,
            scales,
            current: get(&props, "is-current").unwrap_or_default(),
            preferred: get(&props, "is-preferred").unwrap_or_default(),
        }
    }
}

impl From<RawLogical> for Logical {
    fn from((x, y, scale, transform, primary, monitors, _): RawLogical) -> Self {
        let connectors = monitors.into_iter().map(|(connector, ..)| connector).collect();
        Self { x, y, scale, transform, primary, connectors }
    }
}

impl Monitor {
    fn current(&self) -> Option<&Mode> {
        self.modes.iter().find(|m| m.current)
    }

    /// Режим, в котором монитор будет работать.
    fn active(&self) -> Option<&Mode> {
        self.current().or_else(|| self.modes.iter().find(|m| m.preferred)).or(self.modes.first())
    }

    fn mode(&self, id: &str) -> Option<&Mode> {
        self.modes.iter().find(|m| m.id == id)
    }

    /// Режим того же размера с самой близкой частотой.
    fn similar(&self, wanted: &Mode) -> Option<&Mode> {
        let distance = |m: &Mode| (m.refresh - wanted.refresh).abs();
        self.modes.iter().filter(|m| m.size() == wanted.size()).min_by(|a, b| distance(a).total_cmp(&distance(b)))
    }
}

impl Mode {
    fn size(&self) -> (i32, i32) {
        (self.width, self.height)
    }

    fn to_qml(&self) -> QVariant {
        map([
            ("id", text(&self.id)),
            ("width", value(self.width)),
            ("height", value(self.height)),
            ("refresh", value(self.refresh)),
            ("current", value(self.current)),
            ("preferred", value(self.preferred)),
            ("scales", value(list(self.scales.iter().copied().map(value)))),
        ])
    }
}

impl State {
    fn monitor(&self, connector: &str) -> Option<&Monitor> {
        self.monitors.iter().find(|m| m.connector == connector)
    }

    fn logical(&self, connector: &str) -> Option<&Logical> {
        self.logical.iter().find(|l| l.connectors.iter().any(|c| c == connector))
    }

    fn fractional(&self) -> bool {
        self.monitors.iter().flat_map(|m| &m.modes).flat_map(|m| &m.scales).any(|s| (s - s.round()).abs() > 0.01)
    }

    fn size(&self, mode: &Mode, scale: f64, transform: u32) -> (i32, i32) {
        let (w, h) = if transform % 2 == 1 { (mode.height, mode.width) } else { mode.size() };
        if self.scaled_layout && scale > 0.0 {
            let scaled = |side: i32| (f64::from(side) / scale).round() as i32;
            (scaled(w), scaled(h))
        } else {
            (w, h)
        }
    }

    /// Имя для человека; у одинаковых мониторов — с разъёмом.
    fn name(&self, monitor: &Monitor) -> String {
        let Monitor { name, connector, .. } = monitor;
        if name.is_empty() {
            connector.clone()
        } else if self.monitors.iter().filter(|m| m.name == *name).count() > 1 {
            format!("{name} ({connector})")
        } else {
            name.clone()
        }
    }

    fn list(&self) -> List {
        list(self.monitors.iter().map(|monitor| {
            let logical = self.logical(&monitor.connector);
            let transform = logical.map_or(0, |l| l.transform);
            let (width, height) = monitor.active().map_or((1920, 1080), |mode| {
                self.size(mode, logical.map_or(mode.preferred_scale, |l| l.scale), transform)
            });
            let current = monitor.current();
            map([
                ("connector", text(&monitor.connector)),
                ("name", text(&self.name(monitor))),
                ("builtin", value(monitor.builtin)),
                ("enabled", value(logical.is_some())),
                ("scale", value(logical.map_or(1.0, |l| l.scale))),
                ("transform", value(transform as i32)),
                ("primary", value(logical.is_some_and(|l| l.primary))),
                ("x", value(logical.map_or(0, |l| l.x))),
                ("y", value(logical.map_or(0, |l| l.y))),
                ("width", value(width)),
                ("height", value(height)),
                ("modeId", text(current.map_or("", |m| &m.id))),
                ("resolution", text(&current.map_or(String::new(), |m| format!("{}×{}", m.width, m.height)))),
                ("modes", value(list(monitor.modes.iter().map(Mode::to_qml)))),
            ])
        }))
    }

    /// Меняет один монитор. Остальные сохраняют режим и встают в ряд слева направо.
    fn change(&self, connector: &str, mode_id: &str, scale: f64, transform: u32, primary: bool) -> Config {
        let target = self.monitor(connector).and_then(|m| m.mode(mode_id));
        let mut logical = self.logical.clone();
        logical.sort_by_key(|l| l.x);
        let mut next = 0;
        logical
            .into_iter()
            .map(|mut l| {
                let ours = l.connectors.iter().any(|c| c == connector);
                if ours {
                    (l.scale, l.transform) = (scale, transform);
                }
                if primary {
                    l.primary = ours;
                }
                let modes: Vec<_> = l
                    .connectors
                    .iter()
                    .map(|c| {
                        let monitor = self.monitor(c);
                        let current = monitor.and_then(Monitor::current);
                        let mode = match target {
                            Some(target) if c == connector => Some(target),
                            // Копия экрана должна остаться того же размера
                            Some(target) if ours => monitor.and_then(|m| m.similar(target)).or(current),
                            _ => current,
                        };
                        (c, mode)
                    })
                    .collect();
                let x = next;
                next += modes.first().and_then(|(_, mode)| *mode).map_or(0, |m| self.size(m, l.scale, l.transform).0);
                let monitors = modes.into_iter().map(|(c, m)| output(c, m.map_or("", |m| &m.id))).collect();
                (x, 0, l.scale, l.transform, l.primary, monitors)
            })
            .collect()
    }

    /// Включённые мониторы схемы с режимами, в которых они будут работать.
    fn enabled<'a>(&'a self, items: &'a [Item]) -> Result<Vec<(&'a Item, &'a Monitor, &'a Mode)>, &'static str> {
        let enabled: Vec<_> = items
            .iter()
            .filter_map(|item| {
                let monitor = self.monitor(&item.connector)?;
                Some((item, monitor, monitor.active()?))
            })
            .collect();
        if enabled.is_empty() { Err("At least one display must stay on") } else { Ok(enabled) }
    }

    /// Мониторы стоят так, как на схеме.
    fn arrange(&self, items: &[Item]) -> Result<Config, &'static str> {
        let enabled = self.enabled(items)?;
        let left = enabled.iter().map(|(item, ..)| item.x).min().unwrap_or(0);
        let top = enabled.iter().map(|(item, ..)| item.y).min().unwrap_or(0);
        let main = enabled
            .iter()
            .position(|(item, ..)| self.logical(&item.connector).is_some_and(|l| l.primary))
            .unwrap_or(0);
        let place = |(i, (item, monitor, mode)): (usize, &(&Item, &Monitor, &Mode))| {
            // Масштаб и поворот от повтора экранов отдельному монитору не подходят
            let old = self.logical(&item.connector).filter(|l| l.connectors.len() == 1);
            let (scale, transform) = old.map_or((mode.preferred_scale, 0), |l| (l.scale, l.transform));
            let monitors = vec![output(&monitor.connector, &mode.id)];
            (item.x - left, item.y - top, scale, transform, i == main, monitors)
        };
        Ok(enabled.iter().enumerate().map(place).collect())
    }

    /// Все мониторы показывают одно и то же в самом большом общем разрешении.
    fn mirror(&self, items: &[Item]) -> Result<Config, &'static str> {
        let enabled = self.enabled(items)?;
        let first = enabled[0].1;
        let size = first
            .modes
            .iter()
            .map(Mode::size)
            .filter(|size| enabled.iter().all(|(_, monitor, _)| monitor.modes.iter().any(|m| m.size() == *size)))
            .max_by_key(|(w, h)| w * h)
            .ok_or("These displays have no resolution in common")?;
        let modes: Vec<_> = enabled
            .iter()
            .filter_map(|(_, monitor, _)| {
                let same = monitor.modes.iter().filter(|m| m.size() == size);
                Some((monitor, same.max_by(|a, b| a.refresh.total_cmp(&b.refresh))?))
            })
            .collect();
        let scale = self.logical(&first.connector).map_or(1.0, |l| l.scale);
        let scale = if modes.iter().all(|(_, mode)| mode.scales.contains(&scale)) { scale } else { 1.0 };
        let monitors = modes.iter().map(|(monitor, mode)| output(&monitor.connector, &mode.id)).collect();
        Ok(vec![(0, 0, scale, 0, true, monitors)])
    }
}

fn output(connector: &str, mode: &str) -> (String, String, Props) {
    (connector.to_owned(), mode.to_owned(), Props::new())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn mode(width: i32, height: i32, refresh: f64, current: bool) -> Mode {
        Mode {
            id: format!("{width}x{height}@{refresh}"),
            width,
            height,
            refresh,
            preferred_scale: 1.0,
            scales: vec![1.0, 1.25, 2.0],
            current,
            preferred: false,
        }
    }

    fn state() -> State {
        let monitor = |connector: &str, modes| Monitor {
            connector: connector.into(),
            name: "Dell".into(),
            builtin: false,
            modes,
        };
        let logical = |x, scale, primary, connector: &str| Logical {
            x,
            y: 0,
            scale,
            transform: 0,
            primary,
            connectors: vec![connector.into()],
        };
        State {
            serial: 1,
            scaled_layout: true,
            monitors: vec![
                monitor("eDP-1", vec![mode(2560, 1600, 60.0, true), mode(1920, 1080, 60.0, false)]),
                monitor("HDMI-1", vec![mode(1920, 1080, 60.0, true), mode(1920, 1080, 144.0, false)]),
            ],
            logical: vec![logical(1280, 1.0, false, "HDMI-1"), logical(0, 2.0, true, "eDP-1")],
        }
    }

    fn item(connector: &str, x: i32, y: i32) -> Item {
        Item { connector: connector.into(), x, y }
    }

    /// (x, y, масштаб, главный, режимы)
    fn short(config: Config) -> Vec<(i32, i32, f64, bool, Vec<String>)> {
        config.into_iter().map(|(x, y, s, _, p, m)| (x, y, s, p, m.into_iter().map(|m| m.1).collect())).collect()
    }

    #[test]
    fn changed_display_moves_its_neighbour() {
        let config = short(state().change("eDP-1", "2560x1600@60", 1.25, 1, false));
        assert_eq!(config[0], (0, 0, 1.25, true, vec!["2560x1600@60".into()]));
        assert_eq!(config[1], (1280, 0, 1.0, false, vec!["1920x1080@60".into()]));
    }

    #[test]
    fn main_display_is_the_only_one() {
        let config = short(state().change("HDMI-1", "1920x1080@144", 1.0, 0, true));
        assert_eq!(config.iter().map(|c| c.3).collect::<Vec<_>>(), [false, true]);
        assert_eq!(config[1].4, ["1920x1080@144"]);
    }

    #[test]
    fn mirrored_neighbour_keeps_the_same_size() {
        let mut state = state();
        state.logical.truncate(1);
        state.logical[0].connectors = vec!["eDP-1".into(), "HDMI-1".into()];
        let config = short(state.change("eDP-1", "1920x1080@60", 1.0, 0, false));
        assert_eq!(config[0].4, ["1920x1080@60", "1920x1080@60"]);
    }

    #[test]
    fn layout_starts_at_zero() {
        let config = short(state().arrange(&[item("HDMI-1", -1920, 100), item("eDP-1", 0, -20)]).unwrap());
        assert_eq!((config[0].0, config[0].1, config[0].3), (0, 120, false));
        assert_eq!((config[1].0, config[1].1, config[1].2, config[1].3), (1920, 0, 2.0, true));
        assert!(state().arrange(&[]).is_err());
    }

    #[test]
    fn mirror_uses_the_largest_common_size() {
        let items = [item("eDP-1", 0, 0), item("HDMI-1", 0, 0)];
        let config = short(state().mirror(&items).unwrap());
        assert_eq!(config, [(0, 0, 2.0, true, vec!["1920x1080@60".into(), "1920x1080@144".into()])]);
        let mut state = state();
        state.monitors[1].modes = vec![mode(800, 600, 60.0, true)];
        assert!(state.mirror(&items).is_err());
    }

    #[test]
    fn same_names_get_a_connector() {
        let state = state();
        assert_eq!(state.name(&state.monitors[0]), "Dell (eDP-1)");
        assert_eq!(state.size(&state.monitors[0].modes[0], 2.0, 1), (800, 1280));
        assert!(state.fractional());
    }
}
