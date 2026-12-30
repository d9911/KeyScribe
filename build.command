#!/bin/sh
# One start builds the installers for macOS, Windows and Ubuntu into dist.
# macOS: double click in Finder. Terminal: ./build.command [all|local|build|start|sign|dev|doctor]
#   all    every system (default); Windows and Ubuntu need Docker, for example OrbStack
#   local  only this computer, then open the installer
#   sign   macOS, once: a local certificate, so the access survives new builds
cd "$(dirname "$0")" || exit 1
PATH="$HOME/.cargo/bin:/opt/homebrew/bin:/usr/local/bin:$HOME/.orbstack/bin:$PATH"
export PATH
action=${1:-all}
mkdir -p build
log=build/last-build.log

find_python() {
    for candidate in ${PYTHON:-} python3 python3.14 python3.13 python3.12 python3.11; do
        if "$candidate" -c 'import sys, tomllib' 2>/dev/null; then
            printf '%s' "$candidate"
            return
        fi
    done
}

run() {
    python=$(find_python)
    if [ -z "$python" ]; then
        echo "Нужен Python 3.11 или новее. На Mac: brew install python"
        return 1
    fi
    if ! command -v cargo >/dev/null; then
        echo "Нужен Rust. Установка: https://rustup.rs"
        return 1
    fi
    "$python" scripts/project.py "$action"
}

# A running copy blocks the build, and macOS would show its old window instead of the new one.
close_running() {
    pgrep -x keyscribe >/dev/null 2>&1 || return 0
    if [ ! -t 0 ]; then
        echo "Keyscribe открыт. Закрой его и запусти сборку ещё раз."
        return 1
    fi
    echo "Keyscribe сейчас открыт. Чтобы собрать новую версию, его нужно закрыть."
    echo "Текст в его окне не сохранится."
    printf 'Нажми Enter, и я закрою его. Для отмены нажми Ctrl+C. '
    read -r _
    pkill -x keyscribe
    for _ in 1 2 3 4 5 6 7 8 9 10; do
        pgrep -x keyscribe >/dev/null 2>&1 || return 0
        sleep 0.5
    done
    echo "Keyscribe не закрылся. Закрой его вручную и запусти сборку ещё раз."
    return 1
}

# Without a permanent signature macOS forgets the access of Keyscribe after every build.
offer_signature() {
    [ "$(uname)" = Darwin ] && [ -t 0 ] && [ -z "${KEYSCRIBE_SIGNING_IDENTITY:-}" ] || return 0
    security find-identity -p codesigning 2>/dev/null | grep -q '"Keyscribe Local"' && return 0
    echo "Сейчас после каждой сборки macOS забывает доступ Keyscribe к клавиатуре."
    echo "Можно один раз создать на этом Mac бесплатную подпись, тогда доступ сохранится."
    printf 'Нажми Enter, чтобы создать её, или напиши n, чтобы пропустить. '
    read -r answer
    case $answer in [nNнН]*) return 0 ;; esac
    python=$(find_python)
    if [ -n "$python" ] && "$python" scripts/project.py sign; then
        echo "После этой сборки дай доступ ещё один раз, дальше он останется."
    else
        echo "Подпись создать не удалось. Сборка продолжится без неё."
    fi
    echo
}

case $action in
    all | local | build | start)
        close_running || exit 1
        offer_signature
        ;;
esac

{
    run
    echo $? > build/last-build.status
} 2>&1 | tee "$log"
status=$(cat build/last-build.status)

echo
if [ "$status" -eq 0 ]; then
    case $action in
        all | local | build | start) echo "Готово. Файлы лежат в папке dist." ;;
        *) echo "Готово." ;;
    esac
    if [ "$action" = all ] && command -v open >/dev/null && [ "$(uname)" = Darwin ]; then
        open dist
    fi
else
    echo "Не всё получилось. Причина выше и в файле $log"
fi
if [ -t 0 ] && [ $# -eq 0 ]; then
    printf 'Нажми Enter, чтобы закрыть. '
    read -r _
fi
exit "$status"
