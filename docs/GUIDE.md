# Keyscribe guide

[English](GUIDE.md) · [Русский](GUIDE.ru.md) · [Español](GUIDE.es.md) · [README](../README.md)

On Linux the emergency stop is **Ctrl+Shift+F12** or **Ctrl+Shift+Pause**, and coordinates are captured with **Ctrl+Shift+F11**. Use them wherever this guide says Ctrl+Alt+F12 or Ctrl+Alt+F11.

## Step by step

The same pictures open in the application with the **Инструкция** button. The example types “Hello! ¡Hola, señor!” in English and Spanish.

### Access on macOS 27.3 and newer

1. Press **Доступ…** in the left column, then **Открыть настройки**. In System & App Protection Override press **+** and choose Keyscribe.

   <img src="screenshots/guide-access-1.png" alt="" width="560">

2. Choose **Override System Protections**, not Choose Apps.

   <img src="screenshots/guide-access-2.png" alt="" width="560">

3. Press OK for every item, then Allow, and enter the Mac password. Keyscribe has to show **Готово**.

   <img src="screenshots/guide-access-3.png" alt="" width="560">

### Typing

1. Choose where Keyscribe runs, the two languages of the target window, the one active there now, and the shortcut that switches them.

   <img src="screenshots/guide-languages.png" alt="" width="560">

2. Paste the text, tick the check and press **Начать набор**.

   <img src="screenshots/guide-start.png" alt="" width="560">

3. During the countdown click the field where the text is needed. Do not touch anything after that.

   <img src="screenshots/guide-target.png" alt="" width="560">

### Cycle

1. Add steps with **Добавить шаг**, take the point of a click with **Захват через 3 с**, set the number of repetitions. The small screen above plays the scenario.

   <img src="screenshots/guide-cycle.png" alt="" width="560">

## Layouts

Keyscribe knows these Windows layouts: English US and UK, Russian, Ukrainian, Spanish (Spain and Latin America), French, German, Italian, Portuguese (Portugal and Brazil), Polish (Programmers), Dutch, Turkish Q, Czech, Swedish, Norwegian, Danish, Finnish, Greek, Hungarian, Romanian (Standard), Vietnamese, Thai and Korean. The target window needs the Windows layout of the same name; the layouts of macOS have other places for some signs. For Vietnamese choose the Vietnamese layout, not Telex. For Korean switch the input method to 한 before the start. Accents take two presses, so the text goes a little slower.

## Quick start

If a required choice is missing, clicking a start button scrolls to it and shows
a rounded red outline with an explanation. The outline pulses three times, then
stays visible until the field is completed. Guidance moves to the next missing
choice. Continue in the access dialog also points to the next setup step.
Completing the fields never starts input automatically.

1. Open the installed application.
2. Paste text into the Keyscribe editor using Cmd+V or Ctrl+V.
3. Select **where Keyscribe runs**: macOS / Citrix from Mac or Windows / Citrix
   from Windows. The Mac profile suggests **Control+Option+Space**, Windows
   **Win+Space**; **Ctrl+Win+Space**, Alt+Shift, Ctrl+Shift and custom shortcuts
   remain available. Verify the shortcut inside your remote session.
   Then choose the **two layouts of the remote Windows session** and mark the one
   that is active there now. For mixed text, leave automatic switching enabled
   and configure the combination that switches languages inside Citrix.
4. Select the same layout in Citrix and turn Caps Lock off. Disable editor
   auto-indent, automatic bracket pairing and smart quotes when exact text is required.
5. Confirm the checkbox, click **Начать набор** (Start typing), then click the
   target field before the countdown ends. Do not hold modifiers or change target
   windows while typing.
6. Stop with **Ctrl+Alt+F12**, the Stop button or by returning to Keyscribe.
   On Mac use Control+Option+F12, adding Fn if F12 controls media functions.
   Check the already typed fragment before restarting; there is no automatic resume.

Defaults: a 5-second countdown, 25 ms key hold, 100 ms between keys and 400 ms
after switching layout. All four delays can be adjusted in the UI.

## Keyboard layouts and characters

Automatic switching requires **exactly two remote layouts**, the same
two that are chosen in Keyscribe. Select the correct initial layout before each run.
The configured shortcut must toggle between these layouts, rather than always
selecting one fixed language. Choose Control+Option+Space, Win+Space,
Ctrl+Win+Space, Alt+Shift, Ctrl+Shift or combine
Ctrl/Alt/Shift/Win with Space, a digit or F1–F12. For one layout only, disable
automatic switching.

Characters available in the current layout are typed without switching. After a
run or cancellation, the remote layout is left in its last state; check it again
before the next run. Increase the layout-switch delay if the remote session needs
more time to process a change.

Environment and language start unselected; text and cycles cannot start without
both. After execution, cancellation or a session startup error, select the current
language again. Changing environment clears the language and applies that profile's
shortcut preset. Profiles do not change system settings or add support for the
layouts of macOS: the target window needs Windows layouts.

Every line break becomes a real Enter, including a trailing line break. CRLF and
lone CR each become one Enter. No extra Enter is appended. Tab is a real Tab:
the target may change focus or trigger completion. Use spaces for indentation if
the target editor handles Tab differently.

The complete input is validated before typing. Unsupported characters, including
emoji, non-breaking spaces and letters outside these layouts, produce an error
with the line and column; they are never silently replaced. Arbitrary Unicode is
not supported. The progress counter counts sent text keys, excluding layout
shortcuts; it does not confirm receipt by the remote application.

Try the [mixed example](../app/samples/mixed.txt), [US example](../app/samples/us.txt) or
[Russian example](../app/samples/ru.txt) in an empty remote text editor before a long run.
Check case, punctuation, whitespace, Enter, layout switching and emergency stop.

