<div align="center">

<img src="../app/assets/icons/keyscribe.svg" width="120" alt="">

# Keyscribe

[English](../README.md) · [Русский](README.ru.md) · **Español**

<img alt="Rust 1.88+" src="https://img.shields.io/badge/Rust%201.88%2B-000000?style=for-the-badge&amp;logo=rust&amp;logoColor=white"> <img alt="egui" src="https://img.shields.io/badge/egui-E8743B?style=for-the-badge"> <img alt="OpenGL" src="https://img.shields.io/badge/OpenGL-5586A4?style=for-the-badge&amp;logo=opengl&amp;logoColor=white"> <img alt="Enigo" src="https://img.shields.io/badge/Enigo-2D6CDF?style=for-the-badge"> <img alt="global-hotkey" src="https://img.shields.io/badge/global--hotkey-B0413E?style=for-the-badge"> <img alt="X11" src="https://img.shields.io/badge/X11-F28834?style=for-the-badge"> <img alt="ureq + rustls" src="https://img.shields.io/badge/ureq%20%2B%20rustls-0B6B3F?style=for-the-badge"> <img alt="SHA-256" src="https://img.shields.io/badge/SHA--256-4B5563?style=for-the-badge"> <img alt="JSON" src="https://img.shields.io/badge/JSON-000000?style=for-the-badge&amp;logo=json&amp;logoColor=white"> <img alt="Unicode CLDR" src="https://img.shields.io/badge/Unicode%20CLDR-5455FE?style=for-the-badge&amp;logo=unicode&amp;logoColor=white"> <img alt="SVG" src="https://img.shields.io/badge/SVG-B36B00?style=for-the-badge&amp;logo=svg&amp;logoColor=white"> <img alt="Markdown" src="https://img.shields.io/badge/Markdown-000000?style=for-the-badge&amp;logo=markdown&amp;logoColor=white"> <img alt="Python 3.11+" src="https://img.shields.io/badge/Python%203.11%2B-3776AB?style=for-the-badge&amp;logo=python&amp;logoColor=white"> <img alt="Docker" src="https://img.shields.io/badge/Docker-2496ED?style=for-the-badge&amp;logo=docker&amp;logoColor=white"> <img alt="NSIS" src="https://img.shields.io/badge/NSIS-01B0F0?style=for-the-badge&amp;logo=nsis&amp;logoColor=white"> <img alt="MinGW-w64" src="https://img.shields.io/badge/MinGW--w64-4C6B8A?style=for-the-badge&amp;logo=mingww64&amp;logoColor=white"> <img alt="GNU Make" src="https://img.shields.io/badge/GNU%20Make-A42E2B?style=for-the-badge&amp;logo=gnu&amp;logoColor=white"> <img alt="GitHub Actions" src="https://img.shields.io/badge/GitHub%20Actions-2088FF?style=for-the-badge&amp;logo=githubactions&amp;logoColor=white"> <img alt="GitHub Releases" src="https://img.shields.io/badge/GitHub%20Releases-181717?style=for-the-badge&amp;logo=github&amp;logoColor=white">

<img alt="25 distribuciones" src="https://img.shields.io/badge/25%20distribuciones-0B6B3F?style=for-the-badge"> <img alt="Sin cuenta" src="https://img.shields.io/badge/Sin%20cuenta-55685C?style=for-the-badge"> <img alt="Sin registros" src="https://img.shields.io/badge/Sin%20registros-55685C?style=for-the-badge"> <img alt="Para Apple silicon e Intel" src="https://img.shields.io/badge/Para%20Apple%20silicon%20e%20Intel-333333?style=for-the-badge">

Pega el texto y las teclas lo escriben en la ventana que elijas. Para escritorios remotos, sesiones de Citrix y formularios antiguos donde pegar no funciona.

<a href="https://github.com/d9911/KeyScribe/releases/latest"><img alt="Windows 10/11" src="https://img.shields.io/badge/Windows%2010%2F11-0078D4?style=for-the-badge&amp;logo=data%3Aimage%2Fsvg%2Bxml%3Bbase64%2CPHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCIgZmlsbD0iI2ZmZiI%2BPHBhdGggZD0iTTIgMmg5LjV2OS41SDJ6TTEyLjUgMkgyMnY5LjVoLTkuNXpNMiAxMi41aDkuNVYyMkgyek0xMi41IDEyLjVIMjJWMjJoLTkuNXoiLz48L3N2Zz4%3D&amp;logoColor=white"></a> <a href="https://github.com/d9911/KeyScribe/releases/latest"><img alt="macOS 11+" src="https://img.shields.io/badge/macOS%2011%2B-000000?style=for-the-badge&amp;logo=apple&amp;logoColor=white"></a> <a href="https://github.com/d9911/KeyScribe/releases/latest"><img alt="Ubuntu 24.04" src="https://img.shields.io/badge/Ubuntu%2024.04-E95420?style=for-the-badge&amp;logo=ubuntu&amp;logoColor=white"></a>

