#![cfg_attr(target_os = "windows", windows_subsystem = "windows")]

#[cfg(not(any(target_os = "macos", target_os = "windows", target_os = "linux")))]
compile_error!("Keyscribe supports macOS, Windows and Linux/X11");

mod installer_lock;
#[cfg(target_os = "linux")]
mod linux_input;

mod appearance;
mod automation_ui;
mod desktop;
mod guidance;
mod manual;

mod permissions;
mod permissions_ui;
mod screen;
mod sidebar;
mod stage;
mod typing_setup;
mod update;
mod workspace_ui;

use automation_ui::{AutomationUi, Mode};
use desktop::{Job, Session, Status, Timing};
use eframe::egui;
use global_hotkey::{
    hotkey::{Code, HotKey, Modifiers},
    GlobalHotKeyEvent, GlobalHotKeyManager, HotKeyState,
};
use keyscribe::cycle::Step;
use keyscribe::keyboard::{prepare_plan, Action};
use keyscribe::shortcut::{Trigger, CAPTURE_LABEL, STOP_LABEL};
use std::{
    sync::{
        atomic::{AtomicBool, Ordering},
        Arc,
    },
    time::{Duration, Instant},
};
use typing_setup::TypingSetup;
const STOP_HOTKEY_COUNT: usize = if cfg!(target_os = "linux") { 8 } else { 4 };

/// With "Ctrl+Shift switches the layout" XKB turns the second modifier into a group switch,
/// so Ctrl+Shift+F12 reaches the grab with a single modifier. These variants catch it.
/// They are registered only during a run and do not take keys from other applications.
fn run_only_stop_hotkeys() -> Vec<HotKey> {
    if !cfg!(target_os = "linux") {
        return Vec::new();
    }
    [Modifiers::CONTROL, Modifiers::SHIFT]
        .into_iter()
        .flat_map(|modifier| [Code::F12, Code::Pause].map(|code| HotKey::new(Some(modifier), code)))
        .collect()
}

fn main() -> eframe::Result {
    let _installation_lock = installer_lock::acquire("local.keyscribe.desktop")
        .map_err(|error| eframe::Error::AppCreation(Box::new(error)))?;
    eframe::run_native(
        "Keyscribe",
        eframe::NativeOptions {
            // macOS: the content continues under a transparent title bar.
            // Other systems ignore these three settings.
            viewport: egui::ViewportBuilder::default()
                .with_fullsize_content_view(true)
                .with_titlebar_shown(false)
                .with_title_shown(false)
                .with_icon(appearance::app_icon())
                .with_inner_size([1240.0, 900.0])
                .with_min_inner_size([800.0, 680.0]),
            ..Default::default()
        },
        Box::new(|cc| Ok(Box::new(App::new(cc)))),
    )
}

struct App {
    brand_icon: egui::TextureHandle,
    theme: appearance::Theme,
    permissions: permissions::Permissions,
    automation: AutomationUi,
    text: String,
    typing_setup: TypingSetup,
    auto_switch: bool,
    countdown: u64,
    interval_ms: u64,
    hold_ms: u64,
    switch_delay_ms: u64,
    ready: bool,
    stage: stage::Stage,
    design_prompt: sidebar::DesignPrompt,
    updater: update::Updater,
    guidance: guidance::Guidance,
    manual: manual::Manual,
    cancel: Arc<AtomicBool>,
    focused: Arc<AtomicBool>,
    session: Option<Session>,
    status: String,
    sent: usize,
    total: usize,
    progress_caption: &'static str,
    capture_signal: Arc<AtomicBool>,
    capture_hotkey: HotKey,
    capture_error: Option<String>,
    stop_hotkeys: [HotKey; STOP_HOTKEY_COUNT],
    run_hotkeys: Vec<HotKey>,
    hotkeys: Option<GlobalHotKeyManager>,
    hotkey_error: Option<String>,
}

