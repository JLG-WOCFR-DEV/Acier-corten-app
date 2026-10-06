#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]
use std::{io::{BufRead, BufReader, Read, Write}, process::{Child, Command, Stdio}, sync::{Arc, Mutex}};
use tauri::{Emitter, Manager};

#[derive(Default, Clone)]
struct Worker(Arc<Mutex<Option<u32>>>);

fn resolve_worker(explicit: Option<&std::ffi::OsStr>, executable: &std::path::Path) -> Result<std::path::PathBuf, String> {
    if let Some(value) = explicit {
        if value.is_empty() {
            return Err("ACIER_CORTEN_PYTHON est vide. Le .venv du dépôt de développement n'est pas utilisé.".into());
        }
        let path = std::path::PathBuf::from(value);
        if path.is_file() {
            return Ok(path);
        }
        return Err(format!("Worker introuvable : {}. Le .venv du dépôt de développement n'est pas utilisé.", path.display()));
    }
    if let Some(parent) = executable.parent() {
        let bundled = parent.join("../lib/acier-corten/bin/python");
        if bundled.is_file() {
            return Ok(bundled);
        }
    }
    Err("Worker Python non configuré. Définir ACIER_CORTEN_PYTHON, ou placer l'interpréteur dans lib/acier-corten/bin/python à côté de l'application. Le .venv du dépôt de développement n'est pas utilisé.".into())
}

fn python() -> Result<std::path::PathBuf, String> {
    let explicit = std::env::var_os("ACIER_CORTEN_PYTHON");
    let executable = std::env::current_exe().map_err(|error| error.to_string())?;
    resolve_worker(explicit.as_deref(), &executable)
}

// This command stays available even when Python cannot start. current_exe
// identifies this process, not the release selected for the next launch.
#[tauri::command]
fn runtime_identity() -> serde_json::Value {
    serde_json::json!({"version": env!("CARGO_PKG_VERSION"),
        "executable": std::env::current_exe().ok().map(|path| path.to_string_lossy().into_owned())})
}

fn drain_bounded(mut reader: impl Read, limit: usize) -> String {
    let mut kept: Vec<u8> = Vec::new();
    let mut buf = [0u8; 8192];
    loop {
        match reader.read(&mut buf) {
            Ok(0) => break,
            Ok(n) => {
                kept.extend_from_slice(&buf[..n]);
                if kept.len() > limit {
                    let extra = kept.len() - limit;
                    kept.drain(..extra);
                }
            }
            Err(_) => break,
        }
    }
    String::from_utf8_lossy(&kept).into_owned()
}

fn reap(child: &mut Child) {
    let _ = child.kill();
    let _ = child.wait();
}

fn transport_error(message: &str, code: &str, payload: &serde_json::Value) -> String {
    worker_error(&serde_json::json!({"message": message, "code": code, "operation": payload["operation"].as_str()}))
}

fn exchange(child: &mut Child, payload: &serde_json::Value, mut progress: impl FnMut(serde_json::Value)) -> Result<serde_json::Value, String> {
    let mut input = match child.stdin.take() {
        Some(input) => input,
        None => {
            reap(child);
            return Err(transport_error("Entrée worker indisponible", "worker_io", payload));
        }
    };
    if writeln!(input, "{payload}").is_err() {
        drop(input);
        reap(child);
        return Err(transport_error("Envoi de la requête au worker interrompu", "worker_io", payload));
    }
    drop(input);
    let stderr = match child.stderr.take() {
        Some(stderr) => stderr,
        None => { reap(child); return Err(transport_error("Journal worker indisponible", "worker_io", payload)); }
    };
    // Drain even on failure to avoid a blocked subprocess. Never expose raw
    // stderr as a public error: native crashes and libraries may print secrets.
    let stderr_reader = std::thread::spawn(move || drain_bounded(stderr, 32_768));
    let output = match child.stdout.take() {
        Some(output) => output,
        None => {
            reap(child);
            let _ = stderr_reader.join();
            return Err(transport_error("Sortie worker indisponible", "worker_io", payload));
        }
    };
    let mut answer = None;
    let mut error = None;
    let mut read_failed = false;
    for line in BufReader::new(output).lines() {
        let line = match line {
            Ok(line) => line,
            Err(_) => { read_failed = true; break; }
        };
        match serde_json::from_str::<serde_json::Value>(&line) {
            Ok(event) => match event["event"].as_str() {
                Some("result") => answer = Some(event["data"].clone()),
                Some("error") => error = Some(worker_error(&event["data"])),
                Some("progress") => progress(event["data"].clone()),
                _ => {},
            },
            Err(_) => {},
        }
    }
    if read_failed { reap(child); }
    let status = child.wait();
    let _ = stderr_reader.join();
    if read_failed {
        return Err(transport_error("Lecture de la réponse worker interrompue", "worker_io", payload));
    }
    let status = match status {
        Ok(status) => status,
        Err(_) => { reap(child); return Err(transport_error("État de fin du worker indisponible", "worker_io", payload)); }
    };
    if let Some(error) = error { return Err(error); }
    if !status.success() {
        return Err(transport_error(&format!("Worker arrêté : {status}. Aucune réussite confirmée."), "worker_terminated", payload));
    }
    answer.ok_or_else(|| transport_error("Aucune réponse structurée du worker", "worker_protocol", payload))
}

