//! Left column: brand, modes, theme, emergency stop and the footer.
use crate::{
    appearance::{self, bold, Palette, Theme},
    automation_ui::Mode,
    stage::paint_pointer,
    update::{self, State},
    App,
};
use eframe::egui::{self, pos2, vec2, Align2, Color32, FontId, Rect, RichText, Sense, Stroke};
use keyscribe::keyboard::Layout;
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

const AUTHOR_URL: &str = "https://d9911.org/";
const FIRST_YEAR: u64 = 2026;
const WIDTH: f32 = 248.0;
const MARGIN: i8 = 18;

/// Unmarked shortcut of the owner: two quick presses on the footer icon copy the design description.
#[derive(Default)]
pub(crate) struct DesignPrompt {
    pressed: Option<Instant>,
    copied: Option<Instant>,
}

impl DesignPrompt {
    const GAP: Duration = Duration::from_millis(600);
    const VISIBLE: Duration = Duration::from_secs(3);

    /// Returns true on the second of two quick presses.
    fn press(&mut self, now: Instant) -> bool {
        let second = self
            .pressed
            .take()
            .is_some_and(|before| now.duration_since(before) < Self::GAP);
        if !second {
            self.pressed = Some(now);
        }
        second
    }
}

impl App {
    pub(crate) fn show_sidebar(&mut self, ctx: &egui::Context, running: bool) {
        let p = self.theme.palette();
        egui::SidePanel::left("navigation")
            .resizable(false)
            .show_separator_line(false)
            .exact_width(WIDTH)
            .frame(egui::Frame::new().fill(p.surface).inner_margin(MARGIN))
            .show(ctx, |ui| {
                let strip = appearance::title_strip(ctx);
                if strip > 0.0 {
                    crate::workspace_ui::drag_window(ui, strip - f32::from(MARGIN));
                    // The window buttons stand here.
                    ui.add_space(strip - 6.0);
                }
                ui.horizontal(|ui| {
                    ui.add(egui::Image::new(&self.brand_icon).fit_to_exact_size(vec2(42.0, 42.0)));
                    ui.vertical(|ui| {
                        ui.spacing_mut().item_spacing.y = 1.0;
                        ui.label(RichText::new("Keyscribe").font(bold(20.0)));
                        ui.label(RichText::new("Меньше рутины").size(13.0).color(p.muted));
                    });
                });
                ui.add_space(16.0);
                ui.add_enabled_ui(!running, |ui| {
                    ui.spacing_mut().item_spacing.y = 6.0;
                    let [first, second] = self.typing_setup.layouts.map(Layout::short);
                    let languages = format!("Языки {first} и {second}");
                    for (mode, title, caption) in [
                        (Mode::Text, "Набор текста", languages.as_str()),
                        (Mode::Mouse, "Движение мыши", "Случайные траектории"),
                        (Mode::Cycle, "Цикл действий", "Клавиши, клики, паузы"),
                    ] {
                        let active = self.automation.mode == mode;
                        if nav_item(ui, p, mode, title, caption, active).clicked() && !active {
                            self.select_mode(mode);
                        }
                    }
                });
                egui::TopBottomPanel::bottom("sidebar-bottom")
                    .show_separator_line(false)
                    .frame(egui::Frame::new())
                    .show_inside(ui, |ui| {
                        ui.label(RichText::new("Быстрая остановка").font(bold(13.5)));
                        for shortcut in crate::STOP_LABEL.split('\n') {
                            appearance::keycaps(ui, shortcut);
                        }
                        ui.label(
                            RichText::new("Возврат в это окно тоже останавливает.")
                                .size(12.5)
                                .color(p.muted),
                        );
                        ui.add_space(8.0);
                        self.show_help_buttons(ui, running);
                        self.show_theme_choice(ui, p);
                        self.show_updates(ui, p, running);
                        self.show_footer(ui, p);
                    });
            });
    }

    fn select_mode(&mut self, mode: Mode) {
        self.automation.mode = mode;
        self.ready = false;
        self.guidance.point_to(None);
        self.automation.capture_target = None;
        self.automation.capture_deadline = None;
        self.sent = 0;
        self.total = 0;
        self.status = match mode {
            Mode::Text => "Готово к вводу текста",
            Mode::Mouse => "Готово к движению мыши",
            Mode::Cycle => "Готово к выполнению сценария",
        }
        .into();
    }

    fn show_help_buttons(&mut self, ui: &mut egui::Ui, running: bool) {
        ui.add_enabled_ui(!running, |ui| {
            ui.horizontal(|ui| {
                ui.spacing_mut().item_spacing.x = 8.0;
                ui.spacing_mut().button_padding.x = 6.0;
                let mac = cfg!(target_os = "macos");
                let columns = if mac { 2.0 } else { 1.0 };
                let size = vec2(
                    (ui.available_width() - 8.0 * (columns - 1.0)) / columns,
                    36.0,
                );
                if ui
                    .add(egui::Button::new("Инструкция").min_size(size))
                    .clicked()
                {
                    self.manual.open_first();
                }
                if !mac {
                    return;
                }
                let label = if self.permissions.access.allowed() {
                    "Доступ ✓"
                } else {
                    "Доступ…"
                };
                if ui
                    .add(egui::Button::new(label).min_size(size))
                    .on_hover_text("Разрешение macOS на управление клавиатурой и мышью")
                    .clicked()
                {
                    self.permissions.refresh();
                    self.permissions.dialog_open = true;
                    self.ready = false;
                }
            });
        });
    }