impl App {
    fn new(cc: &eframe::CreationContext<'_>) -> Self {
        let theme = if cc.egui_ctx.style().visuals.dark_mode {
            appearance::Theme::Dark
        } else {
            appearance::Theme::Light
        };
        appearance::install_fonts(&cc.egui_ctx);
        theme.apply(&cc.egui_ctx);
        let icon = appearance::app_icon();
        let brand_icon = cc.egui_ctx.load_texture(
            "keyscribe-brand",
            egui::ColorImage::from_rgba_unmultiplied(
                [icon.width as usize, icon.height as usize],
                &icon.rgba,
            ),
            egui::TextureOptions::LINEAR,
        );
        let cancel = Arc::new(AtomicBool::new(false));
        let (primary, extra) = if cfg!(target_os = "linux") {
            (Modifiers::CONTROL | Modifiers::SHIFT, Modifiers::ALT)
        } else {
            (Modifiers::CONTROL | Modifiers::ALT, Modifiers::SHIFT)
        };
        let hotkey = HotKey::new(Some(primary), Code::F12);
        let stop_hotkeys = [
            hotkey,
            HotKey::new(Some(primary | extra), Code::F12),
            HotKey::new(Some(primary | Modifiers::META), Code::F12),
            HotKey::new(Some(primary | extra | Modifiers::META), Code::F12),
            #[cfg(target_os = "linux")]
            HotKey::new(Some(primary), Code::Pause),
            #[cfg(target_os = "linux")]
            HotKey::new(Some(primary | extra), Code::Pause),
            #[cfg(target_os = "linux")]
            HotKey::new(Some(primary | Modifiers::META), Code::Pause),
            #[cfg(target_os = "linux")]
            HotKey::new(Some(primary | extra | Modifiers::META), Code::Pause),
        ];
        let stop_ids: Vec<u32> = stop_hotkeys
            .into_iter()
            .chain(run_only_stop_hotkeys())
            .map(|hotkey| hotkey.id())
            .collect();
        let capture_hotkey = HotKey::new(Some(primary), Code::F11);
        let capture_signal = Arc::new(AtomicBool::new(false));
        let callback_capture = Arc::clone(&capture_signal);
        let worker_cancel = Arc::clone(&cancel);
        let ctx = cc.egui_ctx.clone();
        GlobalHotKeyEvent::set_event_handler(Some(move |event: GlobalHotKeyEvent| {
            if stop_ids.contains(&event.id) && event.state == HotKeyState::Pressed {
                worker_cancel.store(true, Ordering::SeqCst);
                ctx.request_repaint();
            } else if event.id == capture_hotkey.id() && event.state == HotKeyState::Pressed {
                callback_capture.store(true, Ordering::SeqCst);
                ctx.request_repaint();
            }
        }));
        let manager = GlobalHotKeyManager::new().and_then(|manager| {
            for (index, hotkey) in stop_hotkeys.iter().enumerate() {
                if let Err(error) = manager.register(*hotkey) {
                    for previous in &stop_hotkeys[..index] {
                        let _ = manager.unregister(*previous);
                    }
                    return Err(error);
                }
            }
            Ok(manager)
        });
        let (hotkeys, hotkey_error) = match manager {
            Ok(manager) => (Some(manager), None),
            Err(error) => (None, Some(format!("Не удалось включить {STOP_LABEL}: {error}. Закрой другой экземпляр Keyscribe или приложение, занявшее сочетание, и перезапусти Keyscribe."))),
        };
        let capture_error = hotkeys.as_ref().and_then(|manager| manager.register(capture_hotkey).err().map(|error| format!("Не удалось включить захват {CAPTURE_LABEL}: {error}. Координаты можно ввести вручную.")));
        Self {
            brand_icon,
            theme,
            permissions: permissions::Permissions::default(),
            automation: AutomationUi::default(),
            text: String::new(),
            typing_setup: TypingSetup::default(),
            auto_switch: true,
            countdown: 5,
            interval_ms: 100,
            hold_ms: 25,
            switch_delay_ms: 400,
            ready: false,
            stage: stage::Stage::default(),
            design_prompt: sidebar::DesignPrompt::default(),
            updater: update::Updater::default(),
            guidance: guidance::Guidance::default(),
            manual: manual::Manual::default(),
            cancel,
            focused: Arc::new(AtomicBool::new(true)),
            session: None,
            status: {
                #[cfg(target_os = "linux")]
                {
                    linux_input::ensure_session()
                        .err()
                        .unwrap_or_else(|| "Готово к вводу текста · X11".into())
                }
                #[cfg(not(target_os = "linux"))]
                {
                    "Готово к вводу текста".into()
                }
            },
            sent: 0,
            total: 0,
            progress_caption: "Отправлено нажатий",
            capture_signal,
            capture_hotkey,
            capture_error,
            stop_hotkeys,
            run_hotkeys: Vec::new(),
            hotkeys,
            hotkey_error,
        }
    }

