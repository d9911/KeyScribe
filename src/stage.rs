//! The floating keyboard: a preview of the run in the chosen tempo and its live progress.
//! It only draws. Real key presses are sent by `desktop` alone.
use crate::{
    appearance::{self, bold, Palette},
    automation_ui::Mode,
    screen::demo_steps,
    App,
};
use eframe::egui::{
    self, pos2, vec2, Align2, Color32, FontId, Pos2, Rect, RichText, Sense, Stroke, StrokeKind, Ui,
};
use keyscribe::{
    cycle::Step,
    keyboard::{prepare_plan, Layout},
    motion::{next_path, Bounds, Motion, Point, SystemRandom},
    preview::{cycle_duration_ms, duration_label, shortcut_codes, Beat, Tempo, Timeline},
};
use std::{
    collections::hash_map::DefaultHasher,
    hash::{Hash, Hasher},
    time::{Duration, Instant},
};

const FRAME: Duration = Duration::from_millis(42); // at most 24 frames per second
const GLOW: f32 = 0.45;
const FLOAT: f32 = 0.8;
const LOOP_PAUSE_MS: u64 = 1200;
const KEY_ROWS: usize = 5;
const ROW_UNITS: f32 = 15.0;

struct Key {
    code: u16,
    /// Name of a service key; letters come from the current layout.
    name: &'static str,
    width: f32,
}

const fn key(code: u16) -> Key {
    wide(code, "", 1.0)
}

const fn wide(code: u16, name: &'static str, width: f32) -> Key {
    Key { code, name, width }
}

// PC set-1 codes, the same as in keyboard.rs. Every row is 15 units wide.
const KEYBOARD: [&[Key]; KEY_ROWS] = [
    &[
        key(0x29),
        key(0x02),
        key(0x03),
        key(0x04),
        key(0x05),
        key(0x06),
        key(0x07),
        key(0x08),
        key(0x09),
        key(0x0a),
        key(0x0b),
        key(0x0c),
        key(0x0d),
        wide(0x0e, "Back", 2.0),
    ],
    &[
        wide(0x0f, "Tab", 1.5),
        key(0x10),
        key(0x11),
        key(0x12),
        key(0x13),
        key(0x14),
        key(0x15),
        key(0x16),
        key(0x17),
        key(0x18),
        key(0x19),
        key(0x1a),
        key(0x1b),
        wide(0x2b, "", 1.5),
    ],
    &[
        wide(0x3a, "Caps", 1.75),
        key(0x1e),
        key(0x1f),
        key(0x20),
        key(0x21),
        key(0x22),
        key(0x23),
        key(0x24),
        key(0x25),
        key(0x26),
        key(0x27),
        key(0x28),
        wide(0x1c, "Enter", 2.25),
    ],
    &[
        wide(0x2a, "Shift", 2.25),
        key(0x2c),
        key(0x2d),
        key(0x2e),
        key(0x2f),
        key(0x30),
        key(0x31),
        key(0x32),
        key(0x33),
        key(0x34),
        key(0x35),
        wide(0x36, "Shift", 2.75),
    ],
    &[
        wide(0x1d, "Ctrl", 1.5),
        wide(0xe05b, "Win", 1.25),
        wide(0x38, "Alt", 1.25),
        wide(0x39, "", 7.0),
        wide(0xe038, "Alt", 1.25),
        wide(0xe05c, "Win", 1.25),
        wide(0xe01d, "Ctrl", 1.5),
    ],
];

/// European keyboards have one more key left of Z, Brazilian ones also right of the slash.
fn keyboard_row(row: usize, layout: Layout) -> Vec<Key> {
    let mut keys = Vec::new();
    for &Key { code, name, width } in KEYBOARD[row] {
        match code {
            0x2a if layout.has_key(0x56) => keys.extend([wide(code, name, 1.25), key(0x56)]),
            0x36 if layout.has_key(0x73) => keys.extend([key(0x73), wide(code, name, 1.75)]),
            _ => keys.push(wide(code, name, width)),
        }
    }
    keys
}

