use crate::{appearance, automation_ui::Mode, guidance::Field, typing_setup::Environment, App};
use eframe::egui::{self, RichText, Stroke};
use keyscribe::{
    keyboard::Layout,
    shortcut::{Shortcut, Trigger},
};
use std::sync::atomic::Ordering;

const EDITOR_ID: &str = "source-text";

/// Light falls from the top of the workspace and fades into the background.
fn paint_sky(ui: &egui::Ui, p: appearance::Palette) {
    let rect = ui.max_rect();
    let horizon = rect.top() + 420.0;
    let mut mesh = egui::Mesh::default();
    for (y, color) in [(rect.top(), p.sky), (horizon, p.background)] {
        mesh.colored_vertex(egui::pos2(rect.left(), y), color);
        mesh.colored_vertex(egui::pos2(rect.right(), y), color);
    }
    mesh.add_triangle(0, 1, 2);
    mesh.add_triangle(1, 2, 3);
    ui.painter().add(egui::Shape::mesh(mesh));
}

/// The strip under the transparent title bar moves the window; a double click enlarges it.
pub(crate) fn drag_window(ui: &egui::Ui, height: f32) {
    let mut strip = ui.max_rect();
    strip.max.y = strip.min.y + height;
    let response = ui.interact(
        strip,
        ui.id().with("title-strip"),
        egui::Sense::click_and_drag(),
    );
    if response.double_clicked() {
        let maximized = ui.input(|input| input.viewport().maximized.unwrap_or(false));
        ui.ctx()
            .send_viewport_cmd(egui::ViewportCommand::Maximized(!maximized));
    } else if response.drag_started_by(egui::PointerButton::Primary) {
        ui.ctx().send_viewport_cmd(egui::ViewportCommand::StartDrag);
    }
}

impl App {
    pub(crate) fn show_workspace(&mut self, ctx: &egui::Context, running: bool) {
        self.follow_guidance();
        let p = self.theme.palette();
        self.show_sidebar(ctx, running);

        egui::TopBottomPanel::bottom("run-controls")
            .show_separator_line(false)
            .frame(
                egui::Frame::new()
                    .fill(p.background)
                    .inner_margin(egui::Margin {
                        left: 24,
                        right: 24,
                        top: 4,
                        bottom: 18,
                    }),
            )
            .show(ctx, |ui| {
                appearance::card(ui)
                    .inner_margin(egui::Margin::symmetric(16, 12))
                    .corner_radius(24)
                    .show(ui, |ui| {
                        ui.set_width(ui.available_width());
                        self.show_run_controls(ui, running);
                    });
            });

        egui::CentralPanel::default()
            .frame(egui::Frame::new().fill(p.background).inner_margin(0))
            .show(ctx, |ui| {
                paint_sky(ui, p);
                let strip = appearance::title_strip(ctx);
                if strip > 0.0 {
                    drag_window(ui, strip);
                    ui.add_space(strip - 12.0);
                }
                ui.spacing_mut().scroll = egui::style::ScrollStyle {
                    bar_width: 8.0,
                    bar_inner_margin: 6.0,
                    bar_outer_margin: 6.0,
                    handle_min_length: 36.0,
                    foreground_color: false,
                    ..egui::style::ScrollStyle::solid()
                };
                // The track stays invisible, only the handle is drawn.
                ui.visuals_mut().extreme_bg_color = egui::Color32::TRANSPARENT;
                ui.visuals_mut().widgets.inactive.bg_fill = p.border.lerp_to_gamma(p.muted, 0.35);
                egui::ScrollArea::vertical()
                    .id_salt(("workspace", self.automation.mode as u8))
                    .auto_shrink([false, false])
                    .show(ui, |ui| {
                        egui::Frame::new()
                            .inner_margin(egui::Margin {
                                left: 28,
                                right: 14,
                                top: 24,
                                bottom: 28,
                            })
                            .show(ui, |ui| {
                                ui.visuals_mut().widgets.inactive.bg_fill = p.soft;
                                self.show_mode_content(ui, running);
                            });
                    });
            });
    }

