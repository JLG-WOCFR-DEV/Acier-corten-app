#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]
use std::{
    collections::{HashSet, VecDeque},
    io::{BufRead, BufReader, Read, Write},
    process::{Child, Command, Stdio},
    sync::{Arc, Mutex, MutexGuard},
    time::{Duration, Instant},
};
use tauri::{Emitter, Manager};

#[derive(Default, Clone)]
struct Worker(Arc<Mutex<WorkerState>>);

#[derive(Default)]
struct CalculationWorker(Worker);

#[derive(Default)]
struct WorkerState {
    job: Option<WorkerJob>,
    pending_cancellations: HashSet<String>,
    completed: VecDeque<String>,
    closing: bool,
    warm: Option<WarmChild>,
}
// A worker started ahead of time with its modules imported, waiting for its
// single request. It is still one process per request, cancelled by SIGINT and
// finished at end of output; only the import time is paid while the user is idle.
struct WarmChild {
    child: Child,
    interpreter: std::path::PathBuf,
    started: Instant,
}
// Bounds how stale the imported code of a prepared worker can be.
const WARM_MAX_AGE: Duration = Duration::from_secs(600);
// The guard looks at the prepared worker this often and replaces it a little
// before WARM_MAX_AGE, so the first action after a pause never finds it expired.
const WARM_CHECK_EVERY: Duration = Duration::from_secs(30);
const WARM_REFRESH_AGE: Duration = Duration::from_secs(WARM_MAX_AGE.as_secs() - 2 * WARM_CHECK_EVERY.as_secs());
fn spawn_worker(interpreter: &std::path::Path, preload: bool) -> std::io::Result<Child> {
    let mut command = Command::new(interpreter);
    command
        .args(["-I", "-u", "-m", "oxypanel.desktop_worker"])
        .env_remove("PYTHONPATH")
        .env_remove("PYTHONHOME")
        .env("XDG_CACHE_HOME", std::env::temp_dir().join("acier-corten-cache"))
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped());
    if preload {
        command.env("ACIER_CORTEN_PRELOAD", "1");
    }
    command.spawn()
}
/// The prepared worker, if it is still waiting, comes from this interpreter and is recent.
/// Any other prepared worker is stopped: it is never reused.
fn take_warm(slot: &mut WorkerState, interpreter: &std::path::Path, now: Instant) -> Option<Child> {
    let mut warm = slot.warm.take()?;
    let waiting = matches!(warm.child.try_wait(), Ok(None));
    let recent = now.saturating_duration_since(warm.started) < WARM_MAX_AGE;
    if waiting && recent && warm.interpreter == interpreter {
        return Some(warm.child);
    }
    reap(&mut warm.child);
    None
}
/// Keeps a prepared worker unless the window is closing or one is already kept.
fn store_warm(worker: &Worker, mut child: Child, interpreter: std::path::PathBuf, started: Instant) -> bool {
    if let Ok(mut slot) = worker.0.lock() {
        if !slot.closing && slot.warm.is_none() {
            slot.warm = Some(WarmChild { child, interpreter, started });
            return true;
        }
    }
    reap(&mut child);
    false
}
fn prewarm(worker: &Worker, interpreter: std::path::PathBuf) {
    let worker = worker.clone();
    std::thread::spawn(move || {
        let started = Instant::now();
        if let Ok(child) = spawn_worker(&interpreter, true) {
            store_warm(&worker, child, interpreter, started);
        }
    });
}
type Spawn = fn(&std::path::Path) -> std::io::Result<Child>;
/// Replaces a prepared worker that has reached `refresh_age` by a new one from the
/// same interpreter, without waiting for a request. Returns whether one is kept.
fn refresh_warm(worker: &Worker, now: Instant, refresh_age: Duration, spawn: Spawn) -> bool {
    let mut stale = {
        let Ok(mut slot) = worker.0.lock() else { return false };
        let due = slot.warm.as_ref().is_some_and(|warm| now.saturating_duration_since(warm.started) >= refresh_age);
        if slot.closing || !due {
            return false;
        }
        let Some(warm) = slot.warm.take() else { return false };
        warm
    };
    reap(&mut stale.child);
    let started = Instant::now();
    match spawn(&stale.interpreter) {
        Ok(child) => store_warm(worker, child, stale.interpreter, started),
        Err(_) => false,
    }
}
/// Keeps the prepared worker fresh while the window is open; ends once it closes.
fn guard_warm(worker: &Worker, every: Duration, refresh_age: Duration, spawn: Spawn) -> std::thread::JoinHandle<()> {
    let worker = worker.clone();
    std::thread::spawn(move || loop {
        std::thread::sleep(every);
        if worker.0.lock().map_or(true, |slot| slot.closing) {
            return;
        }
        refresh_warm(&worker, Instant::now(), refresh_age, spawn);
    })
}

struct RequestCompletion {
    worker: Worker,
    request_id: Option<String>,
    armed: bool,
}
impl Drop for RequestCompletion {
    fn drop(&mut self) {
        if !self.armed {
            return;
        }
        if let (Some(id), Ok(mut state)) = (self.request_id.as_ref(), self.worker.0.lock()) {
            state.pending_cancellations.remove(id);
            if !state.completed.contains(id) {
                state.completed.push_back(id.clone());
            }
            while state.completed.len() > 64 {
                state.completed.pop_front();
            }
        }
    }
}

fn prepare_request<'a>(
    worker: &'a Worker,
    payload: &serde_json::Value,
    request_id: Option<&str>,
) -> Result<MutexGuard<'a, WorkerState>, String> {
    let mut state = worker
        .0
        .lock()
        .map_err(|_| transport_error("État du moteur indisponible", "worker_io", payload))?;
    if state.closing {
        return Err(transport_error(
            "La fenêtre est fermée. Aucune opération n’a démarré.",
            "service_closed",
            payload,
        ));
    }
    if let Some(id) = request_id {
        if state.pending_cancellations.remove(id) {
            return Err(transport_error(
                "Opération annulée avant démarrage.",
                "cancelled",
                payload,
            ));
        }
        let creation_receipt = matches!(payload["operation"].as_str(),
            Some("new_project" | "new_project_from_motif" | "new_project_from_trial" | "new_project_from_preset" | "restore_project" | "create_motif_draft" | "create_generated_svg_draft" | "duplicate_project" | "resolve_project_creation_repair"));
        if state.completed.iter().any(|done| done == id) && payload["expected_context"].as_str().is_none() && !creation_receipt {
            return Err(transport_error(
                "Identifiant de requête déjà utilisé",
                "worker_protocol",
                payload,
            ));
        }
    }
    if state.job.is_some() {
        return Err(transport_error(
            "Une opération est déjà en cours",
            "worker_busy",
            payload,
        ));
    }
    Ok(state)
}

#[derive(Clone, PartialEq)]
struct WorkerJob {
    pid: u32,
    request_id: Option<String>,
}

// The process and native lock have the same lifetime, including unwinding.
struct ActiveChild {
    child: Child,
    worker: Worker,
    job: WorkerJob,
}
impl Drop for ActiveChild {
    fn drop(&mut self) {
        reap(&mut self.child);
        if let Ok(mut slot) = self.worker.0.lock() {
            if slot.job.as_ref() == Some(&self.job) {
                slot.job = None;
            }
        }
    }
}

fn valid_request_id(id: &str) -> bool {
    !id.is_empty()
        && id.len() <= 128
        && id
            .bytes()
            .all(|c| c.is_ascii_alphanumeric() || c == b'-' || c == b'_')
}

fn python_request(payload: &serde_json::Value, id: Option<&str>) -> serde_json::Value {
    let Some(id) = id else { return payload.clone(); };
    let mut domain = payload.clone();
    let expected = domain.as_object_mut().and_then(|object| object.remove("expected_context"));
    let mut frame = serde_json::json!({"protocol_version": 1, "request_id": id, "payload": domain});
    if let Some(expected) = expected { frame["expected_context"] = expected; }
    frame
}

fn correlated_frame(id: &str, operation: &str, data: serde_json::Value) -> serde_json::Value {
    serde_json::json!({"protocol_version":1, "request_id":id, "operation":operation, "data":data})
}

fn correlated_error(error: String, id: Option<&str>, operation: &str) -> String {
    let Some(id) = id else {
        return error;
    };
    let mut value = match serde_json::from_str::<serde_json::Value>(&error) {
        Ok(value) if value.is_object() && value["kind"] == "worker_error" => value,
        _ => {
            serde_json::json!({"kind":"worker_error", "code":"worker_io", "message":"Communication avec le moteur interrompue."})
        }
    };
    value["protocol_version"] = serde_json::json!(1);
    value["request_id"] = serde_json::json!(id);
    value["operation"] = serde_json::json!(operation);
    value.to_string()
}

