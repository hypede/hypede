//! Запуск внешних программ.

use std::{
    io::{self, Write},
    os::unix::process::CommandExt,
    process::{Command, Output, Stdio},
    sync::mpsc,
    thread,
    time::Duration,
};

use rustix::process::{Pid, Signal, kill_process};

/// Команда из списка аргументов; первый — программа.
pub fn command(argv: &[String]) -> Option<Command> {
    let (program, args) = argv.split_first()?;
    let mut command = Command::new(program);
    command.args(args);
    Some(command)
}

/// Запускает отдельно от «Настроек»: они могут закрыться раньше.
pub fn detach(mut command: Command) -> bool {
    let child = command.stdin(Stdio::null()).process_group(0).spawn();
    child.map(|mut child| thread::spawn(move || child.wait())).is_ok()
}

/// Отдаёт программе `input` и ждёт её не дольше `timeout`.
pub fn run(mut command: Command, input: Vec<u8>, timeout: Duration) -> io::Result<Output> {
    let mut child = command.stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped()).spawn()?;
    let pid = Pid::from_child(&child);
    if let Some(mut stdin) = child.stdin.take() {
        thread::spawn(move || stdin.write_all(&input));
    }
    let (sender, result) = mpsc::channel();
    thread::spawn(move || sender.send(child.wait_with_output()));
    result.recv_timeout(timeout).unwrap_or_else(|_| {
        let _ = kill_process(pid, Signal::KILL);
        Err(io::ErrorKind::TimedOut.into())
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn passes_input_and_stops_on_timeout() {
        let output = run(Command::new("cat"), b"abc".to_vec(), Duration::from_secs(5)).unwrap();
        assert_eq!(output.stdout, b"abc");
        let mut sleep = Command::new("sleep");
        sleep.arg("5");
        let error = run(sleep, Vec::new(), Duration::from_millis(50)).unwrap_err();
        assert_eq!(error.kind(), io::ErrorKind::TimedOut);
    }
}
