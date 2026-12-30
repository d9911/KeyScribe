# Guía de Keyscribe

[English](GUIDE.md) · [Русский](GUIDE.ru.md) · [Español](GUIDE.es.md) · [README](README.es.md)

En Linux la parada de emergencia es **Ctrl+Shift+F12** o **Ctrl+Shift+Pause**, y las coordenadas se capturan con **Ctrl+Shift+F11**. Úsalos donde la guía diga Ctrl+Alt+F12 o Ctrl+Alt+F11.

## Paso a paso

Los mismos dibujos se abren en la aplicación con el botón **Инструкция**. El ejemplo escribe «Hello! ¡Hola, señor!» en inglés y español.

### Acceso en macOS 27.3 y posteriores

1. Pulsa **Доступ…** en la columna izquierda y después **Открыть настройки**. En System & App Protection Override pulsa **+** y elige Keyscribe.

   <img src="screenshots/guide-access-1.png" alt="" width="560">

2. Elige **Override System Protections**, no Choose Apps.

   <img src="screenshots/guide-access-2.png" alt="" width="560">

3. Pulsa OK en cada punto, después Allow y escribe la contraseña del Mac. Keyscribe debe mostrar **Готово**.

   <img src="screenshots/guide-access-3.png" alt="" width="560">

### Escribir

1. Elige dónde se ejecuta Keyscribe, los dos idiomas de la ventana de destino, el que está activo ahora y el atajo que los cambia.

   <img src="screenshots/guide-languages.png" alt="" width="560">

2. Pega el texto, marca la casilla y pulsa **Начать набор**.

   <img src="screenshots/guide-start.png" alt="" width="560">

3. Durante la cuenta atrás haz clic en el campo donde necesitas el texto. Después no toques nada.

   <img src="screenshots/guide-target.png" alt="" width="560">

### Ciclo

1. Añade pasos con **Добавить шаг**, toma el punto del clic con **Захват через 3 с** e indica las repeticiones. La pantalla pequeña reproduce el escenario.

   <img src="screenshots/guide-cycle.png" alt="" width="560">

## Distribuciones

Keyscribe conoce estas distribuciones de Windows: inglés US y UK, ruso, ucraniano, español (España y Latinoamérica), francés, alemán, italiano, portugués (Portugal y Brasil), polaco (programadores), neerlandés, turco Q, checo, sueco, noruego, danés, finés, griego, húngaro, rumano (Standard), vietnamita, tailandés y coreano. La ventana de destino necesita la distribución de Windows con el mismo nombre; en las de macOS algunos signos están en otro sitio. Para el vietnamita elige la distribución Vietnamese, no Telex. Para el coreano activa antes el modo 한 del método de entrada. Una letra con acento puede necesitar dos pulsaciones, por eso ese texto va un poco más lento.

## Inicio rápido

Si falta una opción obligatoria, al pulsar iniciar se desplaza la vista hasta ella
y aparece un borde rojo redondeado con una explicación. El borde pulsa tres veces
y permanece hasta completar el campo; después señala la siguiente opción pendiente.
Continuar en el diálogo de permisos también señala el siguiente paso. Completar
los campos nunca inicia acciones automáticamente.

1. Abre la aplicación instalada.
2. Pega el texto en Keyscribe con Cmd+V o Ctrl+V.
3. Selecciona **dónde se ejecuta Keyscribe**: macOS / Citrix desde Mac o Windows /
   Citrix desde Windows. El perfil Mac propone **Control+Option+Space** y Windows
   **Win+Space**; también hay **Ctrl+Win+Space**, Alt+Shift, Ctrl+Shift y atajos
   personalizados. Comprueba el atajo dentro de tu sesión remota.
   Después elige las **dos distribuciones de Windows dentro de Citrix** y marca la
   que está activa allí ahora. Para texto mixto, activa el cambio automático y
   configura la combinación que cambia el idioma dentro de la sesión remota.
4. Selecciona la misma distribución en Citrix y desactiva Bloq Mayús. Desactiva
   la sangría automática, el cierre de paréntesis y las comillas inteligentes
   del editor si necesitas conservar el texto exacto.
5. Marca la confirmación, pulsa **Начать набор** (Iniciar escritura) y selecciona
   el campo de destino antes de terminar la cuenta atrás. No mantengas pulsados
   modificadores ni cambies de ventana durante la escritura.
6. Detén con **Ctrl+Alt+F12**, el botón de parada o regresando a Keyscribe.
   En Mac: Control+Option+F12; añade Fn si F12 controla funciones multimedia.
   Comprueba lo ya escrito antes de volver a empezar: no hay reanudación automática.