<a href="https://github.com/d9911/KeyScribe/releases/latest"><b>Descargar la aplicación</b></a> · <a href="GUIDE.es.md">Guía</a> · <a href="https://d9911.org/">Sitio del autor</a>

[![Release](https://img.shields.io/github/v/release/d9911/KeyScribe?label=release&color=8fbf26)](https://github.com/d9911/KeyScribe/releases/latest) [![Downloads](https://img.shields.io/github/downloads/d9911/KeyScribe/total?color=007048)](https://github.com/d9911/KeyScribe/releases) [![Check](https://github.com/d9911/KeyScribe/actions/workflows/check.yml/badge.svg)](https://github.com/d9911/KeyScribe/actions/workflows/check.yml) [![Installers](https://github.com/d9911/KeyScribe/actions/workflows/release.yml/badge.svg)](https://github.com/d9911/KeyScribe/actions/workflows/release.yml)

<img src="demo.gif" width="900" alt="Keyscribe escribe un texto en otra ventana mientras el teclado dibujado muestra cada tecla">

</div>

## Qué hace

<table>
<tr>
<td width="33%" valign="top"><h3>⌨️ Pulsaciones reales</h3>no es pegar: cada carácter se pulsa como tecla, con mayúsculas, cifras, signos, tabuladores y saltos de línea</td>
<td width="33%" valign="top"><h3>🌍 25 distribuciones</h3>inglés, español, francés, alemán, italiano, portugués, polaco, ruso, ucraniano, griego, turco, vietnamita, tailandés, coreano y otras</td>
<td width="33%" valign="top"><h3>🔀 Dos idiomas en un texto</h3>la distribución cambia sola cuando el siguiente carácter lo necesita</td>
</tr>
<tr>
<td width="33%" valign="top"><h3>👀 Primero, vista previa</h3>un teclado dibujado reproduce el texto al ritmo elegido y cuenta pulsaciones, cambios y tiempo</td>
<td width="33%" valign="top"><h3>🔁 Ciclos de acciones</h3>teclas, clics, movimientos y pausas: hasta 200 pasos y 10 000 repeticiones, visibles en una pantalla pequeña</td>
<td width="33%" valign="top"><h3>🖱️ Movimiento del ratón</h3>puntos, curvas y pausas nuevas dentro del área que fijes, sin clics</td>
</tr>
<tr>
<td width="33%" valign="top"><h3>🛑 Parada inmediata</h3>un atajo desde cualquier ventana, un botón o volver a Keyscribe</td>
<td width="33%" valign="top"><h3>🔄 Actualizaciones</h3>encuentra la nueva versión, comprueba la suma y abre el instalador</td>
<td width="33%" valign="top"><h3>🔒 Privado</h3>el texto se queda en la memoria; solo se conecta cuando pulsas el botón de actualizaciones</td>
</tr>
</table>

## Aspecto

<table>
<tr>
<td width="50%" valign="top"><img src="screenshots/keyscribe-light.png" alt="Texto, tema claro"><br><b>Texto, tema claro</b></td>
<td width="50%" valign="top"><img src="screenshots/keyscribe-dark.png" alt="Texto, tema oscuro"><br><b>Texto, tema oscuro</b></td>
</tr>
<tr>
<td width="50%" valign="top"><img src="screenshots/keyscribe-cycle.png" alt="Ciclo de acciones"><br><b>Ciclo de acciones</b></td>
<td width="50%" valign="top"><img src="screenshots/keyscribe-mouse.png" alt="Movimiento del ratón"><br><b>Movimiento del ratón</b></td>
</tr>
</table>

Por ahora la interfaz está en ruso. Los botones se traducen más abajo.

## Instalación

Elige el archivo para tu sistema en la <a href="https://github.com/d9911/KeyScribe/releases/latest">última versión</a>. GitHub los compila todos a partir de este código.

| Sistema | Archivo | Cómo instalar |
|---|---|---|
| <img alt="Windows 10/11" src="https://img.shields.io/badge/Windows%2010%2F11-0078D4?style=for-the-badge&amp;logo=data%3Aimage%2Fsvg%2Bxml%3Bbase64%2CPHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCIgZmlsbD0iI2ZmZiI%2BPHBhdGggZD0iTTIgMmg5LjV2OS41SDJ6TTEyLjUgMkgyMnY5LjVoLTkuNXpNMiAxMi41aDkuNVYyMkgyek0xMi41IDEyLjVIMjJWMjJoLTkuNXoiLz48L3N2Zz4%3D&amp;logoColor=white"> | <a href="https://github.com/d9911/KeyScribe/releases/latest"><img alt="EXE" src="https://img.shields.io/badge/EXE-0078D4?style=for-the-badge&amp;logo=data%3Aimage%2Fsvg%2Bxml%3Bbase64%2CPHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCIgZmlsbD0iI2ZmZiI%2BPHBhdGggZD0iTTIgMmg5LjV2OS41SDJ6TTEyLjUgMkgyMnY5LjVoLTkuNXpNMiAxMi41aDkuNVYyMkgyek0xMi41IDEyLjVIMjJWMjJoLTkuNXoiLz48L3N2Zz4%3D&amp;logoColor=white"></a><br>`Keyscribe-…-windows-x86_64-setup.exe` | ejecuta el archivo; no hacen falta permisos de administrador |
| <img alt="macOS 11+" src="https://img.shields.io/badge/macOS%2011%2B-000000?style=for-the-badge&amp;logo=apple&amp;logoColor=white"> | <a href="https://github.com/d9911/KeyScribe/releases/latest"><img alt="DMG" src="https://img.shields.io/badge/DMG-555555?style=for-the-badge&amp;logo=apple&amp;logoColor=white"></a><br>`Keyscribe-…-macos-universal.dmg` | abre el DMG y arrastra Keyscribe a Aplicaciones |
| <img alt="Ubuntu 24.04" src="https://img.shields.io/badge/Ubuntu%2024.04-E95420?style=for-the-badge&amp;logo=ubuntu&amp;logoColor=white"> | <a href="https://github.com/d9911/KeyScribe/releases/latest"><img alt="DEB" src="https://img.shields.io/badge/DEB-A81D33?style=for-the-badge&amp;logo=debian&amp;logoColor=white"></a><br>`keyscribe_…_amd64.deb, …_arm64.deb` | <code>sudo apt install ./keyscribe_*.deb</code> |
| Fedora, Arch y otros Linux | `Keyscribe-…-linux-….rpm`, `.pkg.tar.zst`, `.AppImage`, `.tar.gz` | <code>sudo dnf install ./Keyscribe-*.rpm</code> o <code>sudo pacman -U Keyscribe-*.pkg.tar.zst</code>; da permiso de ejecución al AppImage y ábrelo |

`amd64` y `x86_64` son para Intel y AMD, `arm64` y `aarch64` para ARM. En la [página de la versión](https://github.com/d9911/KeyScribe/releases/latest) también hay archivos para Windows en ARM, archivos separados para cada tipo de Mac y archivos de Windows sin instalación. Linux necesita glibc 2.35 o posterior, por ejemplo Ubuntu 22.04.

<details>
<summary><b>Primer inicio: avisos y acceso</b></summary>

**Windows.** Los archivos no llevan un certificado de pago. Si aparece SmartScreen, elige Más información y después Ejecutar de todas formas.

**macOS.** Si se bloquea el primer inicio, abre Ajustes del Sistema → Privacidad y seguridad y elige Abrir igualmente ([instrucciones de Apple](https://support.apple.com/guide/mac-help/mh40616/mac)). Después da a Keyscribe acceso al teclado. En macOS 27.3 y posteriores: System & App Protection Override, +, Keyscribe, **Override System Protections**; con Choose Apps macOS descarta las pulsaciones. En versiones anteriores: Accesibilidad. La [guía](GUIDE.es.md) lo muestra con dibujos.

**Ubuntu.** Elige una sesión X11 (Xorg) al entrar. En Wayland Keyscribe se abre, pero no envía teclas, porque allí la parada de emergencia no funciona.

**Sumas de comprobación.** Cada versión incluye `SHA256SUMS.txt`.

</details>

## Cómo se usa

1. Pega el texto y mira la vista previa.
2. Elige dónde se ejecuta Keyscribe, las dos distribuciones de la ventana de destino y la que está activa.
3. Marca la casilla, pulsa **Начать набор** (Empezar a escribir) y haz clic en el campo de destino antes de que acabe la cuenta atrás.

El botón **Инструкция** (Instrucciones) muestra los mismos pasos con dibujos. Más detalles en la [guía](GUIDE.es.md).

### Parada de emergencia

| | |
|---|---|
| Windows | <kbd>Ctrl</kbd> <kbd>Alt</kbd> <kbd>F12</kbd> |
| macOS | <kbd>Control</kbd> <kbd>Option</kbd> <kbd>F12</kbd>, con <kbd>Fn</kbd> si F12 controla el sonido |
| Ubuntu | <kbd>Ctrl</kbd> <kbd>Shift</kbd> <kbd>F12</kbd> o <kbd>Ctrl</kbd> <kbd>Shift</kbd> <kbd>Pause</kbd> |

## Cómo funciona

```mermaid
flowchart LR
  A["Tu texto"] --> B["Comprobación de cada carácter"]
  B --> C["Plan de pulsaciones"]
  C --> D["Vista previa"]
  C --> E["Cuenta atrás"]
  E --> F["Teclas en la ventana elegida"]
  G["Parada de emergencia"] -.-> F
```

## Cómo se publica una versión

Basta con una versión nueva en `app/Cargo.toml` en la rama `master`. GitHub Actions hace el resto y nunca publica dos veces la misma versión.

```mermaid
flowchart LR
  A["Versión nueva en master"] --> B["Equipo macOS"] --> E["DMG y ZIP: universal, Apple silicon, Intel"]
  A --> C["Equipo Linux, MinGW y NSIS"] --> F["instalador, EXE y ZIP"]
  A --> D["Equipos Linux, Intel y ARM"] --> G["DEB, RPM, Arch, AppImage, archivo"]
  A --> M["Equipo Windows, MSVC"] --> N["lo mismo para ARM64"]
  N --> I
  F --> H["Instalar y desinstalar en Windows"]
  E --> I["Sumas de comprobación"]
  H --> I
  G --> I
  I --> J["Versión en GitHub"]
  J --> K["Botón de actualizaciones en la aplicación"]
```

## Compilarlo

Necesitas Rust 1.88 o posterior y Python 3.11 o posterior. Los paquetes del sistema están en las [notas de compilación](INSTALLERS.md) (en ruso).

```bash
git clone https://github.com/d9911/KeyScribe.git
cd KeyScribe
make dev
```

| | |
|---|---|
| `command/BuildAll` | archivos para todos los sistemas en `build/`; Windows y Linux se compilan en Docker, por ejemplo [OrbStack](https://orbstack.dev) |
| `command/Build` | solo los archivos para este ordenador |
| `make dev` | inicia la versión de desarrollo |
| `make check` | formato, Clippy y pruebas |

`.cmd` es para Windows, `.command` para macOS y Linux. Más: [command](../command/README.md).

## Por dentro

```text
app/src/keyboard.rs, shortcut.rs          teclas de cada distribución, atajos
app/src/playback.rs, desktop.rs           pulsar, detener, soltar
app/src/cycle.rs, motion.rs               ciclos y trayectorias
app/src/preview.rs, stage.rs, screen.rs   tiempos, teclado dibujado, pantalla pequeña
app/src/manual.rs                         instrucciones con dibujos
app/src/update.rs                         actualizaciones desde GitHub
app/src/*_ui.rs, sidebar.rs               la ventana
app/samples/                              textos de prueba
app/assets/                               datos de las 25 distribuciones, fuentes, iconos
command/                                  para iniciar a mano: compilar, comprobar, abrir
tools/                                    compilación de los paquetes
docs/                                     guías, traducciones, cambios
build/                                    archivos listos, fuera de Git
.github/                                  comprobaciones y versiones
```

## Tecnologías

| Tecnología | Qué hace aquí | Dónde |
|---|---|---|
| <img alt="Rust 1.88+" src="https://img.shields.io/badge/Rust%201.88%2B-000000?style=for-the-badge&amp;logo=rust&amp;logoColor=white"> | toda la aplicación, un archivo sin entorno de ejecución | [app/src](../app/src) |
| <img alt="egui" src="https://img.shields.io/badge/egui-E8743B?style=for-the-badge"> | la ventana, dibujada por la propia aplicación | [app/src/workspace_ui.rs](../app/src/workspace_ui.rs) |
| <img alt="OpenGL" src="https://img.shields.io/badge/OpenGL-5586A4?style=for-the-badge&amp;logo=opengl&amp;logoColor=white"> | dibujo rápido de la interfaz | [app/Cargo.toml](../app/Cargo.toml) |
| <img alt="Enigo" src="https://img.shields.io/badge/Enigo-2D6CDF?style=for-the-badge"> | pulsa teclas y mueve el ratón en los tres sistemas | [app/src/desktop.rs](../app/src/desktop.rs) |
| <img alt="global-hotkey" src="https://img.shields.io/badge/global--hotkey-B0413E?style=for-the-badge"> | la parada de emergencia funciona desde cualquier ventana | [app/src/main.rs](../app/src/main.rs) |
| <img alt="X11" src="https://img.shields.io/badge/X11-F28834?style=for-the-badge"> | códigos de teclas y grupos de teclado en Ubuntu | [app/src/linux_input.rs](../app/src/linux_input.rs) |
| <img alt="ureq + rustls" src="https://img.shields.io/badge/ureq%20%2B%20rustls-0B6B3F?style=for-the-badge"> | pregunta a GitHub por la nueva versión mediante HTTPS | [app/src/update.rs](../app/src/update.rs) |
| <img alt="SHA-256" src="https://img.shields.io/badge/SHA--256-4B5563?style=for-the-badge"> | compara el instalador descargado con su suma | [app/src/update.rs](../app/src/update.rs) |
| <img alt="Unicode CLDR" src="https://img.shields.io/badge/Unicode%20CLDR-5455FE?style=for-the-badge&amp;logo=unicode&amp;logoColor=white"> | la fuente de las 25 distribuciones de Windows | [app/assets/layouts](../app/assets/layouts) |
| <img alt="Python 3.11+" src="https://img.shields.io/badge/Python%203.11%2B-3776AB?style=for-the-badge&amp;logo=python&amp;logoColor=white"> | compila y comprueba los paquetes | [tools/project.py](../tools/project.py) |
| <img alt="Docker" src="https://img.shields.io/badge/Docker-2496ED?style=for-the-badge&amp;logo=docker&amp;logoColor=white"> | compila los paquetes de Windows y Linux en cualquier ordenador | [tools/packaging/container](../tools/packaging/container) |
| <img alt="NSIS" src="https://img.shields.io/badge/NSIS-01B0F0?style=for-the-badge&amp;logo=nsis&amp;logoColor=white"> | el instalador de Windows en tres idiomas | [tools/packaging/installer.nsi](../tools/packaging/installer.nsi) |
| <img alt="MinGW-w64" src="https://img.shields.io/badge/MinGW--w64-4C6B8A?style=for-the-badge&amp;logo=mingww64&amp;logoColor=white"> | compila la versión de Windows en Linux | [tools/packaging/container/Dockerfile](../tools/packaging/container/Dockerfile) |
| <img alt="GitHub Actions" src="https://img.shields.io/badge/GitHub%20Actions-2088FF?style=for-the-badge&amp;logo=githubactions&amp;logoColor=white"> | comprueba cada cambio y publica las versiones | [.github/workflows](../.github/workflows) |

## Conviene saber

- Keyscribe no ve la ventana de destino: no detecta una tecla perdida ni una distribución equivocada. Comprueba el resultado.
- No admite emojis ni letras fuera de las dos distribuciones elegidas. El japonés y el chino no se pueden escribir así: allí una persona elige las palabras.
- La escritura real se ha probado en Ubuntu 24.04 con X11, salvo el coreano y el neerlandés, que solo se han calculado. En Windows y en una sesión concreta de Citrix todavía no está confirmada.
- Tras una actualización macOS puede volver a pedir el acceso.
- Úsalo donde esté permitida la entrada automática.

## Autor y licencias

© 2026 <a href="https://d9911.org/">Denis Gutsuliak</a>. El proyecto se distribuye bajo la <a href="../LICENSE">GNU GPL v3</a>. La fuente Onest tiene su propia licencia, <a href="../app/assets/fonts/OFL.txt">SIL OFL 1.1</a>. Los datos de teclado proceden de <a href="https://cldr.unicode.org/">Unicode CLDR</a> con la <a href="../app/assets/layouts/UNICODE-LICENSE.txt">licencia Unicode</a>.

¿Has encontrado un error? <a href="https://github.com/d9911/KeyScribe/issues/new/choose">Cuéntalo</a>.

<img alt="License GPL v3" src="https://img.shields.io/badge/License%20GPL%20v3-A42E2B?style=for-the-badge&amp;logo=gnu&amp;logoColor=white"> <img alt="SIL OFL font" src="https://img.shields.io/badge/SIL%20OFL%20font-4B5563?style=for-the-badge"> <img alt="Unicode licence" src="https://img.shields.io/badge/Unicode%20licence-5455FE?style=for-the-badge&amp;logo=unicode&amp;logoColor=white">
