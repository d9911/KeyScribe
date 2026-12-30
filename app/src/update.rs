//! Updates from GitHub Releases. The network is used only after a press on the button:
//! one request for the latest version, then the installer and its checksum.
use serde_json::Value;
use sha2::{Digest, Sha256};
use std::{
    fs,
    io::{Read, Write},
    path::{Path, PathBuf},
    process::Command,
    sync::mpsc::{self, Receiver, Sender},
    thread,
    time::Duration,
};

const LATEST: &str = "https://api.github.com/repos/d9911/KeyScribe/releases/latest";
const DOWNLOADS: &str = "https://github.com/d9911/KeyScribe/releases/download/";
const CHECKSUMS: &str = "SHA256SUMS.txt";
const MAX_INSTALLER_BYTES: u64 = 200 * 1024 * 1024;

#[derive(Clone, Debug, PartialEq, Eq)]
pub(crate) struct Release {
    pub(crate) version: String,
    file: String,
    installer_url: String,
    checksums_url: String,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub(crate) enum State {
    Idle,
    Checking,
    Current,
    Available(Release),
    Downloading(u8),
    Ready(PathBuf),
    Failed(String),
}

pub(crate) struct Updater {
    pub(crate) state: State,
    receiver: Option<Receiver<State>>,
}

impl Default for Updater {
    fn default() -> Self {
        Self {
            state: State::Idle,
            receiver: None,
        }
    }
}

impl Updater {
    pub(crate) fn busy(&self) -> bool {
        self.receiver.is_some()
    }

    pub(crate) fn poll(&mut self) {
        let Some(receiver) = &self.receiver else {
            return;
        };
        loop {
            match receiver.try_recv() {
                Ok(state) => self.state = state,
                Err(mpsc::TryRecvError::Empty) => return,
                Err(mpsc::TryRecvError::Disconnected) => {
                    self.receiver = None;
                    return;
                }
            }
        }
    }

    pub(crate) fn check(&mut self) {
        self.run(State::Checking, |_| {
            Ok(match latest(LATEST, env!("CARGO_PKG_VERSION"))? {
                Some(release) => State::Available(release),
                None => State::Current,
            })
        });
    }

    pub(crate) fn download(&mut self, release: Release) {
        self.run(State::Downloading(0), move |sender| {
            download(&release, &downloads_folder(), |percent| {
                let _ = sender.send(State::Downloading(percent));
            })
            .map(State::Ready)
        });
    }