    fn start(&mut self) {
        #[cfg(target_os = "linux")]
        if let Err(message) = linux_input::ensure_session() {
            self.status = message;
            return;
        }
        self.permissions.refresh();
        if !self.permissions.can_start() {
            self.permissions.dialog_open = true;
            self.ready = false;
            self.guidance.point_to(Some(guidance::Field::Permissions));
            return;
        }
        if let Some(field) = self.next_required_field() {
            self.guidance.point_to(Some(field));
            self.status = "Заполни подсвеченный блок, затем нажми запуск ещё раз.".into();
            return;
        }
        self.guidance.point_to(None);
        let job = match self.automation.mode {
            Mode::Text => {
                let layout = match self.typing_setup.validate_text(self.auto_switch) {
                    Ok(layout) => layout,
                    Err(error) => {
                        self.status = error.into();
                        return;
                    }
                };
                let actions = match prepare_plan(
                    &self.text,
                    layout,
                    self.typing_setup.second(layout, self.auto_switch),
                ) {
                    Ok(strokes) => strokes,
                    Err(error) => {
                        self.status = error.to_string();
                        return;
                    }
                };
                if actions.is_empty() {
                    return;
                }
                self.total = actions
                    .iter()
                    .filter(|action| matches!(action, Action::Key(_)))
                    .count();
                self.progress_caption = "Отправлено нажатий";
                Job::Text {
                    actions,
                    shortcut: self.typing_setup.shortcut,
                }
            }
            Mode::Cycle => {
                if let Err(error) = self.typing_setup.validate_context() {
                    self.status = error.into();
                    return;
                }
                if let Err(error) = self.automation.cycle.validate() {
                    self.status = error;
                    return;
                }
                self.total = self.automation.cycle.total_steps();
                self.progress_caption = "Выполнено шагов";
                Job::Cycle(self.automation.cycle.clone())
            }
            Mode::Mouse => {
                if let Err(error) = self.automation.motion.validate() {
                    self.status = error;
                    return;
                }
                self.total = if self.automation.motion.until_stopped {
                    0
                } else {
                    self.automation.motion.seconds as usize
                };
                self.progress_caption = "Прошло секунд";
                Job::Motion(self.automation.motion.clone())
            }
        };
        self.sent = 0;
        self.automation.capture_target = None;
        self.automation.capture_deadline = None;
        self.cancel.store(false, Ordering::SeqCst);
        self.register_run_hotkeys();
        match Session::start(
            job,
            Timing {
                countdown: self.countdown,
                interval_ms: self.interval_ms,
                hold_ms: self.hold_ms,
                switch_delay_ms: self.switch_delay_ms,
            },
            Arc::clone(&self.cancel),
            Arc::clone(&self.focused),
        ) {
            Ok(session) => {
                self.session = Some(session);
                self.status = "Проверка доступа к управлению…".into();
            }
            Err(error) => {
                self.unregister_run_hotkeys();
                self.status = format!("Не удалось запустить ввод: {error}");
                self.ready = false;
                if self.automation.mode != Mode::Mouse {
                    self.typing_setup.require_current_language();
                }
            }
        }
    }

    fn register_run_hotkeys(&mut self) {
        // A cycle that presses F12 itself must not stop on its own step.
        let own_step = self.automation.mode == Mode::Cycle
            && self.automation.cycle.steps.iter().any(|step| {
                matches!(step, Step::Press(shortcut) if shortcut.trigger == Some(Trigger::Function(12)))
            });
        if let (Some(manager), false) = (&self.hotkeys, own_step) {
            self.run_hotkeys = run_only_stop_hotkeys()
                .into_iter()
                .filter(|hotkey| manager.register(*hotkey).is_ok())
                .collect();
        }
    }

    fn unregister_run_hotkeys(&mut self) {
        if let Some(manager) = &self.hotkeys {
            for hotkey in self.run_hotkeys.drain(..) {
                let _ = manager.unregister(hotkey);
            }
        }
    }