    fn show_theme_choice(&mut self, ui: &mut egui::Ui, p: Palette) {
        let previous = self.theme;
        egui::Frame::new()
            .fill(p.soft)
            .corner_radius(14)
            .inner_margin(4)
            .show(ui, |ui| {
                ui.horizontal(|ui| {
                    ui.spacing_mut().item_spacing.x = 4.0;
                    let width = (ui.available_width() - 4.0) / 2.0;
                    for (theme, label) in [(Theme::Light, "Светлая"), (Theme::Dark, "Тёмная")]
                    {
                        let active = self.theme == theme;
                        let text = RichText::new(label).font(bold(13.5)).color(if active {
                            p.on_lime
                        } else {
                            p.muted
                        });
                        let button = egui::Button::selectable(active, text)
                            .corner_radius(11)
                            .min_size(vec2(width, 34.0));
                        if ui.add(button).clicked() {
                            self.theme = theme;
                        }
                    }
                });
            });
        if previous != self.theme {
            self.theme.apply(ui.ctx());
        }
    }

    fn show_updates(&mut self, ui: &mut egui::Ui, p: Palette, running: bool) {
        self.updater.poll();
        if self.updater.busy() {
            ui.ctx().request_repaint_after(Duration::from_millis(100));
        }
        let note = |ui: &mut egui::Ui, text: &str| {
            ui.label(RichText::new(text).size(12.5).color(p.muted));
        };
        let action = |ui: &mut egui::Ui, label: String| {
            let text = RichText::new(label).font(bold(13.5)).color(p.on_lime);
            let button = egui::Button::new(text)
                .fill(p.lime)
                .corner_radius(18)
                .min_size(vec2(ui.available_width(), 36.0));
            ui.add_enabled(!running, button).clicked()
        };
        match self.updater.state.clone() {
            State::Checking => note(ui, "Проверяю обновления…"),
            State::Downloading(percent) => note(ui, &format!("Загружаю обновление: {percent}%")),
            State::Available(release) => {
                if action(ui, format!("Скачать версию {}", release.version)) {
                    self.updater.download(release);
                }
            }
            State::Ready(path) => {
                note(
                    ui,
                    "Откроется установщик, а Keyscribe закроется. Текст не сохранится.",
                );
                if action(ui, "Установить".into()) {
                    match update::open_installer(&path) {
                        Ok(()) => ui.ctx().send_viewport_cmd(egui::ViewportCommand::Close),
                        Err(error) => self.updater.state = State::Failed(error),
                    }
                }
            }
            state @ (State::Idle | State::Current | State::Failed(_)) => {
                if let State::Failed(error) = &state {
                    note(ui, error);
                }
                ui.horizontal(|ui| {
                    note(ui, concat!("Версия ", env!("CARGO_PKG_VERSION")));
                    ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                        let label = if state == State::Current {
                            "Новее нет"
                        } else {
                            "Обновления"
                        };
                        let button = egui::Button::new(RichText::new(label).size(12.5));
                        if ui
                            .add_enabled(!running, button)
                            .on_hover_text("Проверить новую версию на GitHub")
                            .clicked()
                        {
                            self.updater.check();
                        }
                    });
                });
            }
        }
    }

    fn show_footer(&mut self, ui: &mut egui::Ui, p: Palette) {
        let (rect, _) = ui.allocate_exact_size(vec2(ui.available_width(), 30.0), Sense::hover());
        let small = FontId::proportional(12.5);
        ui.painter().text(
            rect.left_center(),
            Align2::LEFT_CENTER,
            years(current_year()),
            small,
            p.muted,
        );
        let author = Rect::from_min_max(pos2(rect.right() - 98.0, rect.top()), rect.max);
        ui.scope_builder(egui::UiBuilder::new().max_rect(author), |ui| {
            ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                ui.hyperlink_to(RichText::new("Denis Gutsuliak").size(12.5), AUTHOR_URL);
            });
        });
        let icon = Rect::from_center_size(rect.center() - vec2(6.0, 0.0), vec2(26.0, 26.0));
        egui::Image::new(&self.brand_icon).paint_at(ui, icon);
        let pressed = ui.input(|input| {
            input.pointer.primary_clicked()
                && input
                    .pointer
                    .interact_pos()
                    .is_some_and(|position| icon.contains(position))
        });
        let now = Instant::now();
        if pressed && self.design_prompt.press(now) {
            ui.ctx().copy_text(include_str!("design.md").to_owned());
            self.design_prompt.copied = Some(now);
        }
        if let Some(copied) = self.design_prompt.copied {
            if copied.elapsed() < DesignPrompt::VISIBLE {
                ui.label(RichText::new("Описание дизайна скопировано").size(12.5));
                ui.ctx().request_repaint_after(DesignPrompt::VISIBLE);
            } else {
                self.design_prompt.copied = None;
            }
        }
    }
}

