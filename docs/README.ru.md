<div align="center">

<img src="../assets/icons/keyscribe.svg" alt="" width="120">

# Keyscribe

**Вставь текст, и клавиши сами наберут его в нужном окне.**

<a href="../README.md">English</a> · <b>Русский</b> · <a href="README.es.md">Español</a>

[![Release](https://img.shields.io/github/v/release/d9911/KeyScribe?label=release&color=8fbf26)](https://github.com/d9911/KeyScribe/releases/latest)
[![Check](https://github.com/d9911/KeyScribe/actions/workflows/check.yml/badge.svg)](https://github.com/d9911/KeyScribe/actions/workflows/check.yml)
![Windows, macOS, Ubuntu](https://img.shields.io/badge/Windows_%C2%B7_macOS_%C2%B7_Ubuntu-007048)
[![GPL-3.0](https://img.shields.io/badge/license-GPL--3.0-52695f)](../LICENSE)

### [Скачать для Windows, macOS или Ubuntu](https://github.com/d9911/KeyScribe/releases/latest)

<img src="demo.gif" alt="Keyscribe набирает смешанный текст в другом окне, а нарисованная клавиатура показывает каждую клавишу" width="920">

</div>

Небольшое приложение для мест, где вставка не работает: удалённые рабочие столы, сеансы Citrix, старые формы. Оно нажимает настоящие клавиши, само переключает английский и русский и останавливается в любой момент.

## Что умеет

- **Набирает смешанный текст.** English US и русская ЙЦУКЕН в одном тексте: заглавные, цифры, знаки, `№`, табуляция и переносы строк. Раскладка меняется, когда этого требует следующий символ.
- **Сначала показывает.** Клавиатура на экране проигрывает твой текст в выбранном темпе и считает нажатия, смены языка и время. Во время показа в окна ничего не отправляется.
- **Проверяет до запуска.** О неподдерживаемом символе сообщает заранее, с номером строки и столбца.
- **Повторяет рутинные шаги.** Цикл из клавиш, кликов, движений мыши и пауз: до 200 шагов и 10 000 повторов.
- **Двигает мышь.** Новые точки, изгибы и паузы внутри заданной области. Кликов в этом режиме нет.
- **Останавливается сразу.** Аварийное сочетание, кнопка «Остановить» или возврат в окно Keyscribe.

Текст остаётся в памяти: Keyscribe не пишет журналы и забывает всё при закрытии. В сеть приложение выходит, только когда ты нажимаешь кнопку обновлений, чтобы узнать на GitHub последнюю версию.

## Как выглядит

<table>
<tr><td width="50%"><img src="screenshots/keyscribe-light.png" alt="Текст, светлая тема"><br>Текст, светлая тема</td><td width="50%"><img src="screenshots/keyscribe-dark.png" alt="Текст, тёмная тема"><br>Текст, тёмная тема</td></tr>
<tr><td width="50%"><img src="screenshots/keyscribe-cycle.png" alt="Цикл действий"><br>Цикл действий</td><td width="50%"><img src="screenshots/keyscribe-mouse.png" alt="Движение мыши"><br>Движение мыши</td></tr>
</table>

Интерфейс пока на русском языке.

## Установка

Возьми файл для своей системы на странице [последнего выпуска](https://github.com/d9911/KeyScribe/releases/latest).

| Система | Файл |
| --- | --- |
| Windows 10 и 11, 64 бита | `Keyscribe-…-windows-x86_64-setup.exe` |
| macOS, Apple silicon и Intel | `Keyscribe-…-macos-universal.dmg` |
| Ubuntu 24.04, Intel или AMD | `keyscribe_…_amd64.deb` |
| Ubuntu 24.04, ARM | `keyscribe_…_arm64.deb` |

Файлы не подписаны платным сертификатом разработчика, поэтому Windows и macOS предупреждают о неизвестном разработчике. В каждом выпуске есть `SHA256SUMS.txt`: по нему можно сверить контрольную сумму.

**Windows.** Запусти файл установки. Если появится SmartScreen, нажми «Подробнее», затем «Выполнить в любом случае». Права администратора не нужны. Удаляется приложение в обычном списке программ.

**macOS.** Открой DMG и перетащи Keyscribe в «Программы». Если macOS не даёт открыть приложение, зайди в «Системные настройки → Конфиденциальность и безопасность» и нажми «Всё равно открыть» ([инструкция Apple](https://support.apple.com/guide/mac-help/mh40616/mac)). Затем дай Keyscribe доступ. В macOS 27.3 и новее: System & App Protection Override, «+», Keyscribe и серая кнопка Override System Protections. Варианта Choose Apps мало, с ним macOS отбрасывает нажатия. В старых версиях: «Универсальный доступ».

**Ubuntu.** Установи пакет из папки с загрузкой:

```sh
sudo apt install ./keyscribe_*.deb
```

При входе в систему выбери сеанс X11 (Xorg). В Wayland Keyscribe откроется, но клавиши отправлять не будет: там не работает аварийная остановка.

**Обновление.** Нажми «Обновления» внизу слева. Keyscribe скачает новый установщик, сверит контрольную сумму и откроет его. На macOS перетащи новую копию в «Программы» с заменой старой; доступ нужно будет дать заново.

## Первый запуск

1. Вставь текст и посмотри показ.
2. Выбери, где работает Keyscribe и какая раскладка сейчас в нужном окне.
3. Поставь галочку, нажми **«Начать набор»** и до конца отсчёта щёлкни в нужное поле.

| Система | Аварийная остановка |
| --- | --- |
| Windows | Ctrl + Alt + F12 |
| macOS | Control + Option + F12, вместе с Fn, если F12 управляет звуком |
| Ubuntu | Ctrl + Shift + F12 или Ctrl + Shift + Pause |

Сначала попробуй короткий текст в пустом редакторе. Раскладки, циклы, настройки Citrix и доступ macOS описаны в [руководстве](GUIDE.ru.md).

## Что важно знать

- Keyscribe не видит чужое окно и не заметит потерянную клавишу или неверную раскладку. Сверяй результат.
- Эмодзи и буквы вне двух раскладок не поддерживаются.
- Настоящий набор проверен на Ubuntu 24.04 с X11. Пакет для Windows собирается и устанавливается на GitHub автоматически, но набор на Windows ещё никто не проверял. Работа в конкретном сеансе Citrix не подтверждена.
- Используй там, где автоматический ввод разрешён.

## Собрать самому

Нужны Rust 1.88 или новее и Python 3.11 или новее. Системные пакеты перечислены в [описании сборки](INSTALLERS.md).

| Команда | Результат |
| --- | --- |
| `build.command` на Mac | Установщики для macOS, Windows и Ubuntu в `dist/`, можно двойным щелчком. Windows и Ubuntu собираются в Docker, например в [OrbStack](https://orbstack.dev) |
| `./build.command local`, на Windows `build.cmd` | Только установщик для этого компьютера |
| `make dev` | Запуск версии для разработки |
| `make check` | Форматирование, Clippy и тесты |

GitHub Actions проверяет каждое изменение на всех трёх системах. Тег вида `v0.2.0` собирает четыре установщика и готовит черновик выпуска.

### Что внутри

```text
src/keyboard.rs, shortcut.rs   какие клавиши нажимать
src/playback.rs, desktop.rs    нажатие, остановка, отпускание
src/cycle.rs, motion.rs        циклы и траектории мыши
src/preview.rs, stage.rs       расчёт времени и клавиатура
src/update.rs                  обновления с GitHub
src/*_ui.rs, sidebar.rs        окно приложения
packaging/, scripts/           установщики
samples/                       тексты для пробы
```

Rust, окно на [egui](https://github.com/emilk/egui), события клавиатуры через [Enigo](https://github.com/enigo-rs/enigo), аварийная остановка через [global-hotkey](https://github.com/tauri-apps/global-hotkey).

## Автор и лицензия

Denis Gutsuliak, [d9911.org](https://d9911.org/), 2026

Проект распространяется по лицензии [GNU GPL v3](../LICENSE). У шрифта Onest своя лицензия, [SIL Open Font License 1.1](../assets/fonts/OFL.txt).

Нашли ошибку? [Сообщите о ней](https://github.com/d9911/KeyScribe/issues/new/choose).