## Random mouse movement

Open **Движение мыши** (Random mouse). Set X/Y radii (5–2000 coordinate units),
the pause range and a duration, or choose to run until manually stopped. Defaults
are radii of 120/80, pauses of 200–1800 ms and a 60-second timer.

The region is anchored around the cursor at the end of the countdown: place it
inside the desired target area before then. This version supports the primary
display and clips the region to its bounds. This mode never clicks. Moving the
cursor outside the region stops playback when checked before the next movement;
returning focus to Keyscribe also stops it.

OS randomness supplies fresh targets, two curve control points, a travel time
of 250–1400 ms and a pause. There is no prerecorded path; random selection does
not guarantee that every movement is unique.

## Repeating action cycles

Open **Цикл действий** (Action cycle) and add steps:

- **Keys:** Enter, Tab, Escape, Backspace, Delete, arrows, Home/End, PageUp/PageDown,
  Space, A–Z, digits and F1–F12, optionally with Ctrl/Alt/Shift/Win.
- **Click:** primary-display X/Y, left/right/middle button, single or double click.
- **Mouse move:** move to specific coordinates.
- **Wait:** 10 ms to one hour.

Reorder, duplicate or delete steps. A cycle supports up to 200 steps and 1–10000
repetitions, with a separate delay between repetitions. To capture coordinates,
arm the chosen step's **Ctrl+Alt+F11** button, point at the target in the external
window and press that shortcut. Alternatively, click **Захват через 3 с** (Capture
in 3 seconds) and place the cursor before the timer ends. Manual X/Y entry is
also available. Physical F-keys may require Fn on Mac.

Verify one repetition before increasing the count. All steps and coordinates are
validated before the first action. Ctrl+Alt+F11/F12 are reserved. Letters in a
cycle are physical US keys interpreted using the target's current layout; the
text mode's automatic language switching does not apply to them.

All modes share the countdown, **Ctrl+Alt+F12**, Stop button and stop-on-return
behavior; only one mode runs at a time. No action is retried automatically after
failure or cancellation. Progress counts sent actions, not successful task
closures. There is no screen recognition or waiting for application results:
include the necessary wait steps. Settings and the cycle currently last only
until the application closes.

## Citrix on Mac

Set **Keyboard input mode → Scancode**. For this mode, Citrix recommends
**Don't sync** for keyboard layout synchronization. Select the initial layout
inside the session and reconnect after changing these preferences. Automatic
input mode may select Unicode and handle layouts differently.

For Win+Space, enable sending the Windows logo key using **Command (right)** in
Citrix: Keyscribe sends Win as right Command on Mac. Verify that your configured
combination changes the remote layout rather than the local computer's layout.
Browser clients and other Citrix versions may expose different preferences.

Sources: [Citrix keyboard settings](https://docs.citrix.com/us/en/citrix-workspace-app-for-mac/devices/keyboard.html),
[Windows language and layout settings](https://support.microsoft.com/en-us/windows/hardware/input-devices/manage-the-language-and-keyboard-input-layout-settings-in-windows).

**End-to-end accuracy in a specific Citrix session is unverified.** Keyscribe
cannot read the remote screen or detect dropped events, an incorrect layout,
focus moving to another external window or editor transformations. Emergency stop
also needs checking in your fullscreen Citrix session. Increase the inter-key and
hold delays if characters are lost.

## macOS access

**macOS 27.3 and newer.** Open System Settings → Privacy & Security → System & App Protection Override. If Keyscribe is already listed, select it and press −. Press +, choose Keyscribe in Applications, then the grey button **Override System Protections**. Confirm every item with OK, press Allow and enter the Mac password. With **Choose Apps** macOS reports access but drops the key presses, so Keyscribe does not accept it. The rest of this section describes older versions, where the permission is called Accessibility.

Missing macOS access opens a blocking dialog. It checks Accessibility and opens
an Enigo connection without posting events; no separate event-posting permission
is required by the app. It offers **Запросить доступ** (Request), **Открыть настройки**
(Open settings), **Проверить ещё раз** (Recheck) and **Показать в Finder** (Reveal
the current app). Enable Keyscribe in **System Settings → Privacy & Security →
Accessibility**. Status refreshes automatically, on return to the app and before
starting. Continue rechecks access; if denied, the dialog stays open and highlights
the permission block. It never starts a job automatically. Reopen the dialog using **Доступ…** in the left column.
Revoking access cancels the active job. macOS may suppress repeated system
prompts; use Open settings in that case.

Close Keyscribe before rebuilding: the build script refuses to replace a running
app. If access fails after moving or rebuilding despite an enabled switch, select
**Сбросить старое разрешение…** in the dialog and confirm. Keyscribe registers its
current path with LaunchServices, then runs only
`/usr/bin/tccutil reset Accessibility local.keyscribe.desktop`. Other applications'
permissions are unchanged. It requests access again and opens settings. Enable the
current copy and relaunch; if missing, add its `.app` using `+`. The dialog shows
the path and a Finder button. Alternatively, remove the old entry and add the
current app manually. Reset requires explicit confirmation and never grants access
automatically. With
`cargo run`, permission may belong to the terminal or binary; for regular use,
launch the `.app` from a stable location. The default ad hoc signing requirement
is tied to the code hash and may change after rebuilding. With an existing stable
certificate, use `KEYSCRIBE_SIGNING_IDENTITY="certificate name" make build`.
Changing the certificate may also require fresh consent. Apple notarization is
not performed. Sources: [Apple Accessibility prompt](https://developer.apple.com/documentation/applicationservices/1459186-axisprocesstrustedwithoptions),
[Apple code identity](https://developer.apple.com/documentation/technotes/tn3127-inside-code-signing-requirements).