fn legend(key: &Key, layout: Layout) -> String {
    let Some(letter) = layout.legend(key.code).filter(|_| key.name.is_empty()) else {
        return key.name.to_owned();
    };
    if layout == Layout::Turkish && letter == 'i' {
        return "İ".into();
    }
    if letter == '₫' {
        return "đ".into(); // The bundled fonts have no sign of the dong.
    }
    let upper: String = letter.to_uppercase().collect();
    // ß has no single capital letter on a key.
    if upper.chars().count() == 1 {
        upper
    } else {
        letter.to_string()
    }
}

struct Flash {
    codes: Vec<u16>,
    character: Option<char>,
    at: Instant,
}

/// Mouse preview: a real trajectory of the chosen settings, scaled into the stage.
struct Trail {
    points: Vec<(Point, u64)>,
    from: Point,
    pause_ms: u64,
    started: Instant,
}

pub(crate) struct Stage {
    playing: bool,
    signature: u64,
    /// Steps of the cycle on the small screen: the user's own or an example.
    steps: Vec<Step>,
    demo: bool,
    step_started: Instant,
    timeline: Timeline,
    error: Option<String>,
    started: Instant,
    cursor: usize,
    position: Option<usize>,
    layout: Layout,
    flashes: Vec<Flash>,
    trail: Option<Trail>,
    was_running: bool,
    pub(crate) countdown: Option<u64>,
}

impl Default for Stage {
    fn default() -> Self {
        Self {
            playing: true,
            signature: 0,
            steps: Vec::new(),
            demo: false,
            step_started: Instant::now(),
            timeline: Timeline::default(),
            error: None,
            started: Instant::now(),
            cursor: 0,
            position: None,
            layout: Layout::Us,
            flashes: Vec::new(),
            trail: None,
            was_running: false,
            countdown: None,
        }
    }
}

impl Stage {
    fn restart(&mut self, layout: Layout) {
        self.started = Instant::now();
        self.cursor = 0;
        self.position = None;
        self.layout = layout;
    }

    fn flash(&mut self, codes: Vec<u16>, character: Option<char>) {
        self.flashes.push(Flash {
            codes,
            character,
            at: Instant::now(),
        });
    }

    pub(crate) fn steps(&self) -> &[Step] {
        &self.steps
    }

    /// Current step of the cycle.
    pub(crate) fn step(&self) -> Option<usize> {
        self.position
    }

    pub(crate) fn step_age(&self) -> f32 {
        self.step_started.elapsed().as_secs_f32()
    }

    pub(crate) fn count_down(&mut self, seconds: u64) {
        if self.countdown != Some(seconds) {
            self.countdown = Some(seconds);
            // The remaining seconds light up on the digit row.
            let codes = seconds
                .to_string()
                .bytes()
                .map(|digit| match digit {
                    b'0' => 0x0b,
                    _ => u16::from(digit - b'0') + 1,
                })
                .collect();
            self.flash(codes, None);
        }
    }

    fn play_beat(&mut self, beat: &Beat, switch_codes: &[u16]) {
        match beat {
            Beat::Type {
                index,
                character,
                stroke,
            } => {
                self.position = Some(*index);
                let mut codes = vec![stroke.windows];
                if stroke.shift {
                    codes.push(0x2a);
                }
                if stroke.altgr {
                    codes.push(0xe038);
                }
                self.flash(codes, (!character.is_whitespace()).then_some(*character));
            }
            Beat::Part(stroke) => {
                let mut codes = vec![stroke.windows];
                if stroke.shift {
                    codes.push(0x2a);
                }
                if stroke.altgr {
                    codes.push(0xe038);
                }
                self.flash(codes, None);
            }
            Beat::Switch(layout) => {
                self.layout = *layout;
                self.flash(switch_codes.to_vec(), None);
            }
            Beat::Step(index) => {
                self.position = Some(*index);
                self.step_started = Instant::now();
                if let Some(Step::Press(shortcut)) = self.steps.get(*index) {
                    self.flash(shortcut_codes(*shortcut), None);
                }
            }
        }
    }
}