    fn run(
        &mut self,
        initial: State,
        work: impl FnOnce(&Sender<State>) -> Result<State, String> + Send + 'static,
    ) {
        if self.busy() {
            return;
        }
        self.state = initial;
        let (sender, receiver) = mpsc::channel();
        self.receiver = Some(receiver);
        thread::spawn(move || {
            let result = work(&sender).unwrap_or_else(State::Failed);
            let _ = sender.send(result);
        });
    }
}

/// Start the downloaded installer; the caller then closes the application.
pub(crate) fn open_installer(path: &Path) -> Result<(), String> {
    let mut command = if cfg!(target_os = "macos") {
        let mut command = Command::new("/usr/bin/open");
        command.arg(path);
        command
    } else if cfg!(target_os = "windows") {
        Command::new(path)
    } else {
        let mut command = Command::new("xdg-open");
        command.arg(linux_target(path));
        command
    };
    command.spawn().map(|_| ()).map_err(|error| {
        format!(
            "Не удалось открыть установщик: {error}. Файл: {}",
            path.display()
        )
    })
}

/// The system installs DEB and RPM itself. For other files the folder with the download opens.
fn linux_target(path: &Path) -> &Path {
    let installable = path
        .extension()
        .is_some_and(|extension| extension == "deb" || extension == "rpm");
    if installable {
        path
    } else {
        path.parent().unwrap_or(path)
    }
}

fn agent() -> ureq::Agent {
    use ureq::tls::{RootCerts, TlsConfig};
    ureq::Agent::config_builder()
        .timeout_connect(Some(Duration::from_secs(15)))
        .timeout_recv_response(Some(Duration::from_secs(30)))
        .user_agent(concat!("Keyscribe/", env!("CARGO_PKG_VERSION")))
        .tls_config(
            TlsConfig::builder()
                .root_certs(RootCerts::PlatformVerifier)
                .build(),
        )
        .build()
        .into()
}

fn network(error: ureq::Error) -> String {
    match error {
        ureq::Error::StatusCode(404) => "Опубликованных выпусков пока нет.".into(),
        ureq::Error::StatusCode(403 | 429) => {
            "GitHub временно ограничил запросы. Попробуй через час.".into()
        }
        other => format!("Нет связи с GitHub: {other}"),
    }
}

fn latest(url: &str, current: &str) -> Result<Option<Release>, String> {
    let text = agent()
        .get(url)
        .header("Accept", "application/vnd.github+json")
        .call()
        .map_err(network)?
        .body_mut()
        .read_to_string()
        .map_err(network)?;
    let release = serde_json::from_str(&text).map_err(|_| "Непонятный ответ GitHub.")?;
    pick(&release, current, &installer_suffix(), DOWNLOADS)
}

fn installer_suffix() -> String {
    if cfg!(target_os = "windows") {
        "-windows-x86_64-setup.exe".into()
    } else if cfg!(target_os = "macos") {
        "-macos-universal.dmg".into()
    } else {
        linux_suffix(&package_kind(), std::env::consts::ARCH)
    }
}

/// tools/linux.py puts this file next to the application in every Linux package.
fn package_kind() -> String {
    std::env::current_exe()
        .ok()
        .and_then(|path| fs::read_to_string(path.with_file_name("package-kind")).ok())
        .unwrap_or_default()
}

fn linux_suffix(kind: &str, processor: &str) -> String {
    let extension = match kind.trim() {
        "rpm" => "rpm",
        "arch" => "pkg.tar.zst",
        "appimage" => "AppImage",
        "archive" => "tar.gz",
        _ if processor == "aarch64" => return "_arm64.deb".into(),
        _ => return "_amd64.deb".into(),
    };
    format!("-linux-{processor}.{extension}")
}

fn version(text: &str) -> Option<[u64; 3]> {
    let mut parts = text.trim_start_matches('v').split('.');
    let mut next = || parts.next()?.parse().ok();
    let version = [next()?, next()?, next()?];
    parts.next().is_none().then_some(version)
}

/// Choose the installer of this system; `None` means that the installed version is current.
fn pick(
    release: &Value,
    current: &str,
    suffix: &str,
    source: &str,
) -> Result<Option<Release>, String> {
    let tag = release["tag_name"].as_str().unwrap_or_default();
    let published = version(tag).ok_or("У последнего выпуска непонятный номер версии.")?;
    if Some(published) <= version(current) {
        return Ok(None);
    }
    let asset = |matches: &dyn Fn(&str) -> bool| {
        release["assets"].as_array()?.iter().find_map(|asset| {
            let name = asset["name"].as_str()?;
            let url = asset["browser_download_url"].as_str()?;
            (matches(name) && !name.contains(['/', '\\']) && url.starts_with(source))
                .then(|| (name.to_owned(), url.to_owned()))
        })
    };
    let (file, installer_url) = asset(&|name| name.ends_with(suffix))
        .ok_or("В новом выпуске нет установщика для этой системы.")?;
    let (_, checksums_url) =
        asset(&|name| name == CHECKSUMS).ok_or("В новом выпуске нет контрольных сумм.")?;
    Ok(Some(Release {
        version: tag.trim_start_matches('v').to_owned(),
        file,
        installer_url,
        checksums_url,
    }))
}

fn expected_checksum<'a>(checksums: &'a str, file: &str) -> Option<&'a str> {
    checksums.lines().find_map(|line| {
        let (checksum, name) = line.split_once(char::is_whitespace)?;
        (name.trim_start().trim_start_matches('*') == file && checksum.len() == 64)
            .then_some(checksum)
    })
}

/// The file gets its final name only after the checksum has matched.
fn download(
    release: &Release,
    folder: &Path,
    mut progress: impl FnMut(u8),
) -> Result<PathBuf, String> {
    let disk = |error: std::io::Error| format!("Не удалось сохранить обновление: {error}");
    let agent = agent();
    let checksums = agent
        .get(&release.checksums_url)
        .call()
        .map_err(network)?
        .body_mut()
        .read_to_string()
        .map_err(network)?;
    let expected = expected_checksum(&checksums, &release.file)
        .ok_or("В списке контрольных сумм нет нужного файла.")?;

    let mut response = agent.get(&release.installer_url).call().map_err(network)?;
    let total = response.body().content_length().unwrap_or(0);
    if total > MAX_INSTALLER_BYTES {
        return Err("Файл обновления слишком большой.".into());
    }
    let partial = folder.join(format!("{}.part", release.file));
    let mut output = fs::File::create(&partial).map_err(disk)?;
    let mut reader = response.body_mut().as_reader().take(MAX_INSTALLER_BYTES);
    let mut hasher = Sha256::new();
    let mut buffer = vec![0; 64 * 1024];
    let (mut received, mut shown) = (0_u64, 0);
    let result = loop {
        let count = match reader.read(&mut buffer) {
            Ok(0) => break Ok(()),
            Ok(count) => count,
            Err(error) => break Err(format!("Загрузка прервалась: {error}")),
        };
        hasher.update(&buffer[..count]);
        if let Err(error) = output.write_all(&buffer[..count]) {
            break Err(disk(error));
        }
        received += count as u64;
        let percent = (received * 100).checked_div(total).unwrap_or(0).min(100) as u8;
        if percent != shown {
            shown = percent;
            progress(percent);
        }
    };
    drop(output);
    let actual: String = hasher
        .finalize()
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect();
    let result = result.and_then(|()| {
        if actual.eq_ignore_ascii_case(expected) {
            let path = folder.join(&release.file);
            #[cfg(unix)]
            if release.file.ends_with(".AppImage") {
                use std::os::unix::fs::PermissionsExt;
                fs::set_permissions(&partial, fs::Permissions::from_mode(0o755)).map_err(disk)?;
            }
            fs::rename(&partial, &path).map_err(disk)?;
            Ok(path)
        } else {
            Err("Контрольная сумма не совпала. Файл не сохранён.".into())
        }
    });
    if result.is_err() {
        let _ = fs::remove_file(&partial);
    }
    result
}

