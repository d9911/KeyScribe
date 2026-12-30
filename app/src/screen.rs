//! The small screen of the cycle mode: where the mouse goes, what it clicks and which keys
//! are pressed. It only draws, like the rest of the preview.
use crate::{
    appearance::{self, bold, Palette},
    stage::{mix, paint_pointer, step_label},
    App,
};
use eframe::egui::{self, pos2, vec2, Align2, Painter, Pos2, Rect, Sense, Stroke, StrokeKind, Ui};
use keyscribe::{
    cycle::{MouseButton, Step},
    preview::step_show_ms,
    shortcut::{NamedKey, Shortcut, Trigger},
};

const HEIGHT: f32 = 186.0;
const TRAVEL: f32 = 0.55;

/// Shown until the scenario has at least one step that can be seen.
pub(crate) fn demo_steps() -> Vec<Step> {
    let click = |x, y| Step::Click {
        x,
        y,
        button: MouseButton::Left,
        double: false,
    };
    let press = |control, trigger| {
        Step::Press(Shortcut {
            control,
            alt: false,
            shift: false,
            meta: false,
            trigger: Some(trigger),
        })
    };
    vec![
        click(520, 420),
        press(true, Trigger::Letter('c')),
        Step::Wait(800),
        press(false, Trigger::Named(NamedKey::Enter)),
        click(1420, 640),
    ]
}

pub(crate) fn pointer_target(step: &Step) -> Option<(i32, i32)> {
    match step {
        Step::Click { x, y, .. } | Step::Move { x, y } => Some((*x, *y)),
        Step::Press(_) | Step::Wait(_) => None,
    }
}

/// Where the mouse stands before a step; the first step follows the last one of the repetition.
pub(crate) fn pointer_before(steps: &[Step], index: usize) -> Option<(i32, i32)> {
    let index = index.min(steps.len());
    steps[..index]
        .iter()
        .rev()
        .chain(steps[index..].iter().rev())
        .find_map(pointer_target)
}

/// Size of the main screen in the same units as the coordinates of the steps.
fn screen_size(ctx: &egui::Context, steps: &[Step]) -> egui::Vec2 {
    let size = ctx.input(|input| {
        let viewport = input.viewport();
        let scale = if cfg!(target_os = "macos") {
            1.0
        } else {
            viewport.native_pixels_per_point.unwrap_or(1.0)
        };
        viewport.monitor_size.map(|size| size * scale)
    });
    let mut size = size
        .filter(|size| size.x > 0.0 && size.y > 0.0)
        .unwrap_or(vec2(1920.0, 1080.0));
    // A point outside the screen still has to be visible.
    for (x, y) in steps.iter().filter_map(pointer_target) {
        size = size.max(vec2(x as f32, y as f32) * 1.05);
    }
    size
}

fn sentence(step: &Step) -> String {
    match step {
        Step::Press(_) => format!("Нажатие {}", step_label(step)),
        Step::Wait(ms) => format!("Пауза {} с", seconds(*ms as f32 / 1000.0)),
        Step::Move { x, y } => format!("Мышь идёт в точку {x}, {y}"),
        Step::Click {
            x,
            y,
            button,
            double,
        } => format!(
            "{} {} кнопкой в точке {x}, {y}",
            if *double {
                "Двойной клик"
            } else {
                "Клик"
            },
            match button {
                MouseButton::Left => "левой",
                MouseButton::Right => "правой",
                MouseButton::Middle => "средней",
            }
        ),
    }
}

fn seconds(value: f32) -> String {
    format!("{value:.1}").replace('.', ",")
}

/// A plain window with a field, a list and a button: an orientation mark for the pointer.
fn paint_desktop(painter: &Painter, area: Rect, p: Palette) {
    let at = |x: f32, y: f32| area.min + vec2(area.width() * x, area.height() * y);
    let window = Rect::from_min_max(at(0.1, 0.12), at(0.9, 0.86));
    painter.rect(
        window,
        10,
        p.surface,
        Stroke::new(1.0_f32, p.border),
        StrokeKind::Inside,
    );
    for dot in 0..3 {
        painter.circle_filled(
            window.min + vec2(12.0 + dot as f32 * 9.0, 10.0),
            2.6,
            p.border,
        );
    }
    let line = |left: f32, top: f32, width: f32| {
        painter.rect_filled(
            Rect::from_min_size(
                window.min + vec2(window.width() * left, window.height() * top),
                vec2(window.width() * width, 6.0),
            ),
            3,
            p.soft,
        );
    };
    for (row, width) in [(0.3, 0.42), (0.44, 0.34), (0.58, 0.4), (0.72, 0.26)] {
        line(0.06, row, width);
        line(0.58, row, width * 0.8);
    }
}