impl App {
    fn tempo(&self) -> Tempo {
        Tempo {
            hold_ms: self.hold_ms,
            interval_ms: self.interval_ms,
            switch_delay_ms: self.switch_delay_ms,
        }
    }

    fn refresh_timeline(&mut self, running: bool) {
        let tempo = self.tempo();
        let setup = &self.typing_setup;
        // An unknown language is not an error yet, so the preview starts from the first one.
        let initial = setup.initial_layout.unwrap_or(setup.layouts[0]);
        let steps = &self.automation.cycle.steps;
        // A list of waits shows nothing, so an example plays until there is a visible step.
        let demo = match self.automation.mode {
            Mode::Text => self.text.is_empty(),
            Mode::Mouse => false,
            Mode::Cycle => !running && steps.iter().all(|step| matches!(step, Step::Wait(_))),
        };
        let mut hasher = DefaultHasher::new();
        self.automation.mode.hash(&mut hasher);
        (tempo.hold_ms, tempo.interval_ms, tempo.switch_delay_ms).hash(&mut hasher);
        match self.automation.mode {
            Mode::Text => {
                self.text.hash(&mut hasher);
                (setup.initial_layout, setup.layouts, self.auto_switch).hash(&mut hasher);
                shortcut_codes(self.typing_setup.shortcut).hash(&mut hasher);
            }
            Mode::Cycle => (demo, format!("{steps:?}")).hash(&mut hasher),
            Mode::Mouse => (
                self.automation.motion.radius_x,
                self.automation.motion.radius_y,
            )
                .hash(&mut hasher),
        }
        let signature = hasher.finish();
        if signature == self.stage.signature {
            return;
        }
        self.stage.signature = signature;
        self.stage.demo = demo;
        self.stage.error = None;
        self.stage.trail = None;
        self.stage.timeline = Timeline::default();
        match self.automation.mode {
            Mode::Text => {
                let sample = setup.layouts.map(Layout::sample).join(" ");
                let text = if demo { &sample } else { &self.text };
                let switching = self.auto_switch || demo || setup.initial_layout.is_none();
                match prepare_plan(text, initial, setup.second(initial, switching)) {
                    Ok(plan) => {
                        self.stage.timeline = Timeline::text(text, &plan, setup.shortcut, tempo)
                    }
                    Err(error) => self.stage.error = Some(error.to_string()),
                }
            }
            Mode::Cycle => {
                self.stage.steps = if demo { demo_steps() } else { steps.clone() };
                self.stage.timeline = Timeline::cycle(&self.stage.steps);
            }
            Mode::Mouse => {}
        }
        self.stage.restart(initial);
    }

    /// Move the preview along its own clock, or follow the counters of a real run.
    fn advance_stage(&mut self, ctx: &egui::Context, running: bool) {
        let setup = &self.typing_setup;
        let initial = setup.initial_layout.unwrap_or(setup.layouts[0]);
        if running != self.stage.was_running {
            self.stage.was_running = running;
            self.stage.countdown = None;
            self.stage.restart(initial);
        }
        let focused = ctx.input(|input| input.focused);
        let switch_codes = shortcut_codes(self.typing_setup.shortcut);
        let step_count = self.automation.cycle.steps.len();
        let timeline = std::mem::take(&mut self.stage.timeline);
        if running {
            if self.sent > 0 {
                self.stage.countdown = None;
            }
            match self.automation.mode {
                Mode::Text => {
                    let mut typed = self.stage.position.map_or(0, |index| index + 1);
                    // Never replay a long backlog after the window was hidden.
                    let skip_to = self.sent.saturating_sub(3);
                    while typed < self.sent {
                        let Some((_, beat)) = timeline.beats.get(self.stage.cursor) else {
                            break;
                        };
                        self.stage.cursor += 1;
                        if let Beat::Type { index, .. } = beat {
                            typed = index + 1;
                            if typed <= skip_to {
                                self.stage.position = Some(*index);
                                continue;
                            }
                        }
                        self.stage.play_beat(beat, &switch_codes);
                    }
                }
                Mode::Cycle if step_count > 0 && self.sent > self.stage.cursor => {
                    self.stage.cursor = self.sent;
                    let step = Beat::Step((self.sent - 1) % step_count);
                    self.stage.play_beat(&step, &switch_codes);
                }
                _ => {}
            }
        } else if self.stage.playing && focused {
            let elapsed = self.stage.started.elapsed().as_millis() as u64;
            while let Some((at, beat)) = timeline.beats.get(self.stage.cursor) {
                if *at > elapsed {
                    break;
                }
                self.stage.cursor += 1;
                // After a pause of the window only the latest beats are shown.
                if elapsed - at < 400 || self.stage.cursor == timeline.beats.len() {
                    self.stage.play_beat(beat, &switch_codes);
                }
            }
            if elapsed > timeline.total_ms + LOOP_PAUSE_MS {
                self.stage.restart(initial);
            }
        }
        self.stage.timeline = timeline;
        self.stage
            .flashes
            .retain(|flash| flash.at.elapsed().as_secs_f32() < FLOAT);
        if (self.stage.playing && focused) || running || !self.stage.flashes.is_empty() {
            ctx.request_repaint_after(FRAME);
        }
    }