    fn show_mode_content(&mut self, ui: &mut egui::Ui, running: bool) {
        self.show_stage(ui, running);
        ui.add_space(18.0);
        ui.add_enabled_ui(!running, |ui| {
            if self.automation.mode == Mode::Text {
                if ui.available_width() >= 760.0 {
                    let editor_width = ui.available_width() - 372.0;
                    ui.horizontal_top(|ui| {
                        ui.vertical(|ui| {
                            ui.set_width(editor_width);
                            self.guided_field(ui, Field::Text, |app, ui| app.show_editor(ui));
                        });
                        ui.add_space(6.0);
                        ui.vertical(|ui| {
                            ui.set_width(346.0);
                            ui.add_space(6.0);
                            self.show_text_settings(ui);
                        });
                    });
                } else {
                    self.guided_field(ui, Field::Text, |app, ui| app.show_editor(ui));
                    ui.add_space(10.0);
                    self.show_text_settings(ui);
                }
            } else {
                if self.automation.show(ui) {
                    self.ready = false;
                }
                ui.add_space(14.0);
                if self.automation.mode == Mode::Cycle {
                    appearance::card(ui).show(ui, |ui| {
                        ui.set_width(ui.available_width());
                        self.show_input_context(ui);
                        ui.small("Клавиши цикла используют текущую раскладку целевого окна. Автопереключение текста к циклу не применяется.");
                    });
                    ui.add_space(14.0);
                }
                appearance::card(ui).show(ui, |ui| {
                    ui.set_width(ui.available_width());
                    self.show_timing(ui);
                });
                if let Some(error) = &self.capture_error {
                    ui.colored_label(ui.visuals().error_fg_color, error);
                }
            }
        });
    }