impl App {
    pub(crate) fn show_screen(&self, ui: &mut Ui, running: bool) {
        let p = appearance::palette(ui);
        let steps = self.stage.steps();
        let (rect, response) =
            ui.allocate_exact_size(vec2(ui.available_width(), HEIGHT), Sense::hover());
        let current = self.stage.step().filter(|index| *index < steps.len());
        let caption = match current {
            Some(index) => format!(
                "{} {} из {}. {}",
                // A real run reports a step only after it is done.
                if running {
                    "Выполнен шаг"
                } else {
                    "Шаг"
                },
                index + 1,
                steps.len(),
                sentence(&steps[index])
            ),
            None if running => "Жду начала".into(),
            None => "Показ на паузе".into(),
        };
        response.widget_info(|| {
            egui::WidgetInfo::labeled(
                egui::WidgetType::Image,
                true,
                format!("Показ цикла. {caption}"),
            )
        });
        let painter = ui.painter().with_clip_rect(rect.expand(12.0));
        painter.add(appearance::lift(p).as_shape(rect, 18));
        painter.rect_filled(rect, 18, p.surface);
        let area = Rect::from_min_max(rect.min + vec2(8.0, 8.0), rect.max - vec2(8.0, 38.0));
        painter.rect_filled(area, 12, p.sky);
        paint_desktop(&painter, area, p);
        painter.text(
            pos2(rect.left() + 18.0, rect.bottom() - 19.0),
            Align2::LEFT_CENTER,
            caption,
            bold(14.0),
            p.ink,
        );
        let Some(index) = current else {
            return;
        };
        let size = screen_size(ui.ctx(), steps);
        let place = |(x, y): (i32, i32)| {
            area.min
                + vec2(
                    (x as f32 / size.x).clamp(0.0, 1.0) * area.width(),
                    (y as f32 / size.y).clamp(0.0, 1.0) * area.height(),
                )
        };
        let painter = painter.with_clip_rect(area);
        let age = self.stage.step_age();
        let from = pointer_before(steps, index).map_or(area.center(), place);
        let step = &steps[index];
        let mut tip = from;
        match step {
            Step::Move { .. } | Step::Click { .. } => {
                let to = pointer_target(step).map_or(from, place);
                let progress = (age / TRAVEL).min(1.0);
                let eased = progress * progress * (3.0 - 2.0 * progress);
                tip = from + (to - from) * eased;
                paint_path(&painter, from, tip, to, p);
                if let Step::Click { button, double, .. } = step {
                    paint_click(&painter, to, age - TRAVEL, *double, p);
                    if age > TRAVEL {
                        paint_button(&painter, area, to, *button, *double, p);
                    }
                }
            }
            Step::Press(shortcut) => paint_keys(&painter, area, *shortcut, age, p),
            Step::Wait(ms) => paint_wait(&painter, area, *ms, age, running, p),
        }
        paint_pointer(&painter, tip, 22.0, p.lime, p.ink);
    }
}

fn paint_path(painter: &Painter, from: Pos2, tip: Pos2, to: Pos2, p: Palette) {
    painter.extend(egui::Shape::dashed_line(
        &[from, tip],
        Stroke::new(2.0_f32, p.accent),
        6.0,
        5.0,
    ));
    painter.circle_stroke(to, 5.0, Stroke::new(1.5_f32, p.accent));
}

/// Rings spread from the point of the click, two for a double one.
fn paint_click(painter: &Painter, at: Pos2, age: f32, double: bool, p: Palette) {
    for start in [0.0, 0.22].into_iter().take(if double { 2 } else { 1 }) {
        let progress = (age - start) / 0.5;
        if (0.0..1.0).contains(&progress) {
            let color = p.accent.gamma_multiply(1.0 - progress);
            painter.circle_filled(at, 9.0 * (1.0 - progress), p.lime);
            painter.circle_stroke(at, 6.0 + 24.0 * progress, Stroke::new(3.0_f32, color));
        }
    }
}

