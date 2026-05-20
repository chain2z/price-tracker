use std::process::Command;
#[cfg(target_os = "windows")]
use std::{thread, time::Duration};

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

fn main() {
    tauri::Builder::default()
        .invoke_handler(tauri::generate_handler![open_urls_in_browser_window])
        .run(tauri::generate_context!())
        .expect("error while running Price Tracker");
}
