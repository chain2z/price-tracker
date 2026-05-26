use std::net::{TcpListener, TcpStream};
use std::path::PathBuf;
use std::process::{Child, Command, Stdio};
use std::sync::Mutex;
use std::thread;
use std::time::{Duration, Instant};

use once_cell::sync::OnceCell;
use tauri::path::BaseDirectory;
use tauri::{AppHandle, Manager, RunEvent, WindowEvent};

#[cfg(target_os = "windows")]
use std::os::windows::process::CommandExt;
#[cfg(target_os = "windows")]
const CREATE_NO_WINDOW: u32 = 0x0800_0000;

// ---------- backend sidecar ----------------------------------------------

static BACKEND_URL: OnceCell<String> = OnceCell::new();
static BACKEND_CHILD: OnceCell<Mutex<Option<Child>>> = OnceCell::new();

fn resolve_backend_exe(app: &AppHandle) -> Result<PathBuf, String> {
    let resolved = app
        .path()
        .resolve(
            "binaries/price-tracker-backend/price-tracker-backend.exe",
            BaseDirectory::Resource,
        )
        .map_err(|e| format!("could not resolve backend exe: {e}"))?;
    if resolved.exists() {
        return Ok(resolved);
    }
    Err(format!(
        "backend exe not found at {} — did `scripts/build-backend.ps1` run?",
        resolved.display()
    ))
}

fn data_dir(app: &AppHandle) -> Result<PathBuf, String> {
    let dir = app
        .path()
        .app_data_dir()
        .map_err(|e| format!("no app data dir: {e}"))?;
    std::fs::create_dir_all(&dir).map_err(|e| format!("create data dir: {e}"))?;
    Ok(dir)
}

fn pick_free_port() -> Result<u16, String> {
    // Bind to :0 to let the OS hand us a free port, then drop the listener so
    // the sidecar can bind to it. Tiny race window — fine for a desktop app.
    let listener = TcpListener::bind("127.0.0.1:0")
        .map_err(|e| format!("could not bind a free port: {e}"))?;
    let port = listener
        .local_addr()
        .map_err(|e| format!("could not read picked port: {e}"))?
        .port();
    drop(listener);
    Ok(port)
}

fn wait_for_listener(port: u16, timeout: Duration) -> Result<(), String> {
    let deadline = Instant::now() + timeout;
    while Instant::now() < deadline {
        if TcpStream::connect(("127.0.0.1", port)).is_ok() {
            return Ok(());
        }
        thread::sleep(Duration::from_millis(100));
    }
    Err(format!(
        "backend did not start listening on port {port} within {:?}",
        timeout
    ))
}

fn spawn_backend(app: &AppHandle) -> Result<(), String> {
    let exe = resolve_backend_exe(app)?;
    let data = data_dir(app)?;
    let port = pick_free_port()?;

    let mut command = Command::new(&exe);
    command
        .env("PRICE_TRACKER_DATA_DIR", &data)
        .env("PRICE_TRACKER_SIDECAR", "1")
        .env("PRICE_TRACKER_PORT", port.to_string())
        // Backend is built as a windowed exe — sys.stdout is None inside it,
        // so we can't usefully pipe stdio. Discard to avoid back-pressure.
        .stdout(Stdio::null())
        .stderr(Stdio::null());

    #[cfg(target_os = "windows")]
    command.creation_flags(CREATE_NO_WINDOW);

    let child = command
        .spawn()
        .map_err(|e| format!("failed to launch backend: {e}"))?;

    // Block setup until the backend is actually listening — otherwise the
    // webview can race ahead and hit ECONNREFUSED on its first API call.
    wait_for_listener(port, Duration::from_secs(30))?;

    BACKEND_URL
        .set(format!("http://127.0.0.1:{port}"))
        .map_err(|_| "backend url already set".to_string())?;
    BACKEND_CHILD
        .set(Mutex::new(Some(child)))
        .map_err(|_| "backend child already tracked".to_string())?;
    Ok(())
}

fn shutdown_backend() {
    if let Some(cell) = BACKEND_CHILD.get() {
        if let Ok(mut guard) = cell.lock() {
            if let Some(mut child) = guard.take() {
                let _ = child.kill();
                let _ = child.wait();
            }
        }
    }
}

#[tauri::command]
fn backend_url() -> Result<String, String> {
    BACKEND_URL
        .get()
        .cloned()
        .ok_or_else(|| "backend not ready".to_string())
}