    pub(crate) fn show_stage(&mut self, ui: &mut Ui, running: bool) {
        self.refresh_timeline(running);
        self.advance_stage(ui.ctx(), running);
        let width = ui.available_width();
        if width >= 760.0 {
            let visual = (width * 0.56).min(620.0);
            ui.horizontal_top(|ui| {
                ui.spacing_mut().item_spacing.x = 0.0;
                ui.vertical(|ui| {
                    ui.set_width(width - visual - 28.0);
                    self.show_summary(ui, running);
                });
                ui.add_space(28.0);
                ui.vertical(|ui| {
                    ui.set_width(visual);
                    self.show_visual(ui, running);
                });
            });
        } else {
            self.show_summary(ui, running);
            ui.add_space(8.0);
            self.show_visual(ui, running);
        }
    }

    fn show_summary(&mut self, ui: &mut Ui, running: bool) {
        let p = appearance::palette(ui);
        let (title, caption) = match self.automation.mode {
            Mode::Text => (
                "Вставь текст, клавиши наберут сами",
                "Настрой раскладки, нажми запуск и выбери нужное окно.",
            ),
            Mode::Mouse => (
                "Курсор гуляет сам, но не дальше границ",
                "Точки, изгибы и паузы каждый раз новые.",
            ),
            Mode::Cycle => (
                "Собери шаги один раз, повторяй сколько нужно",
                "Клавиши, клики и паузы выполняются по порядку.",
            ),
        };
        ui.add_space(4.0);
        ui.label(
            RichText::new(title)
                .font(bold(27.0))
                .line_height(Some(34.0)),
        );
        ui.label(RichText::new(caption).color(p.muted));
        ui.add_space(12.0);
        if let Some(seconds) = self.stage.countdown.filter(|_| running) {
            ui.horizontal(|ui| {
                ui.spacing_mut().item_spacing.x = 16.0;
                ui.label(RichText::new(seconds.to_string()).font(bold(52.0)));
                ui.label(
                    RichText::new("Выбери окно, в которое\nнужно отправить действия")
                        .color(p.muted),
                );
            });
            return;
        }
        let countdown = self.countdown * 1000;
        let stats = match self.automation.mode {
            Mode::Text => {
                let (length, time, switches) = if self.text.is_empty() {
                    (0, "—".into(), 0)
                } else {
                    (
                        self.stage.timeline.characters.len(),
                        duration_label(countdown + self.stage.timeline.total_ms),
                        self.stage.timeline.switches,
                    )
                };
                [
                    ("Нажатий", length.to_string()),
                    ("Займёт около", time),
                    ("Смен языка", switches.to_string()),
                ]
            }
            Mode::Mouse => {
                let motion = &self.automation.motion;
                [
                    (
                        "Область",
                        format!("{} × {}", motion.radius_x * 2, motion.radius_y * 2),
                    ),
                    (
                        "Длительность",
                        if motion.until_stopped {
                            "до остановки".into()
                        } else {
                            duration_label(motion.seconds * 1000)
                        },
                    ),
                    (
                        "Паузы, с",
                        format!(
                            "{:.1}–{:.1}",
                            motion.min_pause_ms as f32 / 1000.0,
                            motion.max_pause_ms as f32 / 1000.0
                        )
                        .replace('.', ","),
                    ),
                ]
            }
            Mode::Cycle => {
                let cycle = &self.automation.cycle;
                [
                    ("Шагов", cycle.steps.len().to_string()),
                    ("Повторов", cycle.repetitions.to_string()),
                    (
                        "Займёт около",
                        duration_label(countdown + cycle_duration_ms(cycle, self.tempo())),
                    ),
                ]
            }
        };
        if let Some(error) = &self.stage.error {
            ui.label(RichText::new(error).color(ui.visuals().error_fg_color));
            return;
        }
        ui.horizontal_wrapped(|ui| {
            ui.spacing_mut().item_spacing.x = 26.0;
            for (label, value) in stats {
                ui.vertical(|ui| {
                    ui.spacing_mut().item_spacing.y = 2.0;
                    ui.label(RichText::new(value).font(bold(21.0)));
                    ui.label(RichText::new(label).size(13.0).color(p.muted));
                });
            }
        });
    }