#[tauri::command]
async fn request(app: tauri::AppHandle, state: tauri::State<'_, Worker>, payload: serde_json::Value) -> Result<serde_json::Value, String> {
    let worker = state.inner().clone();
    tauri::async_runtime::spawn_blocking(move || {
        let mut slot = worker.0.lock().map_err(|_| "État worker indisponible")?;
        if slot.is_some() { return Err("Une opération est déjà en cours".into()); }
        let interpreter = python()?;
        let mut child = Command::new(interpreter).args(["-I", "-u", "-m", "oxypanel.desktop_worker"])
            .env_remove("PYTHONPATH").env_remove("PYTHONHOME")
            .env("XDG_CACHE_HOME", std::env::temp_dir().join("acier-corten-cache"))
            .stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped()).spawn()
            .map_err(|e| format!("Worker Python indisponible : {e}"))?;
        *slot = Some(child.id()); drop(slot);
        let result = exchange(&mut child, &payload, |data| { let _ = app.emit("worker-progress", data); });
        if let Ok(mut slot) = worker.0.lock() { *slot = None; }
        let operation = payload["operation"].as_str().unwrap_or("unknown");
        let detail = match &result { Ok(_) => String::new(), Err(message) => message.clone() };
        let line = worker_trace(operation, result.is_ok(), &detail);
        #[cfg(debug_assertions)]
        eprintln!("{line}");
        write_debug_log(&line);
        result
    }).await.map_err(|e| e.to_string())?
}

fn worker_error(data: &serde_json::Value) -> String {
    serde_json::json!({"kind":"worker_error", "message":data["message"].as_str().unwrap_or("Erreur worker"),
        "code":data["code"].as_str(), "operation":data["operation"].as_str()}).to_string()
}

fn worker_trace(operation: &str, ok: bool, detail: &str) -> String {
    if ok { return format!("Worker {operation}: completed"); }
    let flat = detail.split_whitespace().collect::<Vec<_>>().join(" ");
    let mut chars = flat.chars();
    let short: String = chars.by_ref().take(400).collect();
    let ellipsis = if chars.next().is_some() { "…" } else { "" };
    format!("Worker {operation}: failed: {short}{ellipsis}")
}

fn write_debug_log(line: &str) {
    let Some(target) = std::env::var_os("ACIER_CORTEN_DEBUG") else { return };
    let target = target.to_string_lossy();
    if target.is_empty() || target == "0" || target == "false" { return; }
    let path = if target == "1" || target == "true" { std::path::PathBuf::from("acier-corten-debug.log") } else { std::path::PathBuf::from(target.as_ref()) };
    if let Some(parent) = path.parent() { if !parent.as_os_str().is_empty() { let _ = std::fs::create_dir_all(parent); } }
    if let Ok(mut file) = std::fs::OpenOptions::new().create(true).append(true).open(path) {
        use std::io::Write;
        let _ = writeln!(file, "{line}");
    }
}