fn downloads_folder() -> PathBuf {
    let home = std::env::var_os(if cfg!(target_os = "windows") {
        "USERPROFILE"
    } else {
        "HOME"
    });
    home.map(|home| PathBuf::from(home).join("Downloads"))
        .filter(|folder| folder.is_dir())
        .unwrap_or_else(std::env::temp_dir)
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;
    use std::{
        io::{BufRead, BufReader},
        net::TcpListener,
    };

    fn release(tag: &str, source: &str) -> Value {
        let asset =
            |name: &str| json!({"name": name, "browser_download_url": format!("{source}{name}")});
        json!({"tag_name": tag, "assets": [asset("keyscribe_0.3.0_amd64.deb"), asset(CHECKSUMS)]})
    }

    #[test]
    fn versions_are_compared_as_numbers() {
        assert!(version("v0.10.0") > version("0.9.9"));
        assert_eq!(version("1.2"), None);
        assert_eq!(version("1.2.3-beta"), None);
    }

    #[test]
    fn only_a_newer_release_with_a_file_for_this_system_is_offered() {
        let data = release("v0.3.0", DOWNLOADS);
        let found = pick(&data, "0.2.0", "_amd64.deb", DOWNLOADS).expect("release");
        assert_eq!(found.expect("newer").version, "0.3.0");
        for current in ["0.3.0", "0.4.0"] {
            assert_eq!(pick(&data, current, "_amd64.deb", DOWNLOADS), Ok(None));
        }
        assert!(pick(&data, "0.2.0", "-macos-universal.dmg", DOWNLOADS).is_err());
        let foreign = release("v0.3.0", "https://example.com/");
        assert!(pick(&foreign, "0.2.0", "_amd64.deb", DOWNLOADS).is_err());
    }

    #[test]
    fn linux_updates_keep_the_kind_of_the_package() {
        assert_eq!(linux_suffix("", "x86_64"), "_amd64.deb");
        assert_eq!(linux_suffix("deb\n", "aarch64"), "_arm64.deb");
        assert_eq!(linux_suffix("rpm\n", "x86_64"), "-linux-x86_64.rpm");
        assert_eq!(
            linux_suffix("appimage\n", "aarch64"),
            "-linux-aarch64.AppImage"
        );
        let image = Path::new("/home/user/Downloads/Keyscribe.AppImage");
        assert_eq!(linux_target(image), Path::new("/home/user/Downloads"));
    }

    fn serve(checksum: String, body: &'static [u8]) -> String {
        let listener = TcpListener::bind("127.0.0.1:0").expect("port");
        let address = format!("http://{}/", listener.local_addr().expect("address"));
        thread::spawn(move || {
            for stream in listener.incoming().take(2) {
                let mut stream = stream.expect("connection");
                let mut request = String::new();
                let mut lines = BufReader::new(stream.try_clone().expect("stream"));
                lines.read_line(&mut request).expect("request");
                let mut header = String::new();
                while lines.read_line(&mut header).expect("header") > 2 {
                    header.clear();
                }
                let data = if request.contains(CHECKSUMS) {
                    format!("{checksum}  keyscribe_0.3.0_amd64.deb\n").into_bytes()
                } else {
                    body.to_vec()
                };
                let head = format!(
                    "HTTP/1.1 200 OK\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
                    data.len()
                );
                stream.write_all(head.as_bytes()).expect("head");
                stream.write_all(&data).expect("data");
            }
        });
        address
    }

    #[test]
    fn a_download_is_kept_only_when_its_checksum_matches() {
        const BODY: &[u8] = b"installer";
        let good: String = Sha256::digest(BODY)
            .iter()
            .map(|byte| format!("{byte:02x}"))
            .collect();
        let folder = std::env::temp_dir().join(format!("keyscribe-test-{}", std::process::id()));
        fs::create_dir_all(&folder).expect("folder");
        for (checksum, valid) in [(good, true), ("0".repeat(64), false)] {
            let source = serve(checksum, BODY);
            let found = pick(&release("v0.3.0", &source), "0.2.0", "_amd64.deb", &source)
                .expect("release")
                .expect("newer");
            let result = download(&found, &folder, |_| {});
            assert_eq!(result.is_ok(), valid);
            if let Ok(path) = result {
                assert_eq!(fs::read(&path).expect("file"), BODY);
                fs::remove_file(path).expect("cleanup");
            }
            assert_eq!(fs::read_dir(&folder).expect("folder").count(), 0);
        }
        fs::remove_dir(folder).expect("cleanup");
    }
}