Valores iniciales: cuenta atrás de 5 segundos, pulsación de 25 ms, pausa entre
teclas de 100 ms y pausa tras cambiar de idioma de 400 ms. Son ajustables por separado.

## Distribuciones y caracteres

El cambio automático requiere **exactamente dos distribuciones remotas**,
las mismas que has elegido en Keyscribe. Indica la distribución inicial correcta antes
de cada ejecución. El atajo debe alternar entre ambas, no seleccionar siempre
un único idioma. Puedes elegir Control+Option+Space, Win+Space, Ctrl+Win+Space,
Alt+Shift, Ctrl+Shift o combinar
Ctrl/Alt/Shift/Win con Space, un número o F1–F12. Desactiva el cambio automático
si vas a usar una sola distribución.

Se conserva el idioma actual para caracteres que puede producir. Tras terminar
o cancelar, la distribución queda en su último estado; compruébala antes de
otra ejecución. Aumenta la pausa de cambio si la sesión necesita más tiempo.

El entorno y el idioma empiezan sin seleccionar; el texto y los ciclos requieren
ambos. Después de ejecutar, cancelar o fallar el inicio de sesión, debes indicar
el idioma de nuevo. Cambiar el entorno borra el idioma y aplica el atajo de ese
perfil. Los perfiles no cambian los ajustes del sistema ni añaden compatibilidad
con las distribuciones de macOS: la ventana de destino necesita las de Windows.

Cada salto de línea se envía como Enter, incluido el salto final. CRLF y CR
aislado se convierten en un solo Enter. No se añade un Enter extra. Tab es una
tecla real: puede cambiar de campo o activar el autocompletado. Usa espacios para
la sangría si el editor interpreta Tab de otra forma.

Todo el texto se valida antes de empezar. Los caracteres no admitidos, como emoji,
espacios inseparables y letras de otros alfabetos, generan un error con línea y
columna; no se sustituyen silenciosamente. No se admite Unicode arbitrario.
El contador muestra teclas de texto enviadas, sin contar los atajos de idioma;
no confirma su recepción en el destino.

Prueba el [ejemplo mixto](../app/samples/mixed.txt), [inglés](../app/samples/us.txt) o
[ruso](../app/samples/ru.txt) en un editor remoto vacío antes de una ejecución larga.
Comprueba mayúsculas, signos, espacios, Enter, cambio de idioma y parada de emergencia.

## Movimiento aleatorio del ratón

Abre **Движение мыши** (Ratón aleatorio). Ajusta los radios X/Y (5–2000 unidades
de coordenadas), las pausas y la duración, o elige continuar hasta detenerlo.
Valores iniciales: radios 120/80, pausas de 200–1800 ms y temporizador de 60 segundos.

La zona se fija alrededor del cursor al terminar la cuenta atrás: sitúalo dentro
del área deseada antes de empezar. Esta versión admite la pantalla principal
y limita la zona a sus bordes. Este modo no hace clics. Si mueves el cursor fuera
de la zona, se detiene al comprobarlo antes del siguiente movimiento; volver a
Keyscribe también lo detiene.

El generador del sistema operativo elige nuevos destinos, dos puntos de control,
duraciones de 250–1400 ms y pausas. No hay una trayectoria grabada; la selección
aleatoria no garantiza que todos los movimientos sean únicos.

## Ciclos de acciones

Abre **Цикл действий** (Ciclo de acciones) y añade pasos:

- **Teclas:** Enter, Tab, Escape, Backspace, Delete, flechas, Home/End,
  PageUp/PageDown, Space, A–Z, números y F1–F12, con Ctrl/Alt/Shift/Win opcionales.
- **Clic:** X/Y de la pantalla principal, botón izquierdo/derecho/central, simple o doble.
- **Movimiento:** desplazamiento a coordenadas concretas.
- **Espera:** entre 10 ms y una hora.

Puedes reordenar, duplicar y borrar pasos. Se admiten hasta 200 pasos y 1–10000
repeticiones, con una pausa independiente entre repeticiones. Para capturar
coordenadas, activa el botón **Ctrl+Alt+F11** del paso, apunta al destino en la
ventana externa y pulsa ese atajo. También puedes usar **Захват через 3 с**
(Capturar en 3 segundos) y situar el cursor antes de terminar el temporizador.
Las coordenadas se pueden introducir a mano. En Mac, las teclas F pueden requerir Fn.

Comprueba una repetición antes de aumentar la cantidad. Todos los pasos y las
coordenadas se validan antes de la primera acción. Ctrl+Alt+F11/F12 están reservados.
Las letras representan teclas físicas US y dependen de la distribución activa
en el destino; no usan el cambio automático del modo de texto.

