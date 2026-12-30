use eframe::{
    egui::{
        self, Color32, FontData, FontDefinitions, FontFamily, FontId, Rect, RichText, Stroke,
        TextStyle,
    },
    epaint::Shadow,
};
use keyscribe::keyboard::Layout;
use std::sync::Arc;

pub fn app_icon() -> egui::IconData {
    eframe::icon_data::from_png_bytes(include_bytes!("../assets/icons/keyscribe-128.png"))
        .expect("The bundled Keyscribe icon must be a valid PNG")
}

#[derive(Clone, Copy, PartialEq, Eq)]
pub enum Theme {
    Light,
    Dark,
}

#[derive(Clone, Copy)]
pub struct Palette {
    pub background: Color32,
    /// Top of the soft gradient behind the preview.
    pub sky: Color32,
    pub surface: Color32,
    pub soft: Color32,
    pub border: Color32,
    pub ink: Color32,
    pub muted: Color32,
    /// Readable green for text and thin lines.
    pub accent: Color32,
    /// Calm fill for things that only inform.
    pub mint: Color32,
    /// The only bright colour: what is active or can be pressed now.
    pub lime: Color32,
    pub on_lime: Color32,
    pub shadow: Color32,
}

impl Theme {
    pub fn palette(self) -> Palette {
        let rgb = Color32::from_rgb;
        match self {
            Self::Light => Palette {
                background: rgb(243, 248, 245),
                sky: rgb(214, 238, 227),
                surface: rgb(255, 255, 255),
                soft: rgb(240, 246, 242),
                border: rgb(217, 229, 222),
                ink: rgb(20, 48, 39),
                muted: rgb(82, 105, 95),
                accent: rgb(0, 112, 72),
                mint: rgb(205, 237, 222),
                lime: rgb(214, 245, 106),
                on_lime: rgb(24, 46, 16),
                shadow: Color32::from_rgba_premultiplied(2, 6, 4, 20),
            },
            Self::Dark => Palette {
                background: rgb(14, 24, 20),
                sky: rgb(25, 54, 43),
                surface: rgb(23, 37, 31),
                soft: rgb(31, 49, 41),
                border: rgb(47, 70, 60),
                ink: rgb(237, 246, 240),
                muted: rgb(164, 187, 174),
                accent: rgb(127, 221, 178),
                mint: rgb(36, 78, 61),
                lime: rgb(207, 242, 94),
                on_lime: rgb(24, 46, 16),
                shadow: Color32::from_black_alpha(60),
            },
        }
    }