/// A mouse with the pressed button filled, next to the point.
fn paint_button(
    painter: &Painter,
    area: Rect,
    at: Pos2,
    button: MouseButton,
    double: bool,
    p: Palette,
) {
    let side = if at.x > area.center().x { -1.0 } else { 1.0 };
    let center = pos2(
        at.x + side * 44.0,
        at.y.clamp(area.top() + 24.0, area.bottom() - 24.0),
    );
    let body = Rect::from_center_size(center, vec2(24.0, 36.0));
    let line = Stroke::new(1.5_f32, p.ink);
    painter.rect(body, 12, p.surface, line, StrokeKind::Inside);
    let top = |left: f32, right: f32, corners: egui::CornerRadius| {
        painter.rect(
            Rect::from_min_max(
                pos2(body.left() + left, body.top()),
                pos2(body.left() + right, body.top() + 15.0),
            ),
            corners,
            p.lime,
            line,
            StrokeKind::Inside,
        );
    };
    match button {
        MouseButton::Left => top(
            0.0,
            12.5,
            egui::CornerRadius {
                nw: 12,
                ..Default::default()
            },
        ),
        MouseButton::Right => top(
            11.5,
            24.0,
            egui::CornerRadius {
                ne: 12,
                ..Default::default()
            },
        ),
        MouseButton::Middle => top(8.0, 16.0, 4.into()),
    }
    if double {
        painter.text(
            center + vec2(side * 24.0, 0.0),
            Align2::CENTER_CENTER,
            "×2",
            bold(15.0),
            p.ink,
        );
    }
}

/// Large keys in the middle of the screen, pressed together.
fn paint_keys(painter: &Painter, area: Rect, shortcut: Shortcut, age: f32, p: Palette) {
    let label = step_label(&Step::Press(shortcut));
    let names: Vec<&str> = label.split(" + ").filter(|name| !name.is_empty()).collect();
    let font = bold(19.0);
    let widths: Vec<f32> = names
        .iter()
        .map(|name| {
            let text = painter.layout_no_wrap((*name).into(), font.clone(), p.ink);
            (text.size().x + 28.0).max(46.0)
        })
        .collect();
    let gap = 26.0;
    let total: f32 = widths.iter().sum::<f32>() + gap * names.len().saturating_sub(1) as f32;
    let mut left = area.center().x - total / 2.0;
    let pressed = (0.18..0.75).contains(&age);
    let glow = if pressed { 1.0 } else { 0.0 };
    let depth = if pressed { 1.0 } else { 5.0 };
    let plate = Rect::from_center_size(area.center(), vec2(total + 36.0, 78.0));
    painter.rect_filled(plate, 18, p.surface);
    painter.rect_stroke(
        plate,
        18,
        Stroke::new(1.0_f32, p.border),
        StrokeKind::Inside,
    );
    for (number, (name, width)) in names.iter().zip(widths).enumerate() {
        if number > 0 {
            painter.text(
                pos2(left - gap / 2.0, area.center().y),
                Align2::CENTER_CENTER,
                "+",
                font.clone(),
                p.muted,
            );
        }
        let cap = Rect::from_center_size(
            pos2(left + width / 2.0, area.center().y - 2.0),
            vec2(width, 44.0),
        );
        painter.rect_filled(
            cap.translate(vec2(0.0, 5.0)),
            10,
            mix(p.border, p.accent, glow),
        );
        let face = cap.translate(vec2(0.0, 5.0 - depth));
        painter.rect(
            face,
            10,
            mix(p.soft, p.lime, glow),
            Stroke::new(1.0_f32, mix(p.border, p.lime, glow)),
            StrokeKind::Inside,
        );
        painter.text(
            face.center(),
            Align2::CENTER_CENTER,
            *name,
            font.clone(),
            mix(p.ink, p.on_lime, glow),
        );
        left += width + gap;
    }
}

/// A ring that empties while the scenario waits. A long wait is shown faster than it is.
fn paint_wait(painter: &Painter, area: Rect, ms: u64, age: f32, running: bool, p: Palette) {
    let real = ms as f32 / 1000.0;
    let left = if running {
        0.0
    } else {
        let shown = step_show_ms(&Step::Wait(ms)) as f32 / 1000.0;
        1.0 - (age / shown).min(1.0)
    };
    let center = area.center();
    painter.circle_filled(center, 38.0, p.surface);
    painter.circle_stroke(center, 32.0, Stroke::new(6.0_f32, p.soft));
    let points: Vec<Pos2> = (0..=48)
        .map(|part| {
            let angle =
                -std::f32::consts::FRAC_PI_2 + std::f32::consts::TAU * left * part as f32 / 48.0;
            center + vec2(angle.cos(), angle.sin()) * 32.0
        })
        .collect();
    painter.add(egui::Shape::line(points, Stroke::new(6.0_f32, p.accent)));
    painter.text(
        center,
        Align2::CENTER_CENTER,
        format!("{} с", seconds(real * left)),
        bold(15.0),
        p.ink,
    );
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_pointer_starts_from_the_previous_target() {
        let steps = demo_steps();
        assert_eq!(pointer_before(&steps, 0), pointer_target(&steps[4]));
        assert_eq!(pointer_before(&steps, 2), pointer_target(&steps[0]));
        assert_eq!(pointer_before(&[Step::Wait(1)], 0), None);
    }
}
