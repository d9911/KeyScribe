//! Two tools for building on any system, in one program that is copied under two names.
//! `macos-ld` hands the arguments of rustc to the linker that comes with Rust.
//! `windows-dlltool`, on Windows also `dlltool`, is the one from Zig.
use std::{
    env, fs,
    path::{Path, PathBuf},
    process::{Command, ExitCode},
};

fn variable(name: &str) -> String {
    env::var(name).unwrap_or_else(|_| panic!("{name} is set by tools/builder/cross.py"))
}

/// One argument per line. A backslash protects a space, a quote or another backslash.
fn read_list(text: &str) -> Vec<String> {
    let argument = |line: &str| {
        let inner = line.strip_prefix('"').and_then(|l| l.strip_suffix('"'));
        let mut result = String::new();
        let mut letters = inner.unwrap_or(line).chars().peekable();
        while let Some(letter) = letters.next() {
            match letters.peek() {
                Some(&next) if letter == '\\' && matches!(next, '\\' | ' ' | '"') => {
                    result.push(next);
                    letters.next();
                }
                _ => result.push(letter),
            }
        }
        result
    };
    text.lines().filter(|line| !line.is_empty()).map(argument).collect()
}

/// The linker reads its list by the rules of Unix and would drop the backslashes of Windows paths.
fn write_list(arguments: &[String], windows: bool) -> String {
    let line = |argument: &String| {
        let argument = if windows {
            argument.replace('\\', "/")
        } else {
            argument.replace('\\', "\\\\")
        };
        format!("\"{}\"\n", argument.replace('"', "\\\""))
    };
    arguments.iter().map(line).collect()
}

fn link_for_macos() -> Command {
    let mut arguments = Vec::new();
    let mut folder = env::temp_dir();
    for argument in env::args().skip(1) {
        if let Some(file) = argument.strip_prefix('@') {
            arguments.extend(read_list(&fs::read_to_string(file).expect("list of arguments")));
            folder = PathBuf::from(file).parent().map(PathBuf::from).unwrap_or(folder);
        } else {
            arguments.push(argument);
        }
    }
    // The flavor selects the linker and has to stay on the command line.
    if arguments.first().is_some_and(|first| first == "-flavor") {
        arguments.drain(..2);
    }
    let list = folder.join(format!("macos-ld-{}", std::process::id()));
    fs::write(&list, write_list(&arguments, cfg!(windows))).expect("list of arguments");
    let mut command = Command::new(variable("KEYSCRIBE_LLD"));
    command.args(["-flavor", "darwin"]).arg(format!("@{}", list.display()));
    command
}

fn main() -> ExitCode {
    let own = env::args().next().expect("own name");
    let own = Path::new(&own).file_name().expect("file name").to_string_lossy();
    let mut command = match own.trim_end_matches(".exe") {
        "macos-ld" => link_for_macos(),
        "windows-dlltool" | "dlltool" => {
            let mut command = Command::new(variable("KEYSCRIBE_ZIG"));
            command.arg("dlltool").args(env::args().skip(1));
            command
        }
        _ => panic!("Unknown tool: {own}"),
    };
    // The temporary folder of the system may not exist, and Zig needs one.
    let folder = variable("KEYSCRIBE_TEMP");
    for name in ["TMP", "TEMP", "TMPDIR"] {
        command.env(name, &folder);
    }
    let status = command.status().unwrap_or_else(|error| panic!("{command:?}: {error}"));
    status.code().map_or(ExitCode::FAILURE, |code| ExitCode::from(code as u8))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn windows_paths_survive_both_ways_of_writing_them() {
        let expected = "\"F:/data/my files/a.o\"\n\"-dead_strip\"\n";
        for text in [
            "F:\\\\data\\\\my\\ files\\\\a.o\n-dead_strip\n",
            "\"F:\\data\\my files\\a.o\"\r\n-dead_strip\r\n",
        ] {
            assert_eq!(write_list(&read_list(text), true), expected, "{text}");
        }
        assert_eq!(write_list(&read_list("/tmp/my\\ files/a.o\n"), false), "\"/tmp/my files/a.o\"\n");
    }
}