Todos los modos comparten la cuenta atrás, **Ctrl+Alt+F12**, el botón de parada
y la parada al volver a Keyscribe. Solo se ejecuta un modo a la vez. No se repiten
acciones automáticamente tras un error o cancelación. El contador muestra acciones
enviadas, no tareas cerradas con éxito. No se reconoce la pantalla ni el resultado
de las operaciones: añade las esperas necesarias. Los ajustes y el ciclo se
mantienen únicamente hasta cerrar la aplicación.

## Citrix en Mac

Selecciona **Keyboard input mode → Scancode**. Para este modo Citrix recomienda
**Don't sync** en la sincronización de distribuciones. Elige el idioma inicial
dentro de la sesión y vuelve a conectarte tras cambiar estas preferencias.
El modo Automatic puede seleccionar Unicode y procesar las distribuciones de otra forma.

Para Win+Space, activa el envío de Windows logo key mediante **Command (right)**:
Keyscribe envía Win como Command derecho en Mac. Comprueba que el atajo cambia
el idioma remoto y no el del ordenador local. Las opciones pueden variar en
clientes de navegador y otras versiones de Citrix.

Fuentes: [Teclado de Citrix](https://docs.citrix.com/us/en/citrix-workspace-app-for-mac/devices/keyboard.html),
[Idiomas y distribuciones de Windows](https://support.microsoft.com/en-us/windows/hardware/input-devices/manage-the-language-and-keyboard-input-layout-settings-in-windows).

**No se ha verificado la exactitud completa en una sesión concreta de Citrix.**
Keyscribe no lee la pantalla remota ni detecta eventos perdidos, una distribución
incorrecta, el cambio a otra ventana externa o transformaciones del editor.
Comprueba también la parada global en Citrix a pantalla completa. Si faltan
caracteres, aumenta las pausas y la duración de pulsación.

## Acceso de macOS

**macOS 27.3 y posteriores.** Abre Ajustes del Sistema → Privacy & Security → System & App Protection Override. Si Keyscribe ya está en la lista, selecciónalo y pulsa −. Pulsa +, elige Keyscribe en Applications y después el botón gris **Override System Protections**. Confirma cada punto con OK, pulsa Allow y escribe la contraseña del Mac. Con **Choose Apps** macOS indica que hay acceso, pero descarta las pulsaciones, por eso Keyscribe no lo acepta. El resto describe versiones anteriores, donde el permiso se llama Accesibilidad.

Sin permiso macOS aparece un diálogo bloqueante. Comprueba Accesibilidad y abre
una conexión de Enigo sin enviar eventos; la app no exige otro permiso de envío.
Tiene botones para solicitar acceso, abrir ajustes, comprobar de
nuevo y mostrar la copia actual en Finder. Activa Keyscribe en **Ajustes del
Sistema → Privacidad y seguridad → Accesibilidad**. Se comprueba automáticamente,
al regresar y antes de iniciar. Continuar vuelve a comprobar el acceso; si falta,
el diálogo permanece abierto y resalta el bloque de permisos. Nunca inicia acciones automáticamente. Puedes abrirlo de nuevo desde
**Доступ…** en la columna izquierda. Revocar el permiso cancela la tarea activa.
Si macOS no muestra otra solicitud, abre los ajustes con el botón del diálogo.

Cierra Keyscribe antes de recompilar: el script no sustituye una app en ejecución.
Si el acceso falla después de mover o recompilar aunque el interruptor esté activo,
pulsa **Сбросить старое разрешение…** en el diálogo y confirma. Keyscribe registra
su ubicación actual en LaunchServices y ejecuta únicamente
`/usr/bin/tccutil reset Accessibility local.keyscribe.desktop`. No cambia permisos
de otras aplicaciones. Solicita acceso de nuevo y abre los ajustes. Activa la copia
actual y reiníciala; si falta la entrada, añade su `.app` con `+`. El diálogo muestra
la ruta y el botón de Finder. También puedes eliminar la entrada antigua y añadir
la actual manualmente. El restablecimiento exige confirmación explícita y nunca
concede acceso automáticamente. Con
`cargo run`, el permiso puede pertenecer al terminal o al ejecutable; para el uso
habitual abre el `.app` desde una ubicación estable. El requisito de la firma ad
hoc predeterminada depende del hash y puede cambiar al recompilar. Si dispones
de un certificado estable, usa `KEYSCRIBE_SIGNING_IDENTITY="nombre del certificado" make build`.
Cambiar el certificado también puede requerir un permiso nuevo. No se realiza
la notarización de Apple. Fuentes: [solicitud de Accesibilidad de Apple](https://developer.apple.com/documentation/applicationservices/1459186-axisprocesstrustedwithoptions),
[identidad de firma de Apple](https://developer.apple.com/documentation/technotes/tn3127-inside-code-signing-requirements).
