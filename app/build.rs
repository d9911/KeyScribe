use std::{env, error::Error, fs, path::PathBuf, process::Command};

fn main() -> Result<(), Box<dyn Error>> {
    println!("cargo:rerun-if-changed=build.rs");
    println!("cargo:rerun-if-changed=assets/icons/keyscribe.ico");
    println!("cargo:rerun-if-changed=assets/windows/keyscribe.rc");
    if env::var("CARGO_CFG_TARGET_OS").as_deref() != Ok("windows") {
        return Ok(());
    }
    let environment = env::var("CARGO_CFG_TARGET_ENV").unwrap_or_default();
    let windows_host = env::var("HOST")?.contains("-windows-");
    // tools/builder/cross.py compiles for every system with Zig.
    println!("cargo:rerun-if-env-changed=KEYSCRIBE_ZIG");
    let zig = env::var("KEYSCRIBE_ZIG").ok();
    if zig.is_none() && windows_host && environment != "msvc" {
        return Err("On Windows build for the x86_64-pc-windows-msvc target".into());
    }
    if zig.is_none() && !windows_host && environment != "gnu" {
        println!(
            "cargo:warning=The icon is skipped: other systems build for x86_64-pc-windows-gnu."
        );
        return Ok(());
    }
    let root = PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").ok_or("Missing manifest path")?);
    let out = PathBuf::from(env::var_os("OUT_DIR").ok_or("Missing build output path")?);
    // Keep the resource filename independent of spaces and non-ASCII characters
    // in the checkout path. RC resolves this filename in its working directory.
    fs::copy(
        root.join("assets/icons/keyscribe.ico"),
        out.join("keyscribe.ico"),
    )?;
    let script = root.join("assets/windows/keyscribe.rc");
    let (tool, result) = if let Some(zig) = &zig {
        (zig.as_str(), "keyscribe.res")
    } else if windows_host {
        ("rc.exe", "keyscribe.res")
    } else {
        ("x86_64-w64-mingw32-windres", "keyscribe.o")
    };
    let mut command = Command::new(tool);
    command.current_dir(&out);
    if zig.is_some() {
        command.args(["rc", "--"]).arg(script).arg(result);
    } else if windows_host {
        command.args(["/nologo", "/fo", result]).arg(script);
    } else {
        // Relative icon names are looked up in the include folder.
        command
            .args(["-I", ".", "-O", "coff", "-o", result, "-i"])
            .arg(script);
    }
    let status = command.status().map_err(|error| {
        format!("Cannot run {tool}: {error}. On Windows use Developer PowerShell for Visual Studio with the Windows SDK, on other systems install mingw-w64.")
    })?;
    if !status.success() {
        return Err(format!("Windows icon resource compiler failed: {status}").into());
    }
    println!(
        "cargo:rustc-link-arg-bin=keyscribe={}",
        out.join(result).display()
    );
    Ok(())
}