    fn show_visual(&mut self, ui: &mut Ui, running: bool) {
        let p = appearance::palette(ui);
        ui.spacing_mut().item_spacing = vec2(10.0, 8.0);
        match self.automation.mode {
            Mode::Text => self.show_ribbon(ui),
            Mode::Cycle => {
                self.show_steps(ui);
                self.show_screen(ui, running);
            }
            Mode::Mouse => {}
        }
        if self.automation.mode == Mode::Mouse {
            self.show_trail(ui, running);
        } else {
            self.show_keyboard(ui);
        }
        ui.horizontal(|ui| {
            if running {
                ui.label(RichText::new("Идёт выполнение").size(13.0).color(p.muted));
                return;
            }
            let label = if self.stage.playing {
                "Пауза показа"
            } else {
                "Включить показ"
            };
            if ui
                .add(egui::Button::new(RichText::new(label).size(13.0)).fill(p.surface))
                .clicked()
            {
                self.stage.playing = !self.stage.playing;
                self.stage.trail = None;
                let setup = &self.typing_setup;
                self.stage
                    .restart(setup.initial_layout.unwrap_or(setup.layouts[0]));
            }
            ui.label(
                RichText::new(if self.stage.demo && self.automation.mode == Mode::Cycle {
                    "Пример. Свои шаги добавь ниже."
                } else if self.stage.demo {
                    "Пример. В окна ничего не отправляется."
                } else {
                    "Только показ. В окна ничего не отправляется."
                })
                .size(13.0)
                .color(p.muted),
            );
        });
    }

    /// Text around the current character: typed, current, upcoming.
    fn show_ribbon(&self, ui: &mut Ui) {
        let p = appearance::palette(ui);
        let (rect, _) = ui.allocate_exact_size(vec2(ui.available_width(), 34.0), Sense::hover());
        let painter = ui.painter().with_clip_rect(rect);
        painter.rect_filled(rect, 12, p.surface);
        let font = FontId::monospace(16.0);
        let advance = painter
            .layout_no_wrap("0".into(), font.clone(), p.ink)
            .size()
            .x;
        let visible = ((rect.width() - 24.0) / advance) as usize;
        let characters = &self.stage.timeline.characters;
        let current = self.stage.position;
        let first = current.map_or(0, |index| index.saturating_sub(visible / 3));
        let mut left = rect.left() + 12.0;
        for (index, character) in characters.iter().enumerate().skip(first).take(visible) {
            // Korean syllables are twice as wide as Latin letters.
            let width = if ('\u{1100}'..='\u{d7ff}').contains(character) && *character > '\u{3000}'
            {
                advance * 1.8
            } else {
                advance
            };
            let center = pos2(left + width / 2.0, rect.center().y);
            left += width;
            let color = match current {
                Some(current) if index == current => {
                    painter.rect_filled(
                        Rect::from_center_size(center, vec2(width + 4.0, 24.0)),
                        6,
                        p.lime,
                    );
                    p.on_lime
                }
                Some(current) if index < current => p.ink,
                _ => p.muted,
            };
            let shown = match character {
                '\n' => '¶',
                '\t' => '→',
                other => *other,
            };
            painter.text(center, Align2::CENTER_CENTER, shown, font.clone(), color);
        }
    }

