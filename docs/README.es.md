<div align="center">

<img src="../assets/icons/keyscribe.svg" alt="" width="120">

# Keyscribe

**Pega el texto y las teclas lo escriben en la ventana que elijas.**

<a href="../README.md">English</a> · <a href="README.ru.md">Русский</a> · <b>Español</b>

[![Release](https://img.shields.io/github/v/release/d9911/KeyScribe?label=release&color=8fbf26)](https://github.com/d9911/KeyScribe/releases/latest)
[![Check](https://github.com/d9911/KeyScribe/actions/workflows/check.yml/badge.svg)](https://github.com/d9911/KeyScribe/actions/workflows/check.yml)
![Windows, macOS, Ubuntu](https://img.shields.io/badge/Windows_%C2%B7_macOS_%C2%B7_Ubuntu-007048)
[![GPL-3.0](https://img.shields.io/badge/license-GPL--3.0-52695f)](../LICENSE)

### [Descargar para Windows, macOS o Ubuntu](https://github.com/d9911/KeyScribe/releases/latest)

<img src="demo.gif" alt="Keyscribe escribe un texto mixto en otra ventana mientras el teclado dibujado muestra cada tecla" width="920">

</div>

Una pequeña aplicación para los sitios donde pegar no funciona: escritorios remotos, sesiones de Citrix, formularios antiguos. Pulsa teclas reales, cambia sola entre inglés y ruso y se detiene en cualquier momento.

## Qué hace

- **Escribe texto mixto.** English US y ruso ЙЦУКЕН en un mismo texto, con mayúsculas, cifras, signos, `№`, tabuladores y saltos de línea. La distribución cambia cuando el siguiente carácter lo necesita.
- **Primero lo muestra.** El teclado de la pantalla reproduce tu texto al ritmo elegido y cuenta pulsaciones, cambios de idioma y tiempo. Durante la vista previa no se envía nada.
- **Comprueba antes de empezar.** Avisa de un carácter no admitido, con su línea y columna, antes de pulsar la primera tecla.
- **Repite pasos rutinarios.** Un ciclo de teclas, clics, movimientos y pausas: hasta 200 pasos y 10 000 repeticiones.
- **Mueve el ratón.** Puntos, curvas y pausas nuevas dentro del área que fijes. En este modo nunca hace clic.
- **Se detiene al instante.** El atajo de emergencia, el botón de parada o volver a la ventana de Keyscribe.

El texto se queda en la memoria: Keyscribe no guarda registros y lo olvida todo al cerrarse. Solo se conecta cuando pulsas el botón de actualizaciones, para consultar en GitHub la última versión.

## Aspecto

<table>
<tr><td width="50%"><img src="screenshots/keyscribe-light.png" alt="Texto, tema claro"><br>Texto, tema claro</td><td width="50%"><img src="screenshots/keyscribe-dark.png" alt="Texto, tema oscuro"><br>Texto, tema oscuro</td></tr>
<tr><td width="50%"><img src="screenshots/keyscribe-cycle.png" alt="Ciclo de acciones"><br>Ciclo de acciones</td><td width="50%"><img src="screenshots/keyscribe-mouse.png" alt="Movimiento del ratón"><br>Movimiento del ratón</td></tr>
</table>

Por ahora la interfaz está en ruso.

## Instalación

Elige el archivo para tu sistema en la [última versión](https://github.com/d9911/KeyScribe/releases/latest).

| Sistema | Archivo |
| --- | --- |
| Windows 10 y 11, 64 bits | `Keyscribe-…-windows-x86_64-setup.exe` |
| macOS, Apple silicon e Intel | `Keyscribe-…-macos-universal.dmg` |
| Ubuntu 24.04, Intel o AMD | `keyscribe_…_amd64.deb` |
| Ubuntu 24.04, ARM | `keyscribe_…_arm64.deb` |

Los archivos no llevan un certificado de pago, por eso Windows y macOS avisan de un desarrollador desconocido. Cada versión incluye `SHA256SUMS.txt` para comprobar la descarga.

**Windows.** Ejecuta el instalador. Si aparece SmartScreen, elige Más información y después Ejecutar de todas formas. No hacen falta permisos de administrador. Se desinstala desde la lista habitual de aplicaciones.

**macOS.** Abre el DMG y arrastra Keyscribe a Aplicaciones. Si macOS bloquea el primer inicio, abre Ajustes del Sistema → Privacidad y seguridad y elige Abrir igualmente ([instrucciones de Apple](https://support.apple.com/guide/mac-help/mh40616/mac)). Después da acceso a Keyscribe. En macOS 27.3 y posteriores: System & App Protection Override, +, Keyscribe y el botón gris Override System Protections. Choose Apps no basta, macOS descarta las pulsaciones. En versiones anteriores: Accesibilidad.

**Ubuntu.** Instala el paquete desde la carpeta de la descarga:

```sh
sudo apt install ./keyscribe_*.deb
```

Elige una sesión X11 (Xorg) al iniciar sesión. En Wayland Keyscribe se abre, pero no envía teclas, porque allí la parada de emergencia no funciona.

**Actualizaciones.** Pulsa **Обновления** (Actualizaciones) abajo a la izquierda. Keyscribe descarga el nuevo instalador, comprueba su suma y lo abre. En macOS arrastra la nueva copia a Aplicaciones y sustituye la anterior; hay que volver a dar el acceso.

## Primer uso

1. Pega el texto y mira la vista previa.
2. Elige dónde se ejecuta Keyscribe y qué distribución está activa en la ventana de destino.
3. Marca la casilla, pulsa **Начать набор** (Empezar a escribir) y haz clic en el campo de destino antes de que acabe la cuenta atrás.

| Sistema | Parada de emergencia |
| --- | --- |
| Windows | Ctrl + Alt + F12 |
| macOS | Control + Option + F12, con Fn si F12 controla el sonido |
| Ubuntu | Ctrl + Shift + F12 o Ctrl + Shift + Pause |

Prueba antes un texto corto en un editor vacío. La [guía](GUIDE.es.md) explica las distribuciones, los ciclos, los ajustes de Citrix y el acceso de macOS.

## Conviene saber

- Keyscribe no ve la ventana de destino: no detecta una tecla perdida ni una distribución equivocada. Comprueba el resultado.
- No admite emojis ni letras fuera de las dos distribuciones.
- La escritura real se ha probado en Ubuntu 24.04 con X11. El paquete de Windows se compila e instala automáticamente en GitHub, pero todavía nadie ha probado a escribir en Windows. El funcionamiento en una sesión concreta de Citrix no está confirmado.
- Úsalo donde esté permitida la entrada automática.

## Compilarlo

Necesitas Rust 1.88 o posterior y Python 3.11 o posterior. Los paquetes del sistema están en las [notas de compilación](INSTALLERS.md) (en ruso).

| Comando | Resultado |
| --- | --- |
| `build.command` en un Mac | Instaladores para macOS, Windows y Ubuntu en `dist/`, también con doble clic. Windows y Ubuntu se compilan en Docker, por ejemplo [OrbStack](https://orbstack.dev) |
| `./build.command local`, en Windows `build.cmd` | Solo el instalador para este ordenador |
| `make dev` | Inicia la versión de desarrollo |
| `make check` | Formato, Clippy y pruebas |

GitHub Actions comprueba cada cambio en los tres sistemas. Una etiqueta como `v0.2.0` compila los cuatro instaladores y prepara un borrador de la versión.

### Por dentro

```text
src/keyboard.rs, shortcut.rs   qué teclas pulsar
src/playback.rs, desktop.rs    pulsar, detener, soltar
src/cycle.rs, motion.rs        ciclos y trayectorias
src/preview.rs, stage.rs       tiempos y teclado dibujado
src/update.rs                  actualizaciones desde GitHub
src/*_ui.rs, sidebar.rs        la ventana
packaging/, scripts/           instaladores
samples/                       textos de prueba
```

Rust, [egui](https://github.com/emilk/egui) para la ventana, [Enigo](https://github.com/enigo-rs/enigo) para las teclas y [global-hotkey](https://github.com/tauri-apps/global-hotkey) para la parada de emergencia.

## Autor y licencia

Denis Gutsuliak, [d9911.org](https://d9911.org/), 2026

El proyecto se distribuye bajo la [GNU GPL v3](../LICENSE). La fuente Onest tiene su propia licencia, [SIL Open Font License 1.1](../assets/fonts/OFL.txt).

¿Has encontrado un error? [Cuéntalo](https://github.com/d9911/KeyScribe/issues/new/choose).