fn nav_item(
    ui: &mut egui::Ui,
    p: Palette,
    mode: Mode,
    title: &str,
    caption: &str,
    active: bool,
) -> egui::Response {
    let enabled = ui.is_enabled();
    let (rect, response) = ui.allocate_exact_size(vec2(ui.available_width(), 58.0), Sense::click());
    response.widget_info(|| {
        egui::WidgetInfo::selected(egui::WidgetType::SelectableLabel, enabled, active, title)
    });
    let painter = ui.painter();
    let fill = if active {
        p.lime
    } else if response.hovered() {
        p.soft
    } else {
        Color32::TRANSPARENT
    };
    painter.rect_filled(rect, 16, fill);
    if response.has_focus() {
        painter.rect_stroke(
            rect,
            16,
            Stroke::new(2.0_f32, p.accent),
            egui::StrokeKind::Inside,
        );
    }
    let (ink, quiet) = if active {
        (p.on_lime, p.on_lime)
    } else {
        (p.ink, p.muted)
    };
    paint_mode_icon(
        painter,
        mode,
        pos2(rect.left() + 26.0, rect.center().y),
        ink,
    );
    let left = rect.left() + 50.0;
    painter.text(
        pos2(left, rect.top() + 21.0),
        Align2::LEFT_CENTER,
        title,
        bold(14.5),
        ink,
    );
    painter.text(
        pos2(left, rect.top() + 39.0),
        Align2::LEFT_CENTER,
        caption,
        FontId::proportional(12.5),
        quiet,
    );
    response
}

fn paint_mode_icon(painter: &egui::Painter, mode: Mode, center: egui::Pos2, color: Color32) {
    let stroke = Stroke::new(1.7_f32, color);
    match mode {
        Mode::Text => {
            let body = Rect::from_center_size(center, vec2(22.0, 15.0));
            painter.rect_stroke(body, 4, stroke, egui::StrokeKind::Inside);
            for column in -1..=1 {
                painter.circle_filled(center + vec2(column as f32 * 5.0, -2.5), 1.2, color);
            }
            painter.line_segment([center + vec2(-4.5, 3.0), center + vec2(4.5, 3.0)], stroke);
        }
        Mode::Mouse => paint_pointer(
            painter,
            center - vec2(6.0, 9.0),
            18.0,
            Color32::TRANSPARENT,
            color,
        ),
        // Two arrows chase each other around a rounded loop.
        Mode::Cycle => {
            for side in [1.0_f32, -1.0] {
                let at = |x: f32, y: f32| center + vec2(x, y) * side;
                let mut path = vec![at(-9.5, 0.5), at(-9.5, -1.5)];
                path.extend((0..=6).map(|step| {
                    let angle = std::f32::consts::FRAC_PI_2 * step as f32 / 6.0;
                    at(-5.0 - 4.5 * angle.cos(), -1.5 - 4.5 * angle.sin())
                }));
                path.push(at(9.0, -6.0));
                painter.add(egui::Shape::line(path, stroke));
                painter.add(egui::Shape::line(
                    vec![at(5.8, -9.4), at(9.2, -6.0), at(5.8, -2.6)],
                    stroke,
                ));
            }
        }
    }
}

fn years(current: u64) -> String {
    if current > FIRST_YEAR {
        format!("{FIRST_YEAR}–{current}")
    } else {
        FIRST_YEAR.to_string()
    }
}

/// Calendar year of the system clock in UTC, without a date library.
fn current_year() -> u64 {
    let days = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_or(0, |elapsed| elapsed.as_secs() / 86_400);
    year_of_day(days)
}

fn year_of_day(mut days: u64) -> u64 {
    let mut year: u64 = 1970;
    loop {
        let leap =
            year.is_multiple_of(4) && (!year.is_multiple_of(100) || year.is_multiple_of(400));
        let length = if leap { 366 } else { 365 };
        if days < length {
            return year;
        }
        days -= length;
        year += 1;
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn years_grow_only_after_the_first_one() {
        assert_eq!(year_of_day(0), 1970);
        assert_eq!(year_of_day(20_453), 2025); // 2025-12-31
        assert_eq!(year_of_day(20_454), 2026); // 2026-01-01
        assert_eq!(years(2026), "2026");
        assert_eq!(years(2028), "2026–2028");
    }

    #[test]
    fn only_two_quick_presses_copy_the_design() {
        let mut prompt = DesignPrompt::default();
        let start = Instant::now();
        assert!(!prompt.press(start));
        assert!(!prompt.press(start + Duration::from_secs(2)));
        assert!(prompt.press(start + Duration::from_millis(2300)));
        assert!(!prompt.press(start + Duration::from_millis(2400)));
    }
}