    pub fn apply(self, ctx: &egui::Context) {
        // Pin the selected style before updating it: a native theme event must
        // not switch egui back to an uncustomized system style on the next frame.
        ctx.set_theme(match self {
            Self::Light => egui::Theme::Light,
            Self::Dark => egui::Theme::Dark,
        });
        let p = self.palette();
        let mut visuals = match self {
            Self::Light => egui::Visuals::light(),
            Self::Dark => egui::Visuals::dark(),
        };
        visuals.panel_fill = p.background;
        visuals.window_fill = p.surface;
        visuals.window_stroke = Stroke::new(1.0_f32, p.border);
        visuals.extreme_bg_color = p.background;
        visuals.text_edit_bg_color = Some(p.soft);
        visuals.faint_bg_color = p.soft;
        visuals.code_bg_color = p.soft;
        visuals.weak_text_color = Some(p.muted);
        visuals.selection.bg_fill = p.lime;
        visuals.selection.stroke = Stroke::new(1.5_f32, p.on_lime);
        visuals.hyperlink_color = p.accent;
        visuals.error_fg_color = match self {
            Self::Light => Color32::from_rgb(169, 36, 27),
            Self::Dark => Color32::from_rgb(255, 159, 143),
        };
        visuals.window_corner_radius = 18.into();
        visuals.window_shadow = lift(p);
        visuals.popup_shadow = lift(p);
        visuals.menu_corner_radius = 14.into();
        for widget in [
            &mut visuals.widgets.noninteractive,
            &mut visuals.widgets.inactive,
            &mut visuals.widgets.hovered,
            &mut visuals.widgets.active,
            &mut visuals.widgets.open,
        ] {
            widget.corner_radius = 10.into();
            widget.bg_fill = p.soft;
            widget.weak_bg_fill = p.soft;
            widget.bg_stroke = Stroke::NONE;
            widget.fg_stroke = Stroke::new(1.5_f32, p.ink);
            widget.expansion = 0.0;
        }
        visuals.widgets.noninteractive.bg_fill = p.surface;
        visuals.widgets.noninteractive.bg_stroke = Stroke::new(1.0_f32, p.border);
        visuals.widgets.hovered.bg_fill = p.mint;
        visuals.widgets.hovered.weak_bg_fill = p.mint;
        visuals.widgets.hovered.bg_stroke = Stroke::NONE;
        visuals.widgets.active.bg_fill = p.mint;
        visuals.widgets.active.weak_bg_fill = p.mint;
        visuals.widgets.active.bg_stroke = Stroke::new(2.0_f32, p.accent);
        ctx.send_viewport_cmd(egui::ViewportCommand::SetTheme(match self {
            Self::Light => egui::SystemTheme::Light,
            Self::Dark => egui::SystemTheme::Dark,
        }));
        ctx.set_visuals(visuals);
        ctx.style_mut(|style| {
            style.spacing.item_spacing = egui::vec2(10.0, 10.0);
            style.spacing.button_padding = egui::vec2(13.0, 8.0);
            style.spacing.interact_size = egui::vec2(40.0, 34.0);
            style.spacing.combo_width = 180.0;
            style.spacing.icon_width = 18.0;
            style
                .text_styles
                .insert(TextStyle::Body, FontId::proportional(15.0));
            style
                .text_styles
                .insert(TextStyle::Button, FontId::proportional(14.5));
            style
                .text_styles
                .insert(TextStyle::Small, FontId::proportional(12.5));
            style
                .text_styles
                .insert(TextStyle::Heading, FontId::new(24.0, bold_family()));
            style
                .text_styles
                .insert(TextStyle::Monospace, FontId::monospace(14.0));
        });
    }
}

pub fn palette(ui: &egui::Ui) -> Palette {
    if ui.visuals().dark_mode {
        Theme::Dark
    } else {
        Theme::Light
    }
    .palette()
}

fn bold_family() -> FontFamily {
    FontFamily::Name("semibold".into())
}

pub fn bold(size: f32) -> FontId {
    FontId::new(size, bold_family())
}

/// Onest covers Latin and Cyrillic; the bundled egui fonts stay as a fallback for symbols.
pub fn install_fonts(ctx: &egui::Context) {
    let mut fonts = FontDefinitions::default();
    let fallback = fonts.families[&FontFamily::Proportional].clone();
    for (name, data) in [
        (
            "onest",
            &include_bytes!("../assets/fonts/Onest-Regular.ttf")[..],
        ),
        (
            "onest-semibold",
            &include_bytes!("../assets/fonts/Onest-SemiBold.ttf")[..],
        ),
    ] {
        fonts
            .font_data
            .insert(name.into(), Arc::new(FontData::from_static(data)));
    }
    let with_fallback = |name: &str| {
        let mut family = vec![name.to_owned()];
        family.extend(fallback.iter().cloned());
        family
    };
    fonts
        .families
        .insert(FontFamily::Proportional, with_fallback("onest"));
    fonts
        .families
        .insert(bold_family(), with_fallback("onest-semibold"));
    // Vietnamese letters are missing in the monospace font.
    if let Some(family) = fonts.families.get_mut(&FontFamily::Monospace) {
        family.insert(1, "onest".into());
    }
    ctx.set_fonts(fonts);
}