    fn update_status(&mut self) {
        let Some(session) = self.session.as_mut() else {
            return;
        };
        // Join before draining the final messages, so completion cannot race the receiver.
        let finished = session.is_finished();
        let join_error = if finished {
            session.finish().err()
        } else {
            None
        };
        for status in session.receiver.try_iter() {
            match status {
                Status::Countdown(seconds) => {
                    self.stage.count_down(seconds);
                    self.status = format!("Начало через {seconds} с — выбери целевое окно")
                }
                Status::Switching(layout) => {
                    self.status = format!("Переключаю язык: {}…", layout.name());
                }
                Status::Typing(sent) => {
                    self.sent = sent;
                    self.status = "Отправка клавиш…".into();
                }
                Status::Completed(sent) => {
                    self.sent = sent;
                    self.status = "Клавиши отправлены. Сверь результат в Citrix.".into();
                }
                Status::Stopped(sent) => {
                    self.sent = sent;
                    self.status =
                        "Остановлено. Перед повтором проверь уже выполненные действия.".into();
                }
                Status::Failed(error) => self.status = error,
                Status::AccessDenied(error) => {
                    self.permissions.refresh();
                    self.permissions.dialog_open = true;
                    self.permissions.notice = Some(error.clone());
                    self.status = error;
                }
                Status::Activity {
                    completed,
                    total,
                    message,
                } => {
                    self.sent = completed;
                    self.total = total;
                    self.status = message;
                }
                Status::Finished { completed, message } => {
                    self.sent = completed;
                    self.status = message;
                }
            }
        }
        if let Some(error) = join_error {
            self.status = error;
        }
        if finished {
            self.unregister_run_hotkeys();
            self.session = None;
            self.ready = false;
            if self.automation.mode != Mode::Mouse {
                self.typing_setup.require_current_language();
            }
        }
    }
}

impl eframe::App for App {
    fn update(&mut self, ctx: &egui::Context, _: &mut eframe::Frame) {
        let focused = ctx.input(|i| i.viewport().focused.unwrap_or(true));
        let was_focused = self.focused.swap(focused, Ordering::SeqCst);
        if self.permissions.poll(focused && !was_focused) {
            self.ready = false;
            if !self.permissions.can_start() {
                self.cancel.store(true, Ordering::SeqCst);
                self.automation.capture_deadline = None;
                self.automation.capture_target = None;
                self.typing_setup.require_current_language();
            }
        }
        if cfg!(target_os = "macos") {
            ctx.request_repaint_after(Duration::from_secs(1));
        }
        if ctx.input(|i| i.viewport().close_requested() || i.key_pressed(egui::Key::Escape)) {
            self.cancel.store(true, Ordering::SeqCst);
        }
        self.update_status();
        let timed_capture = self
            .automation
            .capture_deadline
            .is_some_and(|deadline| Instant::now() >= deadline);
        if (self.capture_signal.swap(false, Ordering::SeqCst) || timed_capture)
            && self.session.is_none()
            && self.permissions.can_start()
        {
            self.automation.capture_deadline = None;
            match desktop::cursor_position()
                .and_then(|(x, y)| self.automation.capture(x, y).map(|()| (x, y)))
            {
                Ok((x, y)) => {
                    self.ready = false;
                    self.status =
                        format!("Координаты записаны: X={x}, Y={y}. Проверь шаг перед запуском.");
                }
                Err(error) => self.status = error,
            }
        }
        let running = self.session.is_some();
        if running || self.automation.capture_deadline.is_some() {
            ctx.request_repaint_after(Duration::from_millis(25));
        }
        self.show_workspace(ctx, running);
        self.show_permissions_dialog(ctx);
        self.show_manual(ctx);
    }
}

impl Drop for App {
    fn drop(&mut self) {
        self.cancel.store(true, Ordering::SeqCst);
        // Release synthetic keys before unregistering the emergency shortcut.
        self.session.take();
        self.unregister_run_hotkeys();
        if let Some(manager) = &self.hotkeys {
            let _ = manager.unregister(self.capture_hotkey);
            for hotkey in self.stop_hotkeys {
                let _ = manager.unregister(hotkey);
            }
        }
    }
}
