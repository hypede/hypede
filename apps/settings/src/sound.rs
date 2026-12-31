//! Звук через pactl. Читает и следит за изменениями отдельный поток,
//! в поток Qt уходит уже готовый результат.

use std::{
    io::{BufRead, BufReader},
    pin::Pin,
    process::{Command, Stdio},
    sync::mpsc::{Receiver, channel},
    thread,
    time::Duration,
};

use cxx_qt::{CxxQtType, Threading};
use cxx_qt_lib::{QString, QVariant};
use serde_json::Value;

use crate::values::{List, list, map, text, value};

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
        #[qproperty(QList_QVariant, outputs, READ, NOTIFY = changed)]
        #[qproperty(QList_QVariant, inputs, READ, NOTIFY = changed)]
        #[qproperty(QList_QVariant, apps, READ, NOTIFY = changed)]
        type Sound = super::SoundRust;

        #[qsignal]
        fn changed(self: Pin<&mut Sound>);

        #[qinvokable]
        #[cxx_name = "setDefault"]
        fn set_default(self: &Sound, kind: &QString, name: &QString);

        #[qinvokable]
        #[cxx_name = "setVolume"]
        fn set_volume(self: &Sound, kind: &QString, name: &QString, volume: f64);

        #[qinvokable]
        #[cxx_name = "setMuted"]
        fn set_muted(self: &Sound, kind: &QString, name: &QString, muted: bool);
    }

    impl cxx_qt::Threading for Sound {}
    impl cxx_qt::Initialize for Sound {}
}

#[derive(Default)]
pub struct SoundRust {
    available: bool,
    outputs: List,
    inputs: List,
    apps: List,
}

impl cxx_qt::Initialize for qobject::Sound {
    fn initialize(mut self: Pin<&mut Self>) {
        let available = Command::new("pactl").arg("--version").output().is_ok();
        self.as_mut().rust_mut().available = available;
        if !available {
            return;
        }
        let qt = self.qt_thread();
        thread::spawn(move || {
            let events = subscribe();
            while wait(&events) {
                if let Some(state) = State::read() {
                    let sent = qt.queue(move |mut sound| {
                        let mut this = sound.as_mut().rust_mut();
                        (this.outputs, this.inputs, this.apps) = state.lists();
                        sound.changed();
                    });
                    if sent.is_err() {
                        return;
                    }
                }
            }
        });
    }
}

impl qobject::Sound {
    fn set_default(&self, kind: &QString, name: &QString) {
        pactl([&format!("set-default-{}", target(kind)), &name.to_string()]);
    }

    fn set_volume(&self, kind: &QString, name: &QString, volume: f64) {
        let percent = format!("{}%", (volume.max(0.0) * 100.0).round());
        pactl([&format!("set-{}-volume", target(kind)), &name.to_string(), &percent]);
    }

    fn set_muted(&self, kind: &QString, name: &QString, muted: bool) {
        pactl([&format!("set-{}-mute", target(kind)), &name.to_string(), if muted { "1" } else { "0" }]);
    }
}

fn target(kind: &QString) -> &'static str {
    match kind.to_string().as_str() {
        "output" => "sink",
        "input" => "source",
        _ => "sink-input",
    }
}

fn pactl<const N: usize>(args: [&str; N]) {
    if let Ok(mut child) = Command::new("pactl").args(args).spawn() {
        thread::spawn(move || child.wait());
    }
}

/// Первое событие приходит сразу, дальше — строка `pactl subscribe`; если pactl вышел, запускается снова.
fn subscribe() -> Receiver<()> {
    let (events, receiver) = channel();
    let _ = events.send(());
    thread::spawn(move || {
        loop {
            if let Ok(mut child) = Command::new("pactl").arg("subscribe").stdout(Stdio::piped()).spawn() {
                for _ in BufReader::new(child.stdout.take().unwrap()).lines().map_while(Result::ok) {
                    if events.send(()).is_err() {
                        let _ = child.kill();
                        return;
                    }
                }
                let _ = child.wait();
            }
            thread::sleep(Duration::from_secs(2));
            if events.send(()).is_err() {
                return;
            }
        }
    });
    receiver
}

/// Ждёт событие и собирает идущие подряд за 150 мс в одно.
fn wait(events: &Receiver<()>) -> bool {
    let more = events.recv().is_ok();
    thread::sleep(Duration::from_millis(150));
    while events.try_recv().is_ok() {}
    more
}

struct State {
    info: Value,
    sinks: Value,
    sources: Value,
    streams: Value,
}

impl State {
    fn read() -> Option<Self> {
        let ask = |args: &[&str]| {
            let out = Command::new("pactl").args(["-f", "json"]).args(args).output().ok()?;
            serde_json::from_slice(&out.stdout).ok()
        };
        Some(Self {
            info: ask(&["info"])?,
            sinks: ask(&["list", "sinks"])?,
            sources: ask(&["list", "sources"])?,
            streams: ask(&["list", "sink-inputs"])?,
        })
    }

    fn lists(&self) -> (List, List, List) {
        let device = |item: &Value, default: &str| {
            let name = string(&item["name"]);
            map([
                ("name", text(name)),
                ("description", text(string(&item["description"]))),
                ("volume", value(volume(item))),
                ("muted", value(item["mute"] == true)),
                ("isDefault", value(name == string(&self.info[default]))),
            ])
        };
        let microphone = |item: &&Value| {
            matches!(string(&item["monitor_of_sink"]), "" | "n/a") && !string(&item["name"]).ends_with(".monitor")
        };
        (
            list(items(&self.sinks).map(|s| device(s, "default_sink_name"))),
            list(items(&self.sources).filter(microphone).map(|s| device(s, "default_source_name"))),
            list(items(&self.streams).filter(|s| s["properties"]["media.role"] != "event").map(app)),
        )
    }
}

fn app(item: &Value) -> QVariant {
    let props = &item["properties"];
    let name = match string(&props["application.name"]) {
        "" => string(&props["media.name"]),
        name => name,
    };
    map([
        ("index", text(&item["index"].as_i64().unwrap_or(0).to_string())),
        ("name", text(name)),
        ("icon", text(string(&props["application.icon_name"]))),
        ("volume", value(volume(item))),
        ("muted", value(item["mute"] == true)),
    ])
}

fn items(value: &Value) -> impl Iterator<Item = &Value> {
    value.as_array().into_iter().flatten()
}

fn string(value: &Value) -> &str {
    value.as_str().unwrap_or_default()
}

/// Средняя громкость по каналам.
fn volume(item: &Value) -> f64 {
    let channels: Vec<_> = item["volume"].as_object().into_iter().flat_map(|v| v.values()).collect();
    let sum: f64 = channels.iter().filter_map(|c| c["value"].as_f64()).sum();
    if channels.is_empty() { 0.0 } else { sum / channels.len() as f64 / 65536.0 }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn volume_is_average_of_channels() {
        let item = serde_json::json!({"volume": {"front-left": {"value": 65536}, "front-right": {"value": 32768}}});
        assert_eq!(volume(&item), 0.75);
        assert_eq!(volume(&Value::Null), 0.0);
    }
}