    fn show_steps(&self, ui: &mut Ui) {
        let p = appearance::palette(ui);
        let (rect, _) = ui.allocate_exact_size(vec2(ui.available_width(), 34.0), Sense::hover());
        let painter = ui.painter().with_clip_rect(rect);
        let steps = &self.stage.steps;
        let current = self.stage.position.unwrap_or(0);
        let mut left = rect.left();
        // Keep the previous step visible, so the order is readable.
        for (index, step) in steps.iter().enumerate().skip(current.saturating_sub(1)) {
            if left > rect.right() {
                break;
            }
            let active = self.stage.position == Some(index);
            let color = if active { p.on_lime } else { p.ink };
            let galley = painter.layout_no_wrap(step_label(step), bold(13.0), color);
            let chip = Rect::from_min_size(
                pos2(left, rect.top()),
                vec2(galley.size().x + 26.0, rect.height()),
            );
            painter.rect_filled(chip, 12, if active { p.lime } else { p.surface });
            painter.galley(chip.center() - galley.size() / 2.0, galley, color);
            left = chip.right() + 8.0;
        }
    }

    fn show_keyboard(&self, ui: &mut Ui) {
        let p = appearance::palette(ui);
        let width = ui.available_width();
        let unit = width / ROW_UNITS;
        let cycle = self.automation.mode == Mode::Cycle;
        // The small screen above needs the height in the cycle mode.
        let pitch = (unit * 0.94).min(if cycle { 27.0 } else { 38.0 });
        let (rect, response) =
            ui.allocate_exact_size(vec2(width, pitch * KEY_ROWS as f32 + 6.0), Sense::hover());
        response.widget_info(|| {
            egui::WidgetInfo::labeled(
                egui::WidgetType::Image,
                true,
                format!("Клавиатура, раскладка: {}", self.stage.layout.name()),
            )
        });
        let painter = ui.painter();
        let mut bubbles: Vec<(Pos2, char, f32)> = Vec::new();
        for row in 0..KEY_ROWS {
            let mut left = rect.left();
            for key in &keyboard_row(row, self.stage.layout) {
                let (mut glow, mut sunk) = (0.0_f32, false);
                for flash in &self.stage.flashes {
                    if !flash.codes.contains(&key.code) {
                        continue;
                    }
                    let age = flash.at.elapsed().as_secs_f32();
                    glow = glow.max(1.0 - (age / GLOW).min(1.0));
                    sunk |= age < 0.09;
                    if let Some(character) = flash.character.filter(|_| flash.codes[0] == key.code)
                    {
                        let top = pos2(
                            left + unit * key.width / 2.0,
                            rect.top() + row as f32 * pitch,
                        );
                        bubbles.push((top, character, (age / FLOAT).min(1.0)));
                    }
                }
                let cap = Rect::from_min_size(
                    pos2(left + 2.0, rect.top() + row as f32 * pitch + 2.0),
                    vec2(unit * key.width - 4.0, pitch - 7.0),
                );
                paint_key(painter, cap, key, self.stage.layout, glow, sunk, p);
                left += unit * key.width;
            }
        }
        // The typed letter leaves its key and dissolves above it.
        let foreground = ui.ctx().layer_painter(egui::LayerId::new(
            egui::Order::Middle,
            egui::Id::new("typed-letters"),
        ));
        let foreground = foreground.with_clip_rect(ui.clip_rect());
        for (from, character, progress) in bubbles {
            let eased = 1.0 - (1.0 - progress).powi(3);
            let alpha = (1.0 - progress).powf(1.4);
            let center = from - vec2(0.0, 8.0 + 34.0 * eased);
            foreground.circle_filled(center, 12.0, p.lime.gamma_multiply(alpha));
            foreground.text(
                center,
                Align2::CENTER_CENTER,
                character,
                bold(14.0),
                p.on_lime.gamma_multiply(alpha),
            );
        }
    }

