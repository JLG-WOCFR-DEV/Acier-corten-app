#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]
use acier_worker::{
    cache_clipboard_png, close_worker, guard_warm, interrupt, interrupted_error, prewarm, python, run_request,
    spawn_worker, write_debug_log, Worker, WARM_CHECK_EVERY, WARM_REFRESH_AGE,
};
use tauri::{Emitter, Manager};

// The interactive calculation runs on its own worker, so the workbench stays usable meanwhile.
#[derive(Default)]
struct CalculationWorker(Worker);

// This command stays available even when Python cannot start. current_exe
// identifies this process, not the release selected for the next launch.
#[tauri::command]
fn runtime_identity() -> serde_json::Value {
    serde_json::json!({"version": env!("CARGO_PKG_VERSION"),
        "executable": std::env::current_exe().ok().map(|path| path.to_string_lossy().into_owned())})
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
    let operation = payload["operation"].as_str().unwrap_or("unknown").to_owned();
    let id_for_join = request_id.clone();
    let channel = if is_calculation { "calculation-progress" } else { "worker-progress" };
    tauri::async_runtime::spawn_blocking(move || {
        run_request(&worker, &payload, request_id.as_deref(), !is_calculation, |event| {
            let _ = app.emit(channel, event);
        })
    })
    .await
    .map_err(|_| interrupted_error(id_for_join.as_deref(), &operation))?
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

#[tauri::command]
fn open_report(path: String) -> Result<(), String> {
    acier_worker::open_report(&path)
}

#[tauri::command]
fn open_external_url(url: String) -> Result<(), String> {
    acier_worker::open_external_url(&url)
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