/// Thai and Korean letters come from a font of the system: a bundled one would be large.
pub fn load_script(ctx: &egui::Context, layout: Layout) {
    let paths: &[(&str, u32)] = match layout {
        Layout::Thai => &[
            ("/System/Library/Fonts/Supplemental/Thonburi.ttc", 0),
            ("/System/Library/Fonts/Supplemental/Arial Unicode.ttf", 0),
            ("C:\\Windows\\Fonts\\LeelawUI.ttf", 0),
            ("C:\\Windows\\Fonts\\tahoma.ttf", 0),
            ("/usr/share/fonts/truetype/noto/NotoSansThai-Regular.ttf", 0),
            ("/usr/share/fonts/truetype/tlwg/Loma.ttf", 0),
        ],
        Layout::Korean => &[
            ("/System/Library/Fonts/Supplemental/AppleGothic.ttf", 0),
            ("/System/Library/Fonts/AppleSDGothicNeo.ttc", 0),
            ("/System/Library/Fonts/Supplemental/Arial Unicode.ttf", 0),
            ("C:\\Windows\\Fonts\\malgun.ttf", 0),
            ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", 1),
            ("/usr/share/fonts/truetype/nanum/NanumGothic.ttf", 0),
        ],
        _ => return,
    };
    let Some((data, index)) = paths
        .iter()
        .find_map(|(path, index)| Some((std::fs::read(path).ok()?, *index)))
    else {
        return;
    };
    let font = FontData {
        index,
        ..FontData::from_owned(data)
    };
    let families = [
        FontFamily::Proportional,
        bold_family(),
        FontFamily::Monospace,
    ]
    .map(|family| egui::epaint::text::InsertFontFamily {
        family,
        priority: egui::epaint::text::FontPriority::Lowest,
    });
    ctx.add_font(egui::epaint::text::FontInsert::new(
        layout.name(),
        font,
        families.into(),
    ));
}

/// Height of the macOS title bar strip that the content has to leave free.
/// Full screen and other systems have no strip.
pub fn title_strip(ctx: &egui::Context) -> f32 {
    let fullscreen = ctx.input(|input| input.viewport().fullscreen.unwrap_or(false));
    if cfg!(target_os = "macos") && !fullscreen {
        28.0
    } else {
        0.0
    }
}

/// Soft shadow of everything that floats above the background.
pub fn lift(p: Palette) -> Shadow {
    Shadow {
        offset: [0, 8],
        blur: 28,
        spread: 0,
        color: p.shadow,
    }
}

pub fn card(ui: &egui::Ui) -> egui::Frame {
    let p = palette(ui);
    egui::Frame::new()
        .fill(p.surface)
        .corner_radius(20)
        .shadow(lift(p))
        .inner_margin(20)
}

pub fn section(ui: &mut egui::Ui, title: &str, caption: &str) {
    ui.label(RichText::new(title).font(bold(17.0)));
    if !caption.is_empty() {
        ui.label(RichText::new(caption).size(13.5).color(palette(ui).muted));
    }
    ui.add_space(4.0);
}

/// One of several exclusive options; the others stay visible as quiet buttons.
pub fn choice<T: PartialEq>(
    ui: &mut egui::Ui,
    current: &mut T,
    value: T,
    label: &str,
) -> egui::Response {
    let button = egui::Button::selectable(*current == value, label).frame_when_inactive(true);
    let mut response = ui.add(button);
    if response.clicked() && *current != value {
        *current = value;
        response.mark_changed();
    }
    response
}

