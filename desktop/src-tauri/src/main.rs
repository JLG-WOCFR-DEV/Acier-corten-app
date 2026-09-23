#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]
use std::{io::{BufRead, BufReader, Write, Read}, process::{Command, Stdio}, sync::{Arc, Mutex}};
use tauri::{Emitter, Manager};

#[derive(Default, Clone)]
struct Worker(Arc<Mutex<Option<u32>>>);

fn python() -> std::path::PathBuf {
    if let Some(path) = std::env::var_os("ACIER_CORTEN_PYTHON") { return path.into(); }
    let local = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../../.venv/bin/python");
    if local.is_file() { local } else { "python3".into() }
}

#[tauri::command]
async fn request(app: tauri::AppHandle, state: tauri::State<'_, Worker>, payload: serde_json::Value) -> Result<serde_json::Value, String> {
    let worker = state.inner().clone();
    tauri::async_runtime::spawn_blocking(move || {
        let mut slot = worker.0.lock().map_err(|_| "État worker indisponible")?;
        if slot.is_some() { return Err("Une opération est déjà en cours".into()); }
        let mut child = Command::new(python()).args(["-u", "-m", "oxypanel.desktop_worker"])
            .env("XDG_CACHE_HOME", std::env::temp_dir().join("acier-corten-cache"))
            .stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped()).spawn()
            .map_err(|e| format!("Worker Python indisponible : {e}"))?;
        *slot = Some(child.id()); drop(slot);
        let result = (|| {
            let mut input = child.stdin.take().ok_or("Entrée worker indisponible")?;
            writeln!(input, "{}", payload).map_err(|e| e.to_string())?; drop(input);
            let stderr = child.stderr.take().ok_or("Journal worker indisponible")?;
            let stderr_reader = std::thread::spawn(move || {
                let mut text = String::new(); let _ = BufReader::new(stderr).take(32768).read_to_string(&mut text); text
            });
            let output = child.stdout.take().ok_or("Sortie worker indisponible")?;
            let mut answer = None; let mut error = None;
            for line in BufReader::new(output).lines() {
                let line = line.map_err(|e| e.to_string())?;
                match serde_json::from_str::<serde_json::Value>(&line) {
                    Ok(event) => match event["event"].as_str() {
                        Some("result") => answer = Some(event["data"].clone()),
                        Some("error") => error = Some(event["data"]["message"].as_str().unwrap_or("Erreur worker").to_string()),
                        _ => { let _ = app.emit("worker-progress", event["data"].clone()); }
                    },
                    Err(_) => { let _ = app.emit("worker-progress", serde_json::json!({"message":line})); }
                }
            }
            let status = child.wait().map_err(|e| e.to_string())?;
            let log = stderr_reader.join().unwrap_or_default();
            if !status.success() { return Err(error.unwrap_or_else(|| format!("Worker arrêté : {status}. {log}"))); }
            answer.ok_or_else(|| error.unwrap_or_else(|| "Aucune réponse structurée du worker".into()))
        })();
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
        .invoke_handler(tauri::generate_handler![request,cancel,open_report,initial_project,viewer_diagnostic])
        .on_window_event(|window,event| { if let tauri::WindowEvent::CloseRequested { .. } = event {
            let state = window.state::<Worker>(); let _ = interrupt(&state);
        }})
        .run(tauri::generate_context!()).expect("Impossible de démarrer Acier Corten");
}

#[cfg(test)]
mod tests {
    #[test]
    fn failure_trace_keeps_the_worker_message() {
        let line = super::worker_trace("propose_correction", false, "La proposition ne change pas le motif");
        assert_eq!(line, "Worker propose_correction: failed: La proposition ne change pas le motif");
        assert!(super::worker_trace("open_project", true, "").ends_with("completed"));
    }
}