fn resolve_worker(
    explicit: Option<&std::ffi::OsStr>,
    executable: &std::path::Path,
) -> Result<std::path::PathBuf, String> {
    if let Some(value) = explicit {
        if value.is_empty() {
            return Err("ACIER_CORTEN_PYTHON est vide. Le .venv du dépôt de développement n'est pas utilisé.".into());
        }
        let path = std::path::PathBuf::from(value);
        if path.is_file() {
            return Ok(path);
        }
        return Err(format!(
            "Worker introuvable : {}. Le .venv du dépôt de développement n'est pas utilisé.",
            path.display()
        ));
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
    let operation = payload["operation"].as_str().or_else(|| payload["payload"]["operation"].as_str());
    worker_error(
        &serde_json::json!({"message": message, "code": code, "operation": operation}),
    )
}

fn exchange(
    child: &mut Child,
    payload: &serde_json::Value,
    mut progress: impl FnMut(serde_json::Value),
) -> Result<serde_json::Value, String> {
    let mut input = match child.stdin.take() {
        Some(input) => input,
        None => {
            reap(child);
            return Err(transport_error(
                "Entrée worker indisponible",
                "worker_io",
                payload,
            ));
        }
    };
    if writeln!(input, "{payload}").is_err() {
        drop(input);
        reap(child);
        return Err(transport_error(
            "Envoi de la requête au worker interrompu",
            "worker_io",
            payload,
        ));
    }
    drop(input);
    let stderr = match child.stderr.take() {
        Some(stderr) => stderr,
        None => {
            reap(child);
            return Err(transport_error(
                "Journal worker indisponible",
                "worker_io",
                payload,
            ));
        }
    };
    // Drain even on failure to avoid a blocked subprocess. Never expose raw
    // stderr as a public error: native crashes and libraries may print secrets.
    let stderr_reader = std::thread::spawn(move || drain_bounded(stderr, 32_768));
    let output = match child.stdout.take() {
        Some(output) => output,
        None => {
            reap(child);
            let _ = stderr_reader.join();
            return Err(transport_error(
                "Sortie worker indisponible",
                "worker_io",
                payload,
            ));
        }
    };
    let mut answer = None;
    let mut error = None;
    let mut read_failed = false;
    for line in BufReader::new(output).lines() {
        let line = match line {
            Ok(line) => line,
            Err(_) => {
                read_failed = true;
                break;
            }
        };
        match serde_json::from_str::<serde_json::Value>(&line) {
            Ok(event) => match event["event"].as_str() {
                Some("result") => answer = Some(event["data"].clone()),
                Some("error") => error = Some(worker_error(&event["data"])),
                Some("progress") => progress(event["data"].clone()),
                _ => {}
            },
            Err(_) => {}
        }
    }
    if read_failed {
        reap(child);
    }
    let status = child.wait();
    let _ = stderr_reader.join();
    if read_failed {
        return Err(transport_error(
            "Lecture de la réponse worker interrompue",
            "worker_io",
            payload,
        ));
    }
    let status = match status {
        Ok(status) => status,
        Err(_) => {
            reap(child);
            return Err(transport_error(
                "État de fin du worker indisponible",
                "worker_io",
                payload,
            ));
        }
    };
    if let Some(error) = error {
        return Err(error);
    }
    if !status.success() {
        return Err(transport_error(
            &format!("Worker arrêté : {status}. Aucune réussite confirmée."),
            "worker_terminated",
            payload,
        ));
    }
    answer.ok_or_else(|| {
        transport_error(
            "Aucune réponse structurée du worker",
            "worker_protocol",
            payload,
        )
    })
}

#[tauri::command]
async fn request(
    app: tauri::AppHandle,
    state: tauri::State<'_, Worker>,
    calculations: tauri::State<'_, CalculationWorker>,
    payload: serde_json::Value,
    request_id: Option<String>,
) -> Result<serde_json::Value, String> {
    let is_calculation = payload["operation"] == "calculate" && payload["interactive"] == true;
    let worker = if is_calculation { calculations.0.clone() } else { state.inner().clone() };
    let operation = payload["operation"]
        .as_str()
        .unwrap_or("unknown")
        .to_owned();
    if request_id.as_ref().is_some_and(|id| !valid_request_id(id)) {
        return Err(correlated_error(
            transport_error(
                "Identifiant de requête invalide",
                "worker_protocol",
                &payload,
            ),
            request_id.as_deref(),
            &operation,
        ));
    }
    let id_for_join = request_id.clone();
    let operation_for_join = operation.clone();
    tauri::async_runtime::spawn_blocking(move || {
        // Declared before `slot` so drop order releases the mutex first, and only armed once
        // `prepare_request` accepts the request (a rejected `worker_busy` duplicate must never
        // mark an in-flight request as completed).
        let mut completion = RequestCompletion { worker: worker.clone(), request_id: request_id.clone(), armed: false };
        let boundary_error = |message: &str, code: &str| correlated_error(transport_error(message, code, &payload), request_id.as_deref(), &operation);
        let mut slot = prepare_request(&worker, &payload, request_id.as_deref()).map_err(|error| correlated_error(error, request_id.as_deref(), &operation))?;
        completion.armed = true;
        let interpreter = python().map_err(|message| boundary_error(&message, "worker_unavailable"))?;
        let child = match take_warm(&mut slot, &interpreter, Instant::now()) {
            Some(child) => child,
            None => spawn_worker(&interpreter, false)
                .map_err(|_| boundary_error("Le moteur Python ne peut pas démarrer. Vérifiez le diagnostic.", "worker_unavailable"))?,
        };
        let job = WorkerJob { pid: child.id(), request_id: request_id.clone() };
        slot.job = Some(job.clone()); drop(slot);
        if !is_calculation { prewarm(&worker, interpreter); }
        let mut process = ActiveChild { child, worker: worker.clone(), job };
        let input = python_request(&payload, request_id.as_deref());
        let result = exchange(&mut process.child, &input, |data| {
            let event = request_id.as_deref().map_or_else(|| data.clone(), |id| correlated_frame(id, &operation, data.clone()));
            let _ = app.emit(if is_calculation { "calculation-progress" } else { "worker-progress" }, event);
        });
        let detail = match &result { Ok(_) => String::new(), Err(message) => message.clone() };
        let line = worker_trace(&operation, result.is_ok(), &detail);
        #[cfg(debug_assertions)]
        eprintln!("{line}");
        write_debug_log(&line);
        result.map(|data| request_id.as_deref().map_or_else(|| data.clone(), |id| correlated_frame(id, &operation, data.clone())))
            .map_err(|error| correlated_error(error, request_id.as_deref(), &operation))
    }).await.map_err(|_| correlated_error(worker_error(&serde_json::json!({"message":"Communication avec le moteur interrompue.","code":"worker_io"})), id_for_join.as_deref(), &operation_for_join))?
}

fn worker_error(data: &serde_json::Value) -> String {
    serde_json::json!({"kind":"worker_error", "message":data["message"].as_str().unwrap_or("Erreur worker"),
        "code":data["code"].as_str(), "operation":data["operation"].as_str()}).to_string()
}

fn worker_trace(operation: &str, ok: bool, detail: &str) -> String {
    if ok {
        return format!("Worker {operation}: completed");
    }
    let flat = detail.split_whitespace().collect::<Vec<_>>().join(" ");
    let mut chars = flat.chars();
    let short: String = chars.by_ref().take(400).collect();
    let ellipsis = if chars.next().is_some() { "…" } else { "" };
    format!("Worker {operation}: failed: {short}{ellipsis}")
}

fn write_debug_log(line: &str) {
    let Some(target) = std::env::var_os("ACIER_CORTEN_DEBUG") else {
        return;
    };
    let target = target.to_string_lossy();
    if target.is_empty() || target == "0" || target == "false" {
        return;
    }
    let path = if target == "1" || target == "true" {
        std::path::PathBuf::from("acier-corten-debug.log")
    } else {
        std::path::PathBuf::from(target.as_ref())
    };
    if let Some(parent) = path.parent() {
        if !parent.as_os_str().is_empty() {
            let _ = std::fs::create_dir_all(parent);
        }
    }
    if let Ok(mut file) = std::fs::OpenOptions::new()
        .create(true)
        .append(true)
        .open(path)
    {
        use std::io::Write;
        let _ = writeln!(file, "{line}");
    }
}

fn interrupt_with(
    worker: &Worker,
    request_id: Option<&str>,
    send: impl FnOnce(u32) -> bool,
) -> Result<serde_json::Value, String> {
    let error = |message: &str, code: &str| {
        correlated_error(
            worker_error(&serde_json::json!({"message":message, "code":code,"operation":"cancel"})),
            request_id,
            "cancel",
        )
    };
    if request_id.is_some_and(|id| !valid_request_id(id)) {
        return Err(error(
            "Identifiant d’annulation invalide",
            "worker_protocol",
        ));
    }
    // Keep the slot held during signalling. The next child cannot occupy it
    // between checking the request ID and sending SIGINT to this exact process.
    let mut slot = worker
        .0
        .lock()
        .map_err(|_| error("État du moteur indisponible", "worker_io"))?;
    let status = if request_id.is_some_and(|id| slot.completed.iter().any(|done| done == id)) {
        "already_finished"
    } else if let Some(job) = slot.job.as_ref() {
        if request_id.is_some() && request_id != job.request_id.as_deref() {
            return Err(error(
                "Cette opération a changé. Son annulation n’a pas été envoyée.",
                "cancel_mismatch",
            ));
        }
        if !send(job.pid) {
            return Err(error(
                "Annulation non confirmée. Attendez la fin de l’opération puis rouvrez le projet.",
                "worker_cancel",
            ));
        }
        "interrupt_requested"
    } else if let Some(id) = request_id {
        // cancel can reach Tauri before request's blocking task is scheduled.
        // Record the intent; this is not a claim that a signal was delivered.
        if slot.pending_cancellations.len() >= 64 && !slot.pending_cancellations.contains(id) {
            return Err(error(
                "Annulation non confirmée. Trop de demandes sont en attente.",
                "worker_cancel",
            ));
        }
        slot.pending_cancellations.insert(id.to_owned());
        "cancellation_recorded"
    } else {
        "already_finished"
    };
    Ok(serde_json::json!({"protocol_version":1,"request_id":request_id,"status":status}))
}

fn interrupt(worker: &Worker, request_id: Option<&str>) -> Result<serde_json::Value, String> {
    interrupt_with(worker, request_id, |pid| {
        Command::new("kill")
            .args(["-INT", &pid.to_string()])
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .status()
            .is_ok_and(|status| status.success())
    })
}

fn close_worker(worker: &Worker) -> Result<serde_json::Value, String> {
    let warm = {
        let mut slot = worker.0.lock().map_err(|_| "État du moteur indisponible")?;
        slot.closing = true;
        slot.warm.take()
    };
    if let Some(mut warm) = warm {
        reap(&mut warm.child);
    }
    interrupt(worker, None)
}

#[tauri::command]
fn cancel(
    state: tauri::State<'_, Worker>,
    calculations: tauri::State<'_, CalculationWorker>,
    calculation: Option<bool>,
    request_id: Option<String>,
) -> Result<serde_json::Value, String> {
    interrupt(if calculation == Some(true) { &calculations.0 } else { &state }, request_id.as_deref())
}

#[tauri::command]
fn initial_project() -> Option<String> {
    let args: Vec<String> = std::env::args().collect();
    args.windows(2)
        .find(|pair| pair[0] == "--project")
        .map(|pair| pair[1].clone())
}

// Local graphics diagnostics only; no file or network access.
#[tauri::command]
fn viewer_diagnostic(payload: serde_json::Value) {
    #[cfg(debug_assertions)]
    eprintln!("Vue3D: {}", payload);
    #[cfg(not(debug_assertions))]
    let _ = payload;
}

fn valid_external_url(url: &str) -> bool {
    if !url.starts_with("https://") || url.len() > 2048 {
        return false;
    }
    if url.chars().any(|c| c.is_control() || c.is_whitespace()) {
        return false;
    }
    let rest = &url["https://".len()..];
    let host = rest
        .split(['/', '?', '#'])
        .next()
        .unwrap_or("");
    !host.is_empty()
        && host.contains('.')
        && !host.starts_with('.')
        && !host.ends_with('.')
        && host
            .chars()
            .all(|c| c.is_ascii_alphanumeric() || matches!(c, '-' | '.' | ':'))
}

fn spawn_detached_opener(target: &std::ffi::OsStr) -> Result<(), String> {
    #[cfg(target_os = "macos")]
    let opener = "open";
    #[cfg(not(target_os = "macos"))]
    let opener = "xdg-open";
    let mut child = Command::new(opener)
        .arg(target)
        .spawn()
        .map_err(|e| e.to_string())?;
    std::thread::spawn(move || {
        let _ = child.wait();
    });
    Ok(())
}

#[tauri::command]
fn open_report(path: String) -> Result<(), String> {
    let canonical = std::path::Path::new(&path)
        .canonicalize()
        .map_err(|_| "Rapport HTML introuvable".to_string())?;
    if !canonical.is_file() || canonical.extension().and_then(|x| x.to_str()) != Some("html") {
        return Err("Rapport HTML introuvable".into());
    }
    spawn_detached_opener(canonical.as_os_str())
}

#[tauri::command]
fn open_external_url(url: String) -> Result<(), String> {
    if !valid_external_url(&url) {
        return Err("Adresse externe refusée : seule une URL https:// valide est autorisée.".into());
    }
    spawn_detached_opener(std::ffi::OsStr::new(&url))
}

// A pasted mask is copied into its project at import, so older cache entries are only leftovers.
const CLIPBOARD_CACHE_KEPT: usize = 12;

/// Remove the oldest pasted masks, keeping the `keep` most recent; a failed removal leaves the file.
fn prune_clipboard_cache(directory: &std::path::Path, keep: usize) {
    let Ok(entries) = std::fs::read_dir(directory) else {
        return;
    };
    let mut masks = Vec::new();
    for entry in entries.flatten() {
        let name = entry.file_name().to_string_lossy().into_owned();
        if !name.starts_with("masque-") || !name.ends_with(".png") {
            continue;
        }
        if let Ok(modified) = entry.metadata().and_then(|metadata| metadata.modified()) {
            masks.push((modified, name, entry.path()));
        }
    }
    masks.sort_by(|a, b| (b.0, &b.1).cmp(&(a.0, &a.1)));
    for (_, _, path) in masks.into_iter().skip(keep) {
        let _ = std::fs::remove_file(path);
    }
}

// Keep the original clipboard bytes available to the same journalled import as a file drop.
fn cache_clipboard_png(
    directory: &std::path::Path,
    bytes: &[u8],
) -> Result<std::path::PathBuf, String> {
    use sha2::{Digest, Sha256};
    if bytes.len() > 8 * 1024 * 1024 || !bytes.starts_with(b"\x89PNG\r\n\x1a\n") {
        return Err("Image PNG attendue, 8 Mio maximum.".into());
    }
    std::fs::create_dir_all(directory).map_err(|e| e.to_string())?;
    let path = directory.join(format!("masque-{:x}.png", Sha256::digest(bytes)));
    if std::fs::read(&path).ok().as_deref() == Some(bytes) {
        return Ok(path);
    }
    prune_clipboard_cache(directory, CLIPBOARD_CACHE_KEPT - 1);
    let tmp = path.with_extension(format!("{}.tmp", std::process::id()));
    let mut file = std::fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(&tmp)
        .map_err(|e| e.to_string())?;
    let result = file.write_all(bytes).and_then(|_| file.sync_all());
    drop(file);
    if let Err(e) = result.and_then(|_| std::fs::rename(&tmp, &path)) {
        let _ = std::fs::remove_file(tmp);
        return Err(e.to_string());
    }
    Ok(path)
}

#[tauri::command]
fn stage_clipboard_png(
    app: tauri::AppHandle,
    request: tauri::ipc::Request<'_>,
) -> Result<String, String> {
    let tauri::ipc::InvokeBody::Raw(bytes) = request.body() else {
        return Err("Image binaire attendue.".into());
    };
    let folder = app
        .path()
        .app_cache_dir()
        .map_err(|e| e.to_string())?
        .join("masques-colles");
    Ok(cache_clipboard_png(&folder, bytes)?
        .to_string_lossy()
        .into_owned())
}

fn main() {
    tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .manage(Worker::default())
        .manage(CalculationWorker::default())
        .setup(|app| {
            // The first action of the session also finds a prepared worker.
            let worker = app.state::<Worker>();
            if let Ok(interpreter) = python() {
                prewarm(&worker, interpreter);
            }
            // A pause longer than WARM_MAX_AGE also ends on a prepared worker.
            guard_warm(&worker, WARM_CHECK_EVERY, WARM_REFRESH_AGE, |interpreter| spawn_worker(interpreter, true));
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![
            request,
            cancel,
            open_report,
            open_external_url,
            stage_clipboard_png,
            initial_project,
            viewer_diagnostic,
            runtime_identity
        ])
        .on_window_event(|window, event| {
            if let tauri::WindowEvent::CloseRequested { .. } = event {
                let state = window.state::<Worker>();
                if close_worker(&window.state::<CalculationWorker>().0).is_err() {
                    write_debug_log("Calculation cancel on close: not confirmed");
                }
                if close_worker(&state).is_err() {
                    write_debug_log("Worker cancel on close: not confirmed");
                }
            }
        })
        .run(tauri::generate_context!())
        .expect("Impossible de démarrer Acier Corten");
}

#[cfg(test)]
mod tests {
    #[test]
    fn pasted_png_keeps_original_bytes_and_reuses_identical_input() {
        let directory = std::env::temp_dir().join(format!("acier-pasted-test-{}", std::process::id()));
        assert!(super::cache_clipboard_png(&directory, b"wrong type").is_err());
        let bytes = b"\x89PNG\r\n\x1a\nexample";
        let path = super::cache_clipboard_png(&directory, bytes).unwrap();
        assert_eq!(super::cache_clipboard_png(&directory, bytes).unwrap(), path);
        assert_eq!(std::fs::read(path).unwrap(), bytes);
        std::fs::remove_dir_all(directory).unwrap();
    }

    #[test]
    fn pasted_png_cache_keeps_only_the_most_recent_masks() {
        let directory = std::env::temp_dir().join(format!("acier-pasted-prune-{}", std::process::id()));
        std::fs::create_dir_all(&directory).unwrap();
        std::fs::write(directory.join("autre.txt"), b"kept").unwrap();
        let mut last = std::path::PathBuf::new();
        for index in 0..(super::CLIPBOARD_CACHE_KEPT + 4) {
            let bytes = [b"\x89PNG\r\n\x1a\n".as_slice(), index.to_string().as_bytes()].concat();
            last = super::cache_clipboard_png(&directory, &bytes).unwrap();
        }
        let masks = std::fs::read_dir(&directory).unwrap().flatten()
            .filter(|entry| entry.file_name().to_string_lossy().starts_with("masque-")).count();
        assert_eq!(masks, super::CLIPBOARD_CACHE_KEPT);
        assert!(last.is_file() && directory.join("autre.txt").is_file());
        std::fs::remove_dir_all(directory).unwrap();
    }

    #[test]
    fn coordinate_echo_keeps_the_exact_decimal_across_native_json() {
        // This pointer coordinate used to change by one ULP in the native JSON
        // parser, making the frontend reject an otherwise current preview.
        let input = r#"{"parameters":{"start":[110.08264005969985,150.08977321903745],"end":[9.963793151101406,150.08977321903745]}}"#;
        let value: serde_json::Value = serde_json::from_str(input).unwrap();
        assert_eq!(value["parameters"]["start"][0].as_f64().unwrap(), 110.08264005969985_f64);
        let encoded = serde_json::to_string(&value).unwrap();
        assert!(encoded.contains("110.08264005969986"));
        let response: serde_json::Value = serde_json::from_str(&encoded).unwrap();
        assert_eq!(response, value);
    }

    fn sleeper() -> std::process::Child {
        std::process::Command::new("sleep").arg("30").spawn().unwrap()
    }

    fn warm(worker: &super::Worker, child: std::process::Child, interpreter: &str, age_s: u64) {
        let started = std::time::Instant::now()
            .checked_sub(std::time::Duration::from_secs(age_s))
            .unwrap();
        worker.0.lock().unwrap().warm = Some(super::WarmChild {
            child,
            interpreter: interpreter.into(),
            started,
        });
    }

    #[test]
    fn a_recent_waiting_worker_from_the_same_interpreter_is_used_once() {
        let worker = super::Worker::default();
        let expected = sleeper();
        let pid = expected.id();
        warm(&worker, expected, "/py", 5);
        let mut slot = worker.0.lock().unwrap();
        let mut child = super::take_warm(&mut slot, std::path::Path::new("/py"), std::time::Instant::now()).unwrap();
        assert_eq!(child.id(), pid);
        assert!(slot.warm.is_none(), "a prepared worker serves a single request");
        assert!(super::take_warm(&mut slot, std::path::Path::new("/py"), std::time::Instant::now()).is_none());
        super::reap(&mut child);
    }

    #[test]
    fn stale_foreign_or_finished_prepared_workers_are_stopped_not_reused() {
        let now = std::time::Instant::now;
        let worker = super::Worker::default();
        warm(&worker, sleeper(), "/py", 601);
        assert!(super::take_warm(&mut worker.0.lock().unwrap(), std::path::Path::new("/py"), now()).is_none());
        warm(&worker, sleeper(), "/other-python", 1);
        assert!(super::take_warm(&mut worker.0.lock().unwrap(), std::path::Path::new("/py"), now()).is_none());
        let mut finished = std::process::Command::new("true").spawn().unwrap();
        while finished.try_wait().unwrap().is_none() {
            std::thread::yield_now();
        }
        warm(&worker, finished, "/py", 1);
        assert!(super::take_warm(&mut worker.0.lock().unwrap(), std::path::Path::new("/py"), now()).is_none());
        assert!(worker.0.lock().unwrap().warm.is_none());
    }

    #[test]
    fn closing_stops_the_prepared_worker_and_refuses_new_ones() {
        let worker = super::Worker::default();
        assert!(super::store_warm(&worker, sleeper(), "/py".into(), std::time::Instant::now()));
        assert!(
            !super::store_warm(&worker, sleeper(), "/py".into(), std::time::Instant::now()),
            "only one prepared worker is kept"
        );
        super::close_worker(&worker).unwrap();
        assert!(worker.0.lock().unwrap().warm.is_none());
        assert!(!super::store_warm(&worker, sleeper(), "/py".into(), std::time::Instant::now()));
        assert!(worker.0.lock().unwrap().warm.is_none());
    }

    fn alive(pid: u32) -> bool {
        super::Command::new("kill")
            .args(["-0", &pid.to_string()])
            .stderr(super::Stdio::null())
            .status()
            .is_ok_and(|status| status.success())
    }

    fn warm_pid(worker: &super::Worker) -> Option<u32> {
        worker.0.lock().unwrap().warm.as_ref().map(|warm| warm.child.id())
    }

    #[test]
    fn an_expired_prepared_worker_is_replaced_without_a_request() {
        let now = std::time::Instant::now;
        assert!(super::WARM_REFRESH_AGE < super::WARM_MAX_AGE, "replaced before a request could find it expired");
        let worker = super::Worker::default();
        let old = sleeper();
        let old_pid = old.id();
        warm(&worker, old, "/py", 11 * 60);
        assert!(super::refresh_warm(&worker, now(), super::WARM_REFRESH_AGE, |_| Ok(sleeper())));
        let pid = warm_pid(&worker).unwrap();
        assert_ne!(pid, old_pid);
        assert!(!alive(old_pid), "the expired worker is stopped");
        assert_eq!(worker.0.lock().unwrap().warm.as_ref().unwrap().interpreter, std::path::Path::new("/py"));
        // The new worker is recent: it is kept, and a request takes it.
        assert!(!super::refresh_warm(&worker, now(), super::WARM_REFRESH_AGE, |_| panic!("a recent worker is kept")));
        assert_eq!(warm_pid(&worker), Some(pid));
        super::close_worker(&worker).unwrap();
        assert!(!alive(pid), "no prepared worker survives closing");
        warm(&worker, sleeper(), "/py", 11 * 60);
        assert!(!super::refresh_warm(&worker, now(), super::WARM_REFRESH_AGE, |_| panic!("nothing starts after closing")));
        let mut left = worker.0.lock().unwrap().warm.take().unwrap();
        super::reap(&mut left.child);
    }

    #[test]
    fn the_guard_refreshes_the_prepared_worker_until_the_window_closes() {
        let worker = super::Worker::default();
        let old = sleeper();
        let old_pid = old.id();
        warm(&worker, old, "/py", 11 * 60);
        let guard = super::guard_warm(
            &worker,
            std::time::Duration::from_millis(10),
            super::WARM_REFRESH_AGE,
            |_| Ok(sleeper()),
        );
        let deadline = std::time::Instant::now() + std::time::Duration::from_secs(10);
        let pid = loop {
            match warm_pid(&worker) {
                Some(pid) if pid != old_pid => break pid,
                _ => assert!(std::time::Instant::now() < deadline, "the guard replaces the expired worker"),
            }
            std::thread::sleep(std::time::Duration::from_millis(5));
        };
        super::close_worker(&worker).unwrap();
        guard.join().unwrap();
        assert!(worker.0.lock().unwrap().warm.is_none());
        assert!(!alive(old_pid) && !alive(pid), "no process survives closing");
    }

    #[test]
    fn after_a_pause_the_first_action_finds_a_prepared_worker() {
        // The pause stands for 15 minutes of inactivity: the refresh age is
        // shortened to 3 s here, the delivered constants are unchanged. The
        // worker replaced at 3 s has 2 s to import its modules, as it would
        // have minutes in the application.
        let python = std::env::var_os("ACIER_CORTEN_BASE_PYTHON").map(std::path::PathBuf::from)
            .unwrap_or_else(|| std::path::PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../.venv/bin/python"));
        let worker = super::Worker::default();
        let first = super::spawn_worker(&python, true).expect("Install the isolated worker before this integration test");
        let first_pid = first.id();
        assert!(super::store_warm(&worker, first, python.clone(), std::time::Instant::now()));
        let refresh = std::time::Duration::from_secs(3);
        let guard = super::guard_warm(&worker, std::time::Duration::from_millis(50), refresh, |interpreter| {
            super::spawn_worker(interpreter, true)
        });
        std::thread::sleep(std::time::Duration::from_secs(5));
        let mut prepared = super::take_warm(&mut worker.0.lock().unwrap(), &python, std::time::Instant::now())
            .expect("a prepared worker is waiting after the pause");
        assert_ne!(prepared.id(), first_pid, "the expired worker was replaced during the pause");
        assert!(!alive(first_pid));
        let frame = serde_json::json!({"operation": "motif_catalog"});
        let started = std::time::Instant::now();
        let warm = super::exchange(&mut prepared, &frame, |_| {}).unwrap();
        let warm_time = started.elapsed();
        let mut cold = super::spawn_worker(&python, false).unwrap();
        let started = std::time::Instant::now();
        let fresh = super::exchange(&mut cold, &frame, |_| {}).unwrap();
        let cold_time = started.elapsed();
        eprintln!("first action after the pause: prepared worker {warm_time:?}, cold start {cold_time:?}");
        assert_eq!(warm, fresh);
        assert!(warm_time < cold_time, "prepared {warm_time:?} is not faster than cold {cold_time:?}");
        super::close_worker(&worker).unwrap();
        guard.join().unwrap();
        assert!(worker.0.lock().unwrap().warm.is_none());
    }

    fn job(worker: &super::Worker, pid: u32, id: &str) {
        worker.0.lock().unwrap().job = Some(super::WorkerJob {
            pid,
            request_id: Some(id.into()),
        });
    }

    #[test]
    fn stale_cancellation_cannot_signal_the_next_request() {
        let worker = super::Worker::default();
        job(&worker, 77, "request-B");
        let error =
            super::interrupt_with(&worker, Some("request-A"), |_| panic!("must not signal B"))
                .unwrap_err();
        let value: serde_json::Value = serde_json::from_str(&error).unwrap();
        assert_eq!(value["code"], "cancel_mismatch");
        assert_eq!(value["request_id"], "request-A");
        assert_eq!(value["operation"], "cancel");
        assert_eq!(
            worker
                .0
                .lock()
                .unwrap()
                .job
                .as_ref()
                .unwrap()
                .request_id
                .as_deref(),
            Some("request-B")
        );
    }

    #[test]
    fn refused_cancellation_retains_the_lock_and_allows_an_explicit_retry() {
        let worker = super::Worker::default();
        job(&worker, 77, "request-A");
        let error = super::interrupt_with(&worker, Some("request-A"), |_| false).unwrap_err();
        let value: serde_json::Value = serde_json::from_str(&error).unwrap();
        assert_eq!(value["code"], "worker_cancel");
        assert!(worker.0.lock().unwrap().job.is_some());
        let ack = super::interrupt_with(&worker, Some("request-A"), |pid| {
            assert_eq!(pid, 77);
            true
        })
        .unwrap();
        assert_eq!(ack["status"], "interrupt_requested");
        assert_eq!(ack["request_id"], "request-A");
        assert!(
            worker.0.lock().unwrap().job.is_some(),
            "a signal acknowledgement is not process completion"
        );
    }

    #[test]
    fn finished_cancellation_does_not_send_a_signal() {
        let worker = super::Worker::default();
        drop(super::RequestCompletion {
            worker: worker.clone(),
            request_id: Some("request-A".into()),
            armed: true,
        });
        let ack =
            super::interrupt_with(&worker, Some("request-A"), |_| panic!("no running process"))
                .unwrap();
        assert_eq!(ack["status"], "already_finished");
        assert_eq!(ack["request_id"], "request-A");
    }

    #[test]
    fn rejected_busy_request_does_not_poison_active_cancellation() {
        let worker = super::Worker::default();
        job(&worker, 77, "request-A");
        {
            let completion = super::RequestCompletion {
                worker: worker.clone(),
                request_id: Some("request-A".into()),
                armed: false,
            };
            let err = match super::prepare_request(
                &worker,
                &serde_json::json!({"operation":"analyze"}),
                Some("request-A"),
            ) {
                Err(error) => error,
                Ok(_) => panic!("busy worker must reject concurrent request"),
            };
            let value: serde_json::Value = serde_json::from_str(&err).unwrap();
            assert_eq!(value["code"], "worker_busy");
            drop(completion);
        }
        assert!(worker.0.lock().unwrap().completed.is_empty());
        let ack = super::interrupt_with(&worker, Some("request-A"), |pid| {
            assert_eq!(pid, 77);
            true
        })
        .unwrap();
        assert_eq!(ack["status"], "interrupt_requested");
    }

    #[test]
    fn cancellation_before_scheduling_prevents_a_process_from_starting() {
        let worker = super::Worker::default();
        let ack = super::interrupt_with(&worker, Some("request-queued"), |_| {
            panic!("no process exists yet")
        })
        .unwrap();
        assert_eq!(ack["status"], "cancellation_recorded");
        let preparation = super::prepare_request(
            &worker,
            &serde_json::json!({"operation":"analyze"}),
            Some("request-queued"),
        );
        let error = match preparation {
            Err(error) => error,
            Ok(_) => panic!("cancelled request must not spawn"),
        };
        let value: serde_json::Value = serde_json::from_str(&error).unwrap();
        assert_eq!(value["code"], "cancelled");
        assert!(worker.0.lock().unwrap().job.is_none());
        assert!(worker.0.lock().unwrap().pending_cancellations.is_empty());
    }

    #[test]
    fn close_prevents_correlated_and_legacy_queued_requests_from_starting() {
        let worker = super::Worker::default();
        super::close_worker(&worker).unwrap();
        for id in [Some("queued"), None] {
            let preparation =
                super::prepare_request(&worker, &serde_json::json!({"operation":"analyze"}), id);
            let error = match preparation {
                Err(error) => error,
                Ok(_) => panic!("closed window must not spawn"),
            };
            let value: serde_json::Value = serde_json::from_str(&error).unwrap();
            assert_eq!(value["code"], "service_closed");
        }
    }

    #[test]
    fn cancellation_intents_are_bounded_and_completion_rejects_replayed_ids() {
        let worker = super::Worker::default();
        for n in 0..64 {
            super::interrupt_with(&worker, Some(&format!("unknown-{n}")), |_| {
                panic!("no process")
            })
            .unwrap();
        }
        let error =
            super::interrupt_with(&worker, Some("overflow"), |_| panic!("no process")).unwrap_err();
        let value: serde_json::Value = serde_json::from_str(&error).unwrap();
        assert_eq!(value["code"], "worker_cancel");
        assert_eq!(worker.0.lock().unwrap().pending_cancellations.len(), 64);
        drop(super::RequestCompletion {
            worker: worker.clone(),
            request_id: Some("unknown-0".into()),
            armed: true,
        });
        assert_eq!(worker.0.lock().unwrap().pending_cancellations.len(), 63);
        assert!(super::prepare_request(
            &worker,
            &serde_json::json!({"operation":"analyze"}),
            Some("unknown-0")
        )
        .is_err());
    }

    #[test]
    fn request_frames_keep_metadata_outside_domain_payloads() {
        assert!(super::valid_request_id("request-A_123"));
        for id in ["", "bad id", "é", &"x".repeat(129)] {
            assert!(!super::valid_request_id(id));
        }
        let data = serde_json::json!({"path":"/fixture","operation":"analyze"});
        let input = super::python_request(&data, Some("request-A"));
        assert_eq!(input["payload"], data);
        assert_eq!(input["request_id"], "request-A");
        assert_eq!(input["protocol_version"], 1);
        assert!(input.get("operation").is_none());
        let wire_error: serde_json::Value = serde_json::from_str(&super::transport_error("Test", "worker_io", &input)).unwrap();
        assert_eq!(wire_error["operation"], "analyze");
        assert_eq!(super::python_request(&data, None), data);
        let frame = super::correlated_frame("request-A", "analyze", data.clone());
        assert_eq!(frame["data"], data);
        assert_eq!(frame["request_id"], "request-A");
        let error = super::correlated_error(
            "\"raw-secret-sentinel\"".into(),
            Some("request-A"),
            "analyze",
        );
        assert!(!error.contains("raw-secret-sentinel"));
        let value: serde_json::Value = serde_json::from_str(&error).unwrap();
        assert_eq!(value["protocol_version"], 1);
        assert_eq!(value["code"], "worker_io");
    }

    #[test]
    fn native_frame_reaches_real_python_and_persistent_request_origin() {
        struct Fixture(std::path::PathBuf);
        impl Drop for Fixture {
            fn drop(&mut self) { let _ = std::fs::remove_dir_all(&self.0); }
        }
        let unique = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos();
        let base = std::env::temp_dir().join(format!("acier-native-origin-{}-{unique}", std::process::id()));
        std::fs::create_dir(&base).unwrap();
        let fixture = Fixture(base);
        let python = std::env::var_os("ACIER_CORTEN_BASE_PYTHON").map(std::path::PathBuf::from)
            .unwrap_or_else(|| std::path::PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../.venv/bin/python"));
        let setup = "from pathlib import Path; import sys; from oxypanel import projects; base=Path(sys.argv[1]); source=base/'source.svg'; source.write_text('<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 100 200\"><path d=\"M0 0H100V200H0Z\"/></svg>'); projects.new_project(base/'project',source,{'panel_width_mm':100,'panel_height_mm':200}); projects.analyze_project(base/'project'); from oxypanel import review_journal; import json; (base/'context.json').write_text(json.dumps(review_journal.inspect(base/'project')))";
        let prepared = super::Command::new(&python).args(["-I", "-c", setup]).arg(&fixture.0).output().unwrap();
        assert!(prepared.status.success(), "Install the isolated worker before this integration test");
        let root = fixture.0.join("project");
        let project: serde_json::Value = serde_json::from_slice(&std::fs::read(root.join("project.json")).unwrap()).unwrap();
        let context: serde_json::Value = serde_json::from_slice(&std::fs::read(fixture.0.join("context.json")).unwrap()).unwrap();
        let mut settings = project["settings"].clone();
        settings["panel_width_mm"] = serde_json::json!(110);
        let payload = serde_json::json!({"operation":"configure", "path":root,
            "settings":settings,"mechanical":project["mechanical"],"raster":project["raster"],"expected_context":context["state_sha256"]});
        let frame = super::python_request(&payload, Some("native-real-origin"));
        let mut child = super::Command::new(&python).args(["-I","-u","-m","oxypanel.desktop_worker"])
            .stdin(super::Stdio::piped()).stdout(super::Stdio::piped()).stderr(super::Stdio::piped()).spawn().unwrap();
        let mut progress = Vec::new();
        let response = super::exchange(&mut child, &frame, |value| progress.push(value)).unwrap();
        assert_eq!(response["project"]["settings"]["panel_width_mm"], 110);
        assert!(progress.iter().any(|value| value["stage"] == "configure"));
        let mut matched = 0;
        for entry in std::fs::read_dir(root.join("review-journal/transactions")).unwrap() {
            let plan: serde_json::Value = serde_json::from_slice(&std::fs::read(entry.unwrap().path().join("manifest.json")).unwrap()).unwrap();
            if plan["origin"]["request_id"] == "native-real-origin" {
                assert_eq!(plan["request_id"], "native-real-origin");
                assert_eq!(plan["origin"]["operation"], "configure");
                assert_eq!(plan["origin"]["publication_index"], 1);
                matched += 1;
            }
        }
        assert_eq!(matched, 1);
        let saved = std::fs::read(root.join("project.json")).unwrap();
        let count = std::fs::read_dir(root.join("review-journal/events")).unwrap().count();
        let mut replay = super::Command::new(&python).args(["-I","-u","-m","oxypanel.desktop_worker"])
            .stdin(super::Stdio::piped()).stdout(super::Stdio::piped()).stderr(super::Stdio::piped()).spawn().unwrap();
        let repeated = super::exchange(&mut replay, &frame, |_| {}).unwrap();
        assert_eq!(repeated, response);
        assert_eq!(std::fs::read(root.join("project.json")).unwrap(), saved);
        assert_eq!(std::fs::read_dir(root.join("review-journal/events")).unwrap().count(), count);
        let state = super::Worker::default();
        state.0.lock().unwrap().completed.push_back("native-real-origin".into());
        assert!(super::prepare_request(&state, &payload, Some("native-real-origin")).is_ok());
        let creation = serde_json::json!({"operation":"new_project", "path":fixture.0.join("created"),
            "source":fixture.0.join("source.svg"), "settings":{"panel_width_mm":100,"panel_height_mm":200}});
        let frame = super::python_request(&creation, Some("native-real-creation"));
        let mut child = super::Command::new(&python).args(["-I","-u","-m","oxypanel.desktop_worker"])
            .stdin(super::Stdio::piped()).stdout(super::Stdio::piped()).stderr(super::Stdio::piped()).spawn().unwrap();
        let created = super::exchange(&mut child, &frame, |_| {}).unwrap();
        let created_root = fixture.0.join("created");
        let saved = std::fs::read(created_root.join("project.json")).unwrap();
        let count = std::fs::read_dir(created_root.join("review-journal/events")).unwrap().count();
        state.0.lock().unwrap().completed.push_back("native-real-creation".into());
        assert!(super::prepare_request(&state, &creation, Some("native-real-creation")).is_ok());
        let mut replay = super::Command::new(&python).args(["-I","-u","-m","oxypanel.desktop_worker"])
            .stdin(super::Stdio::piped()).stdout(super::Stdio::piped()).stderr(super::Stdio::piped()).spawn().unwrap();
        assert_eq!(super::exchange(&mut replay, &frame, |_| {}).unwrap(), created);
        assert_eq!(std::fs::read(created_root.join("project.json")).unwrap(), saved);
        assert_eq!(std::fs::read_dir(created_root.join("review-journal/events")).unwrap().count(), count);
        let data = fixture.0.join("data");
        let managed_payload = serde_json::json!({"operation":"create_motif_draft","motif":"preset-rounds"});
        let managed_frame = super::python_request(&managed_payload, Some("native-real-managed"));
        let invoke = |frame: &serde_json::Value| {
            let mut child = super::Command::new(&python).args(["-I","-u","-m","oxypanel.desktop_worker"])
                .env("XDG_DATA_HOME", &data).stdin(super::Stdio::piped()).stdout(super::Stdio::piped()).stderr(super::Stdio::piped()).spawn().unwrap();
            super::exchange(&mut child, frame, |_| {}).unwrap()
        };
        let managed = invoke(&managed_frame);
        let managed_root = std::path::PathBuf::from(managed["path"].as_str().unwrap());
        let source_saved = std::fs::read(managed_root.join("project.json")).unwrap();
        state.0.lock().unwrap().completed.push_back("native-real-managed".into());
        assert!(super::prepare_request(&state, &managed_payload, Some("native-real-managed")).is_ok());
        assert_eq!(invoke(&managed_frame), managed);
        let duplicate_payload = serde_json::json!({"operation":"duplicate_project","path":managed["path"],
            "expected_updated_utc":managed["project"]["updated_utc"],"expected_context":managed["journal_context_sha256"],"name":"Variante native"});
        let duplicate_frame = super::python_request(&duplicate_payload, Some("native-real-duplicate"));
        let duplicate = invoke(&duplicate_frame);
        assert_ne!(duplicate["path"], managed["path"]);
        assert_eq!(duplicate["project"]["name"], "Variante native");
        assert_eq!(std::fs::read(managed_root.join("project.json")).unwrap(), source_saved);
        assert_eq!(invoke(&duplicate_frame), duplicate);
        let receipt = std::fs::read_dir(fixture.0.join(".project-creations")).unwrap()
            .map(|entry| entry.unwrap().path()).find(|folder| {
                let value: serde_json::Value = serde_json::from_slice(&std::fs::read(folder.join("intent.json")).unwrap()).unwrap();
                value["destination"] == created_root.to_str().unwrap()
            }).unwrap();
        std::fs::remove_file(receipt.join("intent.json")).unwrap();
        let inspect = super::python_request(&serde_json::json!({"operation":"inspect_project_creation_repair","path":receipt}), Some("native-repair-inspect"));
        let offer = invoke(&inspect);
        let repair_payload = serde_json::json!({"operation":"resolve_project_creation_repair","path":receipt,
            "expected_repair_context":offer["repair"]["context_sha256"],"mode":"recover","project_copy":"published"});
        let repair_frame = super::python_request(&repair_payload,Some("native-repair-receipt"));
        let recovered = invoke(&repair_frame);
        assert_ne!(recovered["path"],created["path"]);
        assert_eq!(std::fs::read(created_root.join("project.json")).unwrap(),saved);
        state.0.lock().unwrap().completed.push_back("native-repair-receipt".into());
        assert!(super::prepare_request(&state,&repair_payload,Some("native-repair-receipt")).is_ok());
        assert_eq!(invoke(&repair_frame),recovered);
        // Backend decisions below are fixtures in a disposable recovered copy;
        // this is never a UI approval or a decision about a user's project.
        let analysed = invoke(&super::python_request(&serde_json::json!({"operation":"analyze",
            "path":recovered["path"],"expected_context":recovered["journal_context_sha256"]}),Some("native-review-analysis")));
        let offer = invoke(&super::python_request(&serde_json::json!({"operation":"inspect_cutting_review",
            "path":analysed["path"]}),Some("native-review-inspect")));
        let review = &offer["review"];
        assert_eq!(review["can_accept"],false);
        let examined = invoke(&super::python_request(&serde_json::json!({"operation":"examine_cutting_item",
            "path":analysed["path"],"expected_context":analysed["journal_context_sha256"],
            "review_context_sha256":review["context"]["context_sha256"],"review_epoch":review["epoch"],
            "journal_id":review["journal_id"],"item_id":review["items"][0]["id"],"examined":true}),Some("native-review-examined")));
        assert_eq!(examined["cutting_review"]["can_accept"],false);
        let identity_payload = serde_json::json!({"operation":"update_review_people","path":examined["path"],
            "expected_context":examined["journal_context_sha256"],
            "expected_identity_sha256":examined["review_people"]["etag"],
            "change":{"action":"create","name":"Auteur de recette native"}});
        let identity_frame = super::python_request(&identity_payload,Some("native-declared-person"));
        let examined = invoke(&identity_frame);
        assert_eq!(invoke(&identity_frame),examined);
        assert_eq!(examined["review_people"]["value"]["people"].as_array().unwrap().len(),1);
        assert_eq!(examined["cutting_review"]["can_accept"],true);
        let accept_payload = serde_json::json!({"operation":"accept_cutting_review","path":examined["path"],
            "expected_context":examined["journal_context_sha256"],
            "expected_identity_sha256":examined["review_people"]["etag"],
            "review_context_sha256":review["context"]["context_sha256"],"review_epoch":review["epoch"],
            "journal_id":review["journal_id"]});
        let accept_frame = super::python_request(&accept_payload,Some("native-review-api-fixture"));
        let accepted = invoke(&accept_frame);
        assert_eq!(accepted["cutting_review"]["status"],"accepted");
        assert_eq!(accepted["cutting_review"]["authorizes_export"],false);
        assert_eq!(accepted["cutting_review"]["author"]["declared_name"],"Auteur de recette native");
        assert_eq!(invoke(&accept_frame),accepted);
        let prepare_frozen = r#"import sys
from oxypanel import projects,dossier_inputs,dossier_choices,workshop_profile,dossier_review
root=sys.argv[1]
_,project=projects.load(root)
inputs=dossier_inputs.describe(root)
inputs['inputs']['quantities']={'panel_count':project['settings']['panels'],'values':[1]*project['settings']['panels'],'unit':'piece'}
dossier_inputs.save(root,inputs['etag'],inputs['inputs'])
choices=dossier_choices.describe(projects.load(root)[1])
dossier_choices.save(root,choices['etag'],choices['choices'])
profile=workshop_profile.load(root)
profile['profile']['name']='Atelier de recette native'
profile['profile']['rules']['material'].update(value='S355 déclarée',source='Fixture native',date='2026-10-12')
workshop_profile.save(root,profile['etag'],profile['profile'])
review=dossier_review.describe(root)
fields=(review['context']['context_sha256'],review['epoch'],review['journal_id'])
for item in review['items']:
    if item['requires_examination']:dossier_review.examine(root,*fields,item['id'],True)
dossier_review.accept(root,*fields)
"#;
        let prepared = super::Command::new(&python).args(["-I","-c",prepare_frozen])
            .arg(accepted["path"].as_str().unwrap()).output().unwrap();
        assert!(prepared.status.success(),"{}",String::from_utf8_lossy(&prepared.stderr));
        let snapshot=invoke(&super::python_request(&serde_json::json!({"operation":"open_project","path":accepted["path"]}),Some("native-freeze-current")));
        let preparation=invoke(&super::python_request(&serde_json::json!({"operation":"inspect_workshop_preparation","path":accepted["path"]}),Some("native-freeze-offer")));
        assert_eq!(preparation["state"],"ready");
        let freeze_frame=super::python_request(&serde_json::json!({"operation":"freeze_workshop_pieces","path":accepted["path"],
            "expected_context":snapshot["journal_context_sha256"],"expected_revision":preparation["revision"],
            "expected_approval_sha256":preparation["approval_sha256"]}),Some("native-freeze-pieces"));
        let frozen=invoke(&freeze_frame);
        assert_eq!(invoke(&freeze_frame),frozen);
        assert_eq!(frozen["project"]["frozen_pieces"].as_array().unwrap().len(),1);
        assert_eq!(frozen["dossier_review"]["status"],"accepted");
        let directory=std::path::Path::new(frozen["path"].as_str().unwrap()).join(frozen["project"]["frozen_pieces"][0]["directory"].as_str().unwrap());
        let inspected=invoke(&super::python_request(&serde_json::json!({"operation":"inspect_frozen_pieces","directory":directory}),Some("native-inspect-frozen")));
        assert_eq!(inspected["purpose"],"preindustrial_validated_by_user");
        assert_eq!(inspected["authorizes_export"],false);
        let plan_path=fixture.0.join("native-plan.pdf");
        let plan=invoke(&super::python_request(&serde_json::json!({"operation":"export_frozen_plan","directory":directory,
            "expected_manifest_sha256":inspected["manifest_sha256"],"destination":plan_path}),Some("native-export-plan")));
        assert_eq!(plan["pages"],1);
        assert_eq!(plan["views_per_panel"],2);
        assert_eq!(plan["unit"],"mm");
        assert!(std::fs::read(&plan_path).unwrap().starts_with(b"%PDF-"));
        let package_path=fixture.0.join("native-workshop.zip");
        let package=invoke(&super::python_request(&serde_json::json!({"operation":"export_frozen_package","directory":directory,
            "expected_manifest_sha256":inspected["manifest_sha256"],"destination":package_path}),Some("native-export-package")));
        let moved=fixture.0.join("moved-workshop.zip");
        std::fs::rename(&package_path,&moved).unwrap();
        let package_inspection=invoke(&super::python_request(&serde_json::json!({"operation":"inspect_workshop_package",
            "file":moved,"expected_archive_sha256":package["sha256"]}),Some("native-inspect-package")));
        assert_eq!(package_inspection["archive_verified"],true);
        assert_eq!(package_inspection["panels"],1);
        assert_eq!(package_inspection["authorizes_export"],false);
        assert_eq!(package_inspection["frozen_manifest_sha256"],inspected["manifest_sha256"]);
        let prepared_export=invoke(&super::python_request(&serde_json::json!({"operation":"prepare_workshop_export","path":frozen["path"],
            "expected_context":frozen["journal_context_sha256"],"frozen_id":frozen["project"]["frozen_pieces"][0]["id"],
            "expected_manifest_sha256":inspected["manifest_sha256"]}),Some("native-prepare-workshop-export")));
        let export_row=&prepared_export["workshop_exports"]["entries"][0];
        assert_eq!(export_row["current"],true);
        let published_path=fixture.0.join("journalled-workshop.zip");
        let publication_frame=super::python_request(&serde_json::json!({"operation":"publish_workshop_export","path":frozen["path"],
            "expected_context":prepared_export["journal_context_sha256"],"export_id":export_row["id"],
            "expected_record_sha256":export_row["record_sha256"],"destination":published_path}),Some("native-publish-workshop-export"));
        let published_export=invoke(&publication_frame);
        assert_eq!(published_export["workshop_exports"]["entries"][0]["state"],"published");
        assert_eq!(invoke(&publication_frame),published_export);
        let delivered_row=&published_export["workshop_exports"]["entries"][0];
        let summary=invoke(&super::python_request(&serde_json::json!({"operation":"workshop_delivery_summary","path":frozen["path"],
            "export_id":delivered_row["id"],"expected_archive_sha256":delivered_row["archive_sha256"]}),Some("native-delivery-summary")));
        assert_eq!(summary["received"],"not_confirmed");
        assert_eq!(published_export["workshop_delivery"]["entries"][0]["state"],"prepared");
        let declared=invoke(&super::python_request(&serde_json::json!({"operation":"declare_workshop_sent","path":frozen["path"],
            "expected_context":published_export["journal_context_sha256"],"export_id":delivered_row["id"],
            "expected_record_sha256":delivered_row["record_sha256"],"expected_archive_sha256":delivered_row["archive_sha256"],
            "recipient":"Atelier de recette","channel":"email"}),Some("native-declare-delivery")));
        assert_eq!(declared["workshop_delivery"]["entries"][0]["state"],"sent_declared");
        assert_eq!(declared["workshop_delivery"]["entries"][0]["accepted"],"not_confirmed");
        assert_eq!(std::fs::read(created_root.join("project.json")).unwrap(),saved);
    }

    #[cfg(unix)]
    #[test]
    fn process_lease_reaps_the_child_before_releasing_the_slot() {
        let worker = super::Worker::default();
        let child = super::Command::new("sleep").arg("30").spawn().unwrap();
        let pid = child.id();
        job(&worker, pid, "request-A");
        let running = worker.0.lock().unwrap().job.as_ref().unwrap().clone();
        drop(super::ActiveChild {
            child,
            worker: worker.clone(),
            job: running,
        });
        assert!(worker.0.lock().unwrap().job.is_none());
        assert!(!super::Command::new("kill")
            .args(["-0", &pid.to_string()])
            .stdout(super::Stdio::null())
            .stderr(super::Stdio::null())
            .status()
            .unwrap()
            .success());
    }

    #[cfg(unix)]
    #[test]
    fn real_sigint_is_acknowledged_then_the_worker_failure_is_reaped() {
        let worker = super::Worker::default();
        let script = "import sys,json,signal,time\ndef stop(*args):\n print(json.dumps({'event':'error','data':{'message':'Opération annulée','code':'cancelled','operation':'analyze'}}),flush=True)\n sys.exit(130)\nsignal.signal(signal.SIGINT,stop)\nsys.stdin.readline()\nprint(json.dumps({'event':'progress','data':{'stage':'analyze','message':'ready'}}),flush=True)\ntime.sleep(30)";
        let child = super::Command::new("python3")
            .args(["-u", "-c", script])
            .stdin(super::Stdio::piped())
            .stdout(super::Stdio::piped())
            .stderr(super::Stdio::piped())
            .spawn()
            .unwrap();
        job(&worker, child.id(), "request-real");
        let running = worker.0.lock().unwrap().job.as_ref().unwrap().clone();
        let worker_for_thread = worker.clone();
        let (send, receive) = std::sync::mpsc::channel();
        let thread = std::thread::spawn(move || {
            let mut process = super::ActiveChild {
                child,
                worker: worker_for_thread,
                job: running,
            };
            super::exchange(
                &mut process.child,
                &serde_json::json!({"operation":"analyze"}),
                |event| {
                    send.send(event).unwrap();
                },
            )
        });
        receive
            .recv_timeout(std::time::Duration::from_secs(3))
            .unwrap();
        let ack = super::interrupt(&worker, Some("request-real")).unwrap();
        assert_eq!(ack["status"], "interrupt_requested");
        let error = thread.join().unwrap().unwrap_err();
        let value: serde_json::Value = serde_json::from_str(&error).unwrap();
        assert_eq!(value["code"], "cancelled");
        assert!(worker.0.lock().unwrap().job.is_none());
    }

    #[test]
    fn error_envelope_preserves_code_and_operation() {
        let text = super::worker_error(
            &serde_json::json!({"message":"Version future", "code":"future_schema", "operation":"open_project"}),
        );
        let value: serde_json::Value = serde_json::from_str(&text).unwrap();
        assert_eq!(value["kind"], "worker_error");
        assert_eq!(value["code"], "future_schema");
        assert_eq!(value["operation"], "open_project");
        assert_eq!(value["message"], "Version future");
    }
    #[test]
    fn failure_trace_keeps_the_worker_message() {
        let line = super::worker_trace(
            "propose_correction",
            false,
            "La proposition ne change pas le motif",
        );
        assert_eq!(
            line,
            "Worker propose_correction: failed: La proposition ne change pas le motif"
        );
        assert!(super::worker_trace("open_project", true, "").ends_with("completed"));
    }

    #[test]
    fn stderr_drain_reads_everything_and_keeps_the_tail() {
        let text = super::drain_bounded(&b"abcdefghijklmnopqrstuvwxyz"[..], 4);
        assert_eq!(text, "wxyz");
        let mut child = super::Command::new("python3")
            .args([
                "-c",
                "import sys; sys.stderr.write('x'*200000); sys.stdout.write('ok\\n')",
            ])
            .stdout(super::Stdio::piped())
            .stderr(super::Stdio::piped())
            .spawn()
            .unwrap();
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
        let missing = super::resolve_worker(Some(std::ffi::OsStr::new("/absent/python")), &binary)
            .unwrap_err();
        assert!(missing.contains("introuvable"));
        assert!(missing.contains(".venv"));
        let elsewhere =
            std::env::temp_dir().join(format!("acier-worker-bare-{}", std::process::id()));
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
        let mut child = super::Command::new("sleep")
            .arg("30")
            .stdin(super::Stdio::null())
            .spawn()
            .unwrap();
        let pid = child.id();
        super::reap(&mut child);
        let probe = super::Command::new("kill")
            .args(["-0", &pid.to_string()])
            .stdout(super::Stdio::null())
            .stderr(super::Stdio::null())
            .status()
            .unwrap();
        assert!(!probe.success());
    }

    fn scripted_exchange(script: &str) -> Result<serde_json::Value, String> {
        let mut child = super::Command::new("python3")
            .args(["-c", script])
            .stdin(super::Stdio::piped())
            .stdout(super::Stdio::piped())
            .stderr(super::Stdio::piped())
            .spawn()
            .unwrap();
        super::exchange(
            &mut child,
            &serde_json::json!({"operation":"analyze"}),
            |_| {},
        )
    }

    #[test]
    fn raw_crash_output_is_not_a_public_error() {
        let error = scripted_exchange(
            "import sys; sys.stdin.readline(); sys.stderr.write('secret-sentinel'); sys.exit(3)",
        )
        .unwrap_err();
        let data: serde_json::Value = serde_json::from_str(&error).unwrap();
        assert_eq!(data["code"], "worker_terminated");
        assert_eq!(data["operation"], "analyze");
        assert!(!error.contains("secret-sentinel"));
    }

    #[cfg(unix)]
    #[test]
    fn sigkill_without_json_is_reported_by_the_parent() {
        let error = scripted_exchange(
            "import sys, os, signal; sys.stdin.readline(); os.kill(os.getpid(), signal.SIGKILL)",
        )
        .unwrap_err();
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
        let mut child = super::Command::new("sleep")
            .arg("30")
            .stdin(super::Stdio::null())
            .spawn()
            .unwrap();
        let error = super::exchange(
            &mut child,
            &serde_json::json!({"operation":"analyze"}),
            |_| {},
        )
        .unwrap_err();
        let data: serde_json::Value = serde_json::from_str(&error).unwrap();
        assert_eq!(data["code"], "worker_io");
        assert!(child.try_wait().unwrap().is_some());
    }

    #[test]
    fn external_url_allows_only_safe_https_urls() {
        assert!(super::valid_external_url("https://www.oxymax.fr/decoupe-laser/"));
        assert!(super::valid_external_url("https://example.com:8443/path?a=1#section"));
        for bad in [
            "",
            "http://www.oxymax.fr/",
            "file:///etc/passwd",
            "javascript:alert(1)",
            "https://localhost/test",
            "https://.example.com/",
            "https://example.com/with space",
            "https://example.com/with\nnewline",
            &format!("https://example.com/{}", "a".repeat(2050)),
        ] {
            assert!(!super::valid_external_url(bad), "should reject {bad}");
        }
    }
}