/// Checkbox with a square box, a clear tick and wrapping text.
pub fn check(ui: &mut egui::Ui, value: &mut bool, text: &str) -> egui::Response {
    let p = palette(ui);
    let enabled = ui.is_enabled();
    // Short labels stay on one line and move to the next row as a whole.
    let wrap_width = if text.chars().count() < 24 {
        f32::INFINITY
    } else {
        ui.available_width() - 34.0
    };
    let galley = ui.painter().layout(
        text.to_owned(),
        TextStyle::Body.resolve(ui.style()),
        p.ink,
        wrap_width,
    );
    let size = egui::vec2(galley.size().x + 32.0, galley.size().y.max(24.0) + 8.0);
    let (rect, mut response) = ui.allocate_exact_size(size, egui::Sense::click());
    if response.clicked() {
        *value = !*value;
        response.mark_changed();
    }
    response.widget_info(|| {
        egui::WidgetInfo::selected(egui::WidgetType::Checkbox, enabled, *value, text)
    });
    let square = Rect::from_center_size(
        egui::pos2(rect.left() + 11.0, rect.center().y),
        egui::Vec2::splat(20.0),
    );
    let outline = if response.has_focus() || response.hovered() {
        Stroke::new(2.0_f32, p.accent)
    } else {
        Stroke::new(1.5_f32, p.muted)
    };
    let painter = ui.painter();
    painter.rect(
        square,
        6,
        if *value { p.lime } else { p.surface },
        outline,
        egui::StrokeKind::Inside,
    );
    if *value {
        painter.add(egui::Shape::line(
            vec![
                square.left_top() + egui::vec2(5.5, 10.5),
                square.left_top() + egui::vec2(8.8, 13.8),
                square.left_top() + egui::vec2(14.8, 6.8),
            ],
            Stroke::new(2.2_f32, p.on_lime),
        ));
    }
    painter.galley(
        egui::pos2(rect.left() + 32.0, rect.center().y - galley.size().y / 2.0),
        galley,
        p.ink,
    );
    response
}

/// Small key drawn inline, for shortcuts such as Ctrl + Alt + F12.
pub fn keycaps(ui: &mut egui::Ui, shortcut: &str) {
    let p = palette(ui);
    ui.horizontal_wrapped(|ui| {
        ui.spacing_mut().item_spacing = egui::vec2(5.0, 5.0);
        for key in shortcut.split('+').map(str::trim) {
            egui::Frame::new()
                .fill(p.surface)
                .stroke(Stroke::new(1.0_f32, p.border))
                .corner_radius(6)
                .inner_margin(egui::Margin::symmetric(7, 3))
                .shadow(Shadow {
                    offset: [0, 2],
                    blur: 0,
                    spread: 0,
                    color: p.border,
                })
                .show(ui, |ui| {
                    ui.label(RichText::new(key).font(bold(12.0)));
                });
        }
    });
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn bundled_icon_decodes_with_visible_artwork_and_transparent_corners() {
        let icon = app_icon();
        assert!(icon.width > 0);
        assert_eq!(icon.width, icon.height);
        assert_eq!(icon.rgba.len(), (icon.width * icon.height * 4) as usize);
        assert!(icon
            .rgba
            .as_chunks::<4>()
            .0
            .iter()
            .any(|pixel| pixel[3] == 255));
        for index in [
            0,
            icon.width - 1,
            icon.width * (icon.height - 1),
            icon.width * icon.height - 1,
        ] {
            assert_eq!(icon.rgba[index as usize * 4 + 3], 0);
        }
    }

    #[test]
    fn explicit_theme_survives_native_system_theme_events() {
        let ctx = egui::Context::default();
        for (choice, expected, system) in [
            (Theme::Light, egui::Theme::Light, egui::Theme::Dark),
            (Theme::Dark, egui::Theme::Dark, egui::Theme::Light),
            (Theme::Light, egui::Theme::Light, egui::Theme::Dark),
        ] {
            choice.apply(&ctx);
            let _ = ctx.run(
                egui::RawInput {
                    system_theme: Some(system),
                    ..Default::default()
                },
                |_| {},
            );
            assert_eq!(ctx.theme(), expected);
            assert_eq!(ctx.style().visuals.panel_fill, choice.palette().background);
        }
    }
}