    fn show_trail(&mut self, ui: &mut Ui, running: bool) {
        let p = appearance::palette(ui);
        let (rect, response) =
            ui.allocate_exact_size(vec2(ui.available_width(), 228.0), Sense::hover());
        response.widget_info(|| {
            egui::WidgetInfo::labeled(
                egui::WidgetType::Image,
                true,
                "Пример движения курсора внутри выбранной области",
            )
        });
        let motion = self.automation.motion.clone();
        let (radius_x, radius_y) = (motion.radius_x, motion.radius_y);
        let scale = ((rect.width() - 16.0) / (radius_x * 2) as f32)
            .min((rect.height() - 16.0) / (radius_y * 2) as f32);
        let area = Rect::from_center_size(
            rect.center(),
            vec2(radius_x as f32, radius_y as f32) * 2.0 * scale,
        );
        let painter = ui.painter();
        painter.add(appearance::lift(p).as_shape(area, 18));
        painter.rect_filled(area, 18, p.surface);
        if running {
            self.stage.trail = None;
        } else {
            self.advance_trail(&motion);
        }
        let Some(trail) = &self.stage.trail else {
            painter.text(
                area.center(),
                Align2::CENTER_CENTER,
                if running {
                    "Курсор движется в выбранном окне"
                } else {
                    "Показ на паузе"
                },
                FontId::proportional(14.0),
                p.muted,
            );
            return;
        };
        let place = |point: Point| {
            pos2(
                area.left() + 10.0 + point.x as f32 / (radius_x * 2) as f32 * (area.width() - 20.0),
                area.top() + 10.0 + point.y as f32 / (radius_y * 2) as f32 * (area.height() - 20.0),
            )
        };
        let painter = painter.with_clip_rect(rect);
        let elapsed = trail.started.elapsed().as_millis() as u64;
        let mut at = 0;
        let line = mix(p.surface, p.accent, 0.55);
        let mut head = place(trail.from);
        for (point, delay) in &trail.points {
            let next = place(*point);
            let reached = if elapsed >= at + delay {
                1.0
            } else {
                (elapsed.saturating_sub(at)) as f32 / (*delay).max(1) as f32
            };
            let end = head + (next - head) * reached.min(1.0);
            painter.line_segment([head, end], Stroke::new(3.0_f32, line));
            head = end;
            at += delay;
            if elapsed < at {
                break;
            }
        }
        painter.circle_filled(place(trail.from), 5.0, p.mint);
        paint_pointer(&painter, head, 22.0, p.lime, p.ink);
    }

    fn advance_trail(&mut self, motion: &Motion) {
        if !self.stage.playing {
            return;
        }
        let bounds = Bounds {
            left: 0,
            top: 0,
            right: motion.radius_x * 2,
            bottom: motion.radius_y * 2,
        };
        let from = match &self.stage.trail {
            Some(trail) => {
                let travel: u64 = trail.points.iter().map(|(_, ms)| ms).sum();
                if (trail.started.elapsed().as_millis() as u64) < travel + trail.pause_ms {
                    return;
                }
                trail.points.last().map_or(trail.from, |(point, _)| *point)
            }
            None => Point {
                x: motion.radius_x,
                y: motion.radius_y,
            },
        };
        self.stage.trail = next_path(motion, bounds, from, &mut SystemRandom)
            .ok()
            .map(|path| Trail {
                points: path.points,
                from,
                pause_ms: path.pause_ms,
                started: Instant::now(),
            });
    }
}