    fn show_editor(&mut self, ui: &mut egui::Ui) {
        let p = appearance::palette(ui);
        let hint = concat!(
            "Вставь текст сюда…\n\n",
            "Буквы двух выбранных языков, цифры и символы.\n",
            "Переносы строк и пробелы сохранятся."
        );
        let notice = concat!(
            "Enter и Tab отправляются как клавиши: ",
            "они могут выполнить команду или сменить поле. ",
            "Автоотступы и автозакрытие скобок в редакторе меняют результат."
        );
        appearance::card(ui).show(ui, |ui| {
            ui.set_width(ui.available_width());
            ui.horizontal(|ui| {
                ui.label(RichText::new("Текст для набора").font(appearance::bold(17.0)));
                ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                    if ui.button("Очистить").clicked() {
                        self.text.clear();
                        self.ready = false;
                    }
                });
            });
            ui.add_space(6.0);
            let editing = ui.memory(|memory| memory.has_focus(egui::Id::new(EDITOR_ID)));
            egui::Frame::new()
                .fill(p.soft)
                .corner_radius(14)
                .stroke(Stroke::new(
                    2.0_f32,
                    if editing { p.accent } else { p.soft },
                ))
                .show(ui, |ui| {
                    egui::ScrollArea::vertical()
                        .id_salt("source")
                        .max_height(300.0)
                        .show(ui, |ui| {
                            if ui
                                .add(
                                    egui::TextEdit::multiline(&mut self.text)
                                        .font(egui::TextStyle::Monospace)
                                        .margin(16)
                                        .frame(false)
                                        .hint_text(hint)
                                        .desired_width(f32::INFINITY)
                                        .id(egui::Id::new(EDITOR_ID))
                                        .desired_rows(13)
                                        .lock_focus(true),
                                )
                                .changed()
                            {
                                self.ready = false;
                            }
                        });
                });
            ui.horizontal(|ui| {
                ui.label(
                    RichText::new(format!("Символов: {}", self.text.chars().count()))
                        .small()
                        .color(p.muted),
                );
                ui.label(
                    RichText::new("Текст хранится только в памяти")
                        .small()
                        .color(p.muted),
                );
            });
            ui.add_space(6.0);
            ui.label(RichText::new(notice).size(12.0).color(p.muted));
        });
    }

    fn show_text_settings(&mut self, ui: &mut egui::Ui) {
        appearance::card(ui).show(ui, |ui| {
            ui.set_width(ui.available_width());
            self.show_layout_settings(ui);
        });
        ui.add_space(10.0);
        appearance::card(ui).show(ui, |ui| {
            ui.set_width(ui.available_width());
            self.show_timing(ui);
        });
    }

    fn show_layout_settings(&mut self, ui: &mut egui::Ui) {
        self.show_input_context(ui);
        ui.add_space(6.0);
        if appearance::check(ui, &mut self.auto_switch, "Переключать язык по тексту").changed()
        {
            self.ready = false;
        }
        if self.auto_switch {
            self.guided_field(ui, Field::Shortcut, |app, ui| app.show_switch_settings(ui));
        }
        egui::CollapsingHeader::new("Настройки Citrix на Mac").show(ui, |ui| {
            ui.small("Режим Scancode, синхронизация Don't sync. Сочетание должно менять язык внутри сессии.");
        });
    }

    fn show_input_context(&mut self, ui: &mut egui::Ui) {
        appearance::section(ui, "Окружение и язык", "Выбери перед запуском");
        self.guided_field(ui, Field::Environment, |app, ui| {
            ui.label("Где работает Keyscribe");
            let previous = app.typing_setup.environment;
            let mut environment = previous;
            egui::ComboBox::from_id_salt("input-environment")
                .selected_text(environment.map_or("Выбери окружение…", Environment::label))
                .show_ui(ui, |ui| {
                    for value in [
                        Environment::MacOs,
                        Environment::Windows,
                        #[cfg(target_os = "linux")]
                        Environment::Linux,
                    ] {
                        ui.selectable_value(&mut environment, Some(value), value.label());
                    }
                });
            if environment != previous {
                if let Some(environment) = environment {
                    app.typing_setup.select_environment(environment);
                }
                app.ready = false;
            }
        });
        ui.add_space(6.0);
        ui.label("Два языка целевого окна");
        for place in 0..2 {
            let current = self.typing_setup.layouts[place];
            let mut chosen = current;
            egui::ComboBox::from_id_salt(("layout", place))
                .width(ui.available_width().min(306.0))
                .height(320.0)
                .selected_text(current.name())
                .show_ui(ui, |ui| {
                    for layout in Layout::ALL {
                        ui.selectable_value(&mut chosen, layout, layout.name());
                    }
                });
            if chosen != current {
                self.typing_setup.choose_layout(place, chosen);
                appearance::load_script(ui.ctx(), chosen);
                self.ready = false;
            }
            if !chosen.note().is_empty() {
                ui.small(chosen.note());
            }
            let font = egui::FontId::proportional(15.0);
            if !ui.fonts_mut(|fonts| fonts.has_glyphs(&font, chosen.sample())) {
                ui.small("В этой системе нет шрифта с такими буквами. Здесь будут квадраты, но набор это не меняет.");
            }
        }
        ui.add_space(6.0);
        self.guided_field(ui, Field::Language, |app, ui| {
            ui.label("Какой из них включён там сейчас");
            ui.horizontal_wrapped(|ui| {
                for layout in app.typing_setup.layouts {
                    if appearance::choice(
                        ui,
                        &mut app.typing_setup.initial_layout,
                        Some(layout),
                        layout.name(),
                    )
                    .changed()
                    {
                        app.ready = false;
                    }
                }
            });
            if app.typing_setup.initial_layout.is_none() {
                ui.small("Посмотри на значок языка в целевом окне и отметь его здесь.");
            }
        });
        ui.small("В целевом окне нужны раскладки Windows с такими же названиями. Keyscribe их не устанавливает.");
    }

    fn show_switch_settings(&mut self, ui: &mut egui::Ui) {
        ui.add_space(4.0);
        ui.label("Сочетание внутри сессии");
        let previous = self.typing_setup.shortcut;
        egui::ComboBox::from_id_salt("switch-preset")
            .selected_text(self.typing_setup.shortcut.layout_label())
            .show_ui(ui, |ui| {
                for (shortcut, label) in Shortcut::LAYOUT_PRESETS {
                    ui.selectable_value(&mut self.typing_setup.shortcut, shortcut, label);
                }
            });
        ui.small("Проверь сочетание в целевом окне: оно должно менять удалённый язык, а не язык локального компьютера.");
        egui::CollapsingHeader::new("Своё сочетание").show(ui, |ui| {
            ui.horizontal_wrapped(|ui| {
                appearance::check(ui, &mut self.typing_setup.shortcut.control, "Ctrl");
                appearance::check(ui, &mut self.typing_setup.shortcut.alt, "Alt / Option");
                appearance::check(ui, &mut self.typing_setup.shortcut.shift, "Shift");
                appearance::check(ui, &mut self.typing_setup.shortcut.meta, "Win / Command");
            });
            egui::ComboBox::from_id_salt("switch-trigger")
                .selected_text(
                    self.typing_setup
                        .shortcut
                        .trigger
                        .map_or_else(|| "Без доп. клавиши".into(), |key| key.to_string()),
                )
                .show_ui(ui, |ui| {
                    ui.selectable_value(
                        &mut self.typing_setup.shortcut.trigger,
                        None,
                        "Без доп. клавиши",
                    );
                    ui.selectable_value(
                        &mut self.typing_setup.shortcut.trigger,
                        Some(Trigger::Space),
                        "Space",
                    );
                    for number in 0..=9 {
                        ui.selectable_value(
                            &mut self.typing_setup.shortcut.trigger,
                            Some(Trigger::Digit(number)),
                            number.to_string(),
                        );
                    }
                    for number in 1..=12 {
                        ui.selectable_value(
                            &mut self.typing_setup.shortcut.trigger,
                            Some(Trigger::Function(number)),
                            format!("F{number}"),
                        );
                    }
                });
        });
        if self.typing_setup.shortcut != previous {
            self.ready = false;
        }
        number_field(
            ui,
            "Пауза смены языка",
            &mut self.switch_delay_ms,
            100..=3000,
            " мс",
        );
    }

    fn show_timing(&mut self, ui: &mut egui::Ui) {
        appearance::section(
            ui,
            "Темп выполнения",
            "Увеличь паузы для медленного соединения",
        );
        // On a wide card the values stay close to their names.
        ui.scope(|ui| {
            ui.set_max_width(ui.available_width().min(420.0));
            number_field(ui, "До начала", &mut self.countdown, 3..=60, " с");
            if self.automation.mode != Mode::Mouse {
                number_field(
                    ui,
                    "Между действиями",
                    &mut self.interval_ms,
                    20..=2000,
                    " мс",
                );
                number_field(ui, "Удержание клавиши", &mut self.hold_ms, 10..=200, " мс");
            }
        });
    }

    fn show_run_controls(&mut self, ui: &mut egui::Ui, running: bool) {
        let p = appearance::palette(ui);
        let context_error = match self.automation.mode {
            Mode::Text => self.typing_setup.validate_text(self.auto_switch).err(),
            Mode::Cycle => self.typing_setup.validate_context().err(),
            Mode::Mouse => None,
        };
        if !running {
            if let Some(error) = context_error {
                self.ready = false;
                ui.label(RichText::new(error).small().color(p.muted));
            }
        }
        self.guided_field(ui, Field::Confirmation, |app, ui| {
            ui.add_enabled_ui(!running && context_error.is_none() && app.permissions.can_start(), |ui| {
                appearance::check(ui, &mut app.ready, match app.automation.mode {
                    Mode::Text if app.auto_switch => "В Citrix включены только эти два языка; текущий отмечен верно, переключение проверено, Caps Lock выключен",
                    Mode::Text => "Раскладка в Citrix выбрана верно, Caps Lock выключен",
                    Mode::Mouse => "Область вокруг курсора будет внутри нужного окна",
                    Mode::Cycle => "Окружение, текущий язык, шаги, число повторов и координаты проверены",
                });
            });
        });
        if self.hotkey_error.is_some() {
            self.guided_field(ui, Field::Hotkey, |app, ui| {
                if let Some(error) = &app.hotkey_error {
                    ui.colored_label(ui.visuals().error_fg_color, error);
                }
            });
        }
        let roomy = ui.available_width() > 620.0;
        ui.horizontal(|ui| {
            if ui
                .add_enabled(
                    !running,
                    egui::Button::new(
                        RichText::new(match self.automation.mode {
                            Mode::Text => "Начать набор",
                            Mode::Mouse => "Запустить мышь",
                            Mode::Cycle => "Запустить цикл",
                        })
                        .font(appearance::bold(15.5))
                        .color(p.on_lime),
                    )
                    .fill(p.lime)
                    .corner_radius(23)
                    .min_size(egui::vec2(184.0, 46.0)),
                )
                .clicked()
            {
                self.start();
            }
            if ui
                .add_enabled(
                    running,
                    egui::Button::new(RichText::new("Остановить").font(appearance::bold(15.5)))
                        .corner_radius(23)
                        .min_size(egui::vec2(132.0, 46.0)),
                )
                .clicked()
            {
                self.cancel.store(true, Ordering::SeqCst);
            }
            ui.vertical(|ui| {
                ui.label(RichText::new(&self.status).font(appearance::bold(14.5)));
                // The sidebar shows the same shortcut, so a narrow window can skip it here.
                if roomy {
                    ui.label(
                        RichText::new(format!(
                            "Стоп из любого окна: {}",
                            crate::STOP_LABEL.replace('\n', " или ")
                        ))
                        .size(12.0)
                        .color(p.muted),
                    );
                }
            });
        });
        if self.total > 0 {
            ui.add(
                egui::ProgressBar::new(self.sent as f32 / self.total as f32)
                    .fill(p.lime)
                    .desired_height(10.0)
                    .corner_radius(5),
            );
            ui.label(
                RichText::new(format!(
                    "{}: {} из {}",
                    self.progress_caption, self.sent, self.total
                ))
                .small()
                .color(p.muted),
            );
        }
    }
}

fn number_field(
    ui: &mut egui::Ui,
    label: &str,
    value: &mut u64,
    range: std::ops::RangeInclusive<u64>,
    unit: &str,
) {
    ui.horizontal_wrapped(|ui| {
        ui.label(label);
        ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
            ui.add(egui::DragValue::new(value).range(range).suffix(unit));
        });
    });
}