fn interrupt(worker: &Worker) -> Result<(), String> {
    let pid = *worker.0.lock().map_err(|_| "État worker indisponible")?;
    if let Some(pid) = pid {
        let status = Command::new("kill").args(["-INT", &pid.to_string()]).status().map_err(|e| e.to_string())?;
        if !status.success() { return Err("Le processus est déjà arrêté ou inaccessible".into()); }
    }
    Ok(())
}

#[tauri::command]
fn cancel(state: tauri::State<'_,Worker>) -> Result<(),String> { interrupt(&state) }

#[tauri::command]
fn initial_project() -> Option<String> {
    let args: Vec<String> = std::env::args().collect();
    args.windows(2).find(|pair| pair[0] == "--project").map(|pair| pair[1].clone())
}

// Local graphics diagnostics only; no file or network access.
#[tauri::command]
fn viewer_diagnostic(payload: serde_json::Value) {
    #[cfg(debug_assertions)]
    eprintln!("Vue3D: {}", payload);
    #[cfg(not(debug_assertions))]
    let _ = payload;
}

#[tauri::command]
fn open_report(path: String) -> Result<(),String> {
    let p = std::path::Path::new(&path);
    if !p.is_file() || p.extension().and_then(|x| x.to_str()) != Some("html") { return Err("Rapport HTML introuvable".into()); }
    #[cfg(target_os = "macos")] let opener = "open";
    #[cfg(not(target_os = "macos"))] let opener = "xdg-open";
    Command::new(opener).arg(p).spawn().map_err(|e| e.to_string())?; Ok(())
}

fn main() {
    tauri::Builder::default().plugin(tauri_plugin_dialog::init()).manage(Worker::default())
        .invoke_handler(tauri::generate_handler![request,cancel,open_report,initial_project,viewer_diagnostic,runtime_identity])
        .on_window_event(|window,event| { if let tauri::WindowEvent::CloseRequested { .. } = event {
            let state = window.state::<Worker>(); let _ = interrupt(&state);
        }})
        .run(tauri::generate_context!()).expect("Impossible de démarrer Acier Corten");
}

#[cfg(test)]
mod tests {
    #[test]
    fn error_envelope_preserves_code_and_operation() {
        let text = super::worker_error(&serde_json::json!({"message":"Version future", "code":"future_schema", "operation":"open_project"}));
        let value: serde_json::Value = serde_json::from_str(&text).unwrap();
        assert_eq!(value["kind"], "worker_error");
        assert_eq!(value["code"], "future_schema");
        assert_eq!(value["operation"], "open_project");
        assert_eq!(value["message"], "Version future");
    }
    #[test]
    fn failure_trace_keeps_the_worker_message() {
        let line = super::worker_trace("propose_correction", false, "La proposition ne change pas le motif");
        assert_eq!(line, "Worker propose_correction: failed: La proposition ne change pas le motif");
        assert!(super::worker_trace("open_project", true, "").ends_with("completed"));
    }

    #[test]
    fn stderr_drain_reads_everything_and_keeps_the_tail() {
        let text = super::drain_bounded(&b"abcdefghijklmnopqrstuvwxyz"[..], 4);
        assert_eq!(text, "wxyz");
        let mut child = super::Command::new("python3").args(["-c", "import sys; sys.stderr.write('x'*200000); sys.stdout.write('ok\\n')"])
            .stdout(super::Stdio::piped()).stderr(super::Stdio::piped()).spawn().unwrap();
        let stderr = child.stderr.take().unwrap();
        let reader = std::thread::spawn(move || super::drain_bounded(stderr, 1024));
        let mut stdout = String::new();
        let mut output = child.stdout.take().unwrap();
        std::io::Read::read_to_string(&mut output, &mut stdout).unwrap();
        let status = child.wait().unwrap();
        let log = reader.join().unwrap();
        assert!(status.success());
        assert_eq!(stdout.trim(), "ok");
        assert_eq!(log.len(), 1024);
        assert!(log.chars().all(|item| item == 'x'));
    }

    #[test]
    fn worker_resolution_never_uses_the_development_environment() {
        let root = std::env::temp_dir().join(format!("acier-worker-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&root);
        let bundled = root.join("lib/acier-corten/bin");
        std::fs::create_dir_all(&bundled).unwrap();
        std::fs::write(bundled.join("python"), b"worker").unwrap();
        let binary = root.join("bin/acier-corten-desktop");
        std::fs::create_dir_all(binary.parent().unwrap()).unwrap();
        std::fs::write(&binary, b"app").unwrap();
        let resolved = super::resolve_worker(None, &binary).unwrap();
        assert!(resolved.is_file());
        assert!(resolved.ends_with("lib/acier-corten/bin/python"));
        let missing = super::resolve_worker(Some(std::ffi::OsStr::new("/absent/python")), &binary).unwrap_err();
        assert!(missing.contains("introuvable"));
        assert!(missing.contains(".venv"));
        let elsewhere = std::env::temp_dir().join(format!("acier-worker-bare-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&elsewhere);
        let bare = elsewhere.join("bin/app");
        std::fs::create_dir_all(bare.parent().unwrap()).unwrap();
        std::fs::write(&bare, b"app").unwrap();
        let absent = super::resolve_worker(None, &bare).unwrap_err();
        let _ = std::fs::remove_dir_all(&elsewhere);
        assert!(absent.contains("non configuré"));
        assert!(super::resolve_worker(Some(std::ffi::OsStr::new("")), &binary).is_err());
        let _ = std::fs::remove_dir_all(&root);
    }

    #[test]
    fn ipc_failure_reaps_the_child() {
        let mut child = super::Command::new("sleep").arg("30").stdin(super::Stdio::null()).spawn().unwrap();
        let pid = child.id();
        super::reap(&mut child);
        let probe = super::Command::new("kill").args(["-0", &pid.to_string()])
            .stdout(super::Stdio::null()).stderr(super::Stdio::null()).status().unwrap();
        assert!(!probe.success());
    }

    fn scripted_exchange(script: &str) -> Result<serde_json::Value, String> {
        let mut child = super::Command::new("python3").args(["-c", script])
            .stdin(super::Stdio::piped()).stdout(super::Stdio::piped()).stderr(super::Stdio::piped()).spawn().unwrap();
        super::exchange(&mut child, &serde_json::json!({"operation":"analyze"}), |_| {})
    }

    #[test]
    fn raw_crash_output_is_not_a_public_error() {
        let error = scripted_exchange("import sys; sys.stdin.readline(); sys.stderr.write('secret-sentinel'); sys.exit(3)").unwrap_err();
        let data: serde_json::Value = serde_json::from_str(&error).unwrap();
        assert_eq!(data["code"], "worker_terminated");
        assert_eq!(data["operation"], "analyze");
        assert!(!error.contains("secret-sentinel"));
    }

    #[cfg(unix)]
    #[test]
    fn sigkill_without_json_is_reported_by_the_parent() {
        let error = scripted_exchange("import sys, os, signal; sys.stdin.readline(); os.kill(os.getpid(), signal.SIGKILL)").unwrap_err();
        let data: serde_json::Value = serde_json::from_str(&error).unwrap();
        assert_eq!(data["code"], "worker_terminated");
    }

    #[test]
    fn empty_success_is_a_protocol_error() {
        let error = scripted_exchange("import sys; sys.stdin.readline()").unwrap_err();
        let data: serde_json::Value = serde_json::from_str(&error).unwrap();
        assert_eq!(data["code"], "worker_protocol");
    }

    #[test]
    fn an_error_event_wins_over_a_result_and_a_zero_exit() {
        let error = scripted_exchange("import sys; sys.stdin.readline(); print('{\"event\":\"result\",\"data\":{}}'); print('{\"event\":\"error\",\"data\":{\"message\":\"Refus\",\"code\":\"schema\",\"operation\":\"analyze\"}}')").unwrap_err();
        let data: serde_json::Value = serde_json::from_str(&error).unwrap();
        assert_eq!(data["code"], "schema");
        assert_eq!(data["message"], "Refus");
    }

    #[test]
    fn missing_input_pipe_is_structured_and_reaps_the_child() {
        let mut child = super::Command::new("sleep").arg("30").stdin(super::Stdio::null()).spawn().unwrap();
        let error = super::exchange(&mut child, &serde_json::json!({"operation":"analyze"}), |_| {}).unwrap_err();
        let data: serde_json::Value = serde_json::from_str(&error).unwrap();
        assert_eq!(data["code"], "worker_io");
        assert!(child.try_wait().unwrap().is_some());
    }

}