pub(crate) fn step_label(step: &Step) -> String {
    match step {
        Step::Wait(ms) => format!("Пауза {ms} мс"),
        Step::Move { x, y } => format!("Мышь {x}, {y}"),
        Step::Click { x, y, double, .. } => {
            format!(
                "{} {x}, {y}",
                if *double {
                    "Два клика"
                } else {
                    "Клик"
                }
            )
        }
        Step::Press(shortcut) => {
            let mut parts: Vec<String> = [
                (shortcut.control, "Ctrl"),
                (shortcut.alt, "Alt"),
                (shortcut.shift, "Shift"),
                (shortcut.meta, "Win"),
            ]
            .into_iter()
            .filter(|(enabled, _)| *enabled)
            .map(|(_, name)| name.to_owned())
            .collect();
            parts.extend(shortcut.trigger.map(|trigger| trigger.to_string()));
            parts.join(" + ")
        }
    }
}

pub(crate) fn mix(from: Color32, to: Color32, amount: f32) -> Color32 {
    from.lerp_to_gamma(to, amount.clamp(0.0, 1.0))
}

fn paint_key(
    painter: &egui::Painter,
    cap: Rect,
    key: &Key,
    layout: Layout,
    glow: f32,
    sunk: bool,
    p: Palette,
) {
    let depth = if sunk { 1.0 } else { 3.0 };
    let face = cap.translate(vec2(0.0, 3.0 - depth));
    // The side of the key: a second plate below the face.
    painter.rect_filled(
        cap.translate(vec2(0.0, 3.0)),
        8,
        mix(p.border, p.accent, glow * 0.6),
    );
    painter.rect(
        face,
        8,
        mix(p.surface, p.lime, glow),
        Stroke::new(1.0_f32, mix(p.border, p.lime, glow)),
        StrokeKind::Inside,
    );
    let label = legend(key, layout);
    let long = !key.name.is_empty();
    let color = mix(if long { p.muted } else { p.ink }, p.on_lime, glow);
    painter.text(
        face.center(),
        Align2::CENTER_CENTER,
        label,
        if long {
            FontId::proportional(11.0_f32.min(cap.height() * 0.55))
        } else {
            bold(14.0_f32.min(cap.height() * 0.7))
        },
        color,
    );
}

pub(crate) fn paint_pointer(
    painter: &egui::Painter,
    tip: Pos2,
    size: f32,
    fill: Color32,
    outline: Color32,
) {
    let at = |x: f32, y: f32| tip + vec2(x, y) * size;
    // Two convex halves, because the painter fills only convex polygons.
    for half in [
        vec![at(0.0, 0.0), at(0.76, 0.52), at(0.36, 0.58)],
        vec![at(0.0, 0.0), at(0.36, 0.58), at(0.1, 0.92)],
    ] {
        painter.add(egui::Shape::convex_polygon(half, fill, Stroke::NONE));
    }
    painter.add(egui::Shape::closed_line(
        vec![at(0.0, 0.0), at(0.76, 0.52), at(0.36, 0.58), at(0.1, 0.92)],
        Stroke::new(1.6_f32, outline),
    ));
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn keyboard_rows_are_equal_and_every_typed_key_is_drawn() {
        for layout in Layout::ALL {
            let rows: Vec<Vec<Key>> = (0..KEY_ROWS).map(|row| keyboard_row(row, layout)).collect();
            for row in &rows {
                let units: f32 = row.iter().map(|key| key.width).sum();
                assert!((units - ROW_UNITS).abs() < 0.001, "{layout:?}");
            }
            let typed = keyscribe::keyboard::prepare(layout.sample(), layout).expect("sample");
            for stroke in typed {
                assert!(
                    rows.iter().flatten().any(|key| key.code == stroke.windows),
                    "{layout:?}"
                );
            }
        }
    }

    #[test]
    fn legends_follow_the_layout() {
        let shown = |code, layout| legend(&key(code), layout);
        assert_eq!(shown(0x10, Layout::Us), "Q");
        assert_eq!(shown(0x10, Layout::Russian), "Й");
        assert_eq!(shown(0x10, Layout::French), "A");
        assert_eq!(shown(0x0c, Layout::German), "ß");
        assert_eq!(shown(0x17, Layout::Turkish), "I");
        assert_eq!(shown(0x28, Layout::Turkish), "İ");
    }
}