// ---------- existing: open URLs in default browser ------------------------

fn supported_url(url: &str) -> bool {
    url.starts_with("http://") || url.starts_with("https://")
}

#[cfg(target_os = "windows")]
fn extract_exe_path(command: &str) -> Option<String> {
    let trimmed = command.trim();
    if let Some(rest) = trimmed.strip_prefix('"') {
        let end = rest.find('"')?;
        return Some(rest[..end].to_string());
    }
    let lower = trimmed.to_ascii_lowercase();
    let end = lower.find(".exe")?;
    Some(trimmed[..end + 4].trim().to_string())
}

#[cfg(target_os = "windows")]
fn default_browser_exe() -> Option<String> {
    let user_choice = Command::new("reg")
        .args([
            "query",
            r"HKCU\Software\Microsoft\Windows\Shell\Associations\UrlAssociations\https\UserChoice",
            "/v",
            "ProgId",
        ])
        .output()
        .ok()?;
    let user_choice_text = String::from_utf8_lossy(&user_choice.stdout);
    let prog_id = user_choice_text
        .lines()
        .find(|line| line.contains("ProgId"))
        .and_then(|line| line.split_whitespace().last())?;
    let command_key = format!(r"HKCR\{}\shell\open\command", prog_id);
    let open_command = Command::new("reg")
        .arg("query")
        .arg(&command_key)
        .arg("/ve")
        .output()
        .ok()?;
    let open_command_text = String::from_utf8_lossy(&open_command.stdout);
    open_command_text
        .lines()
        .find(|line| line.contains("REG_SZ"))
        .and_then(|line| line.split_once("REG_SZ").map(|(_, value)| value))
        .and_then(extract_exe_path)
}

#[cfg(target_os = "windows")]
fn is_firefox(browser: &str) -> bool {
    browser.to_ascii_lowercase().contains("firefox")
}

#[cfg(target_os = "windows")]
fn open_urls_in_new_window(urls: &[String]) -> Result<(), String> {
    if let Some(browser) = default_browser_exe() {
        if let Some((first_url, tab_urls)) = urls.split_first() {
            Command::new(&browser)
                .arg("--new-window")
                .arg(first_url)
                .spawn()
                .map_err(|error| error.to_string())?;
            thread::sleep(Duration::from_millis(700));

            for url in tab_urls {
                let mut command = Command::new(&browser);
                if is_firefox(&browser) {
                    command.arg("-new-tab");
                }
                command.arg(url).spawn().map_err(|error| error.to_string())?;
                thread::sleep(Duration::from_millis(80));
            }
            return Ok(());
        }
    }

    for url in urls {
        Command::new("rundll32")
            .arg("url.dll,FileProtocolHandler")
            .arg(url)
            .spawn()
            .map_err(|error| error.to_string())?;
    }
    Ok(())
}

#[cfg(not(target_os = "windows"))]
fn open_urls_in_new_window(urls: &[String]) -> Result<(), String> {
    for url in urls {
        Command::new("open")
            .arg(url)
            .spawn()
            .or_else(|_| Command::new("xdg-open").arg(url).spawn())
            .map_err(|error| error.to_string())?;
    }
    Ok(())
}

#[tauri::command]
fn open_urls_in_browser_window(urls: Vec<String>) -> Result<(), String> {
    let mut unique: Vec<String> = Vec::new();
    for url in urls {
        if supported_url(&url) && !unique.contains(&url) {
            unique.push(url);
        }
    }
    if unique.is_empty() {
        return Ok(());
    }
    open_urls_in_new_window(&unique)
}

// ---------- entry --------------------------------------------------------

fn main() {
    let context = tauri::generate_context!();
    let app = tauri::Builder::default()
        .plugin(tauri_plugin_opener::init())
        .invoke_handler(tauri::generate_handler![
            open_urls_in_browser_window,
            backend_url
        ])
        .setup(|app| {
            let handle = app.handle().clone();
            if let Err(e) = spawn_backend(&handle) {
                eprintln!("[price-tracker] backend failed to start: {e}");
            }
            Ok(())
        })
        .build(context)
        .expect("error while building Price Tracker");

    app.run(|_app_handle, event| match event {
        RunEvent::WindowEvent {
            event: WindowEvent::Destroyed,
            ..
        } => shutdown_backend(),
        RunEvent::Exit => shutdown_backend(),
        _ => {}
    });
}
