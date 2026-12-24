use crate::{guidance::Field, permissions, App};
use eframe::egui::{self, RichText};

impl App {
    pub(crate) fn show_permissions_dialog(&mut self, ctx: &egui::Context) {
        if !self.permissions.dialog_open || !cfg!(target_os = "macos") {
            return;
        }
        let p = self.theme.palette();
        egui::Modal::new(egui::Id::new("macos-input-permissions"))
            .frame(
                egui::Frame::popup(&ctx.style())
                    .fill(p.surface)
                    .inner_margin(24)
                    .corner_radius(24),
            )
            .show(ctx, |ui| {
                ui.set_width(510.0_f32.min(ctx.content_rect().width() - 80.0));
                ui.heading("Разреши управление клавиатурой и мышью");
                ui.label("Keyscribe нужен доступ macOS «Универсальный доступ» (Accessibility), чтобы отправлять клавиши и движения мыши в выбранное окно.");
                ui.add_space(8.0);
                self.guided_field(ui, Field::Permissions, |app, ui| {
                    for (label, allowed) in [
                        ("Универсальный доступ", app.permissions.access.accessibility),
                        ("Подключение клавиатуры и мыши", app.permissions.access.backend_ready),
                    ] {
                        ui.horizontal_wrapped(|ui| {
                            ui.label(label);
                            ui.label(
                                RichText::new(if allowed { "Готово" } else { "Не готово" })
                                    .strong()
                                    .color(if allowed { p.accent } else { p.muted }),
                            );
                        });
                    }
                });
                ui.add_space(8.0);
                egui::ScrollArea::vertical()
                    .max_height((ctx.content_rect().height() - 340.0).max(180.0))
                    .show(ui, |ui| {
                        ui.horizontal_wrapped(|ui| {
                            if ui.add_enabled(!self.permissions.access.accessibility, egui::Button::new("Запросить доступ")).clicked() {
                                self.permissions.request();
                            }
                            if ui.button("Открыть настройки").clicked() {
                                if let Err(error) = permissions::open_settings() {
                                    self.permissions.notice = Some(error);
                                }
                            }
                            if ui.button("Проверить ещё раз").clicked() {
                                self.permissions.refresh();
                                self.permissions.notice = Some(if self.permissions.access.allowed() {
                                    "Доступ подтверждён macOS. Нажми «Продолжить».".into()
                                } else if !self.permissions.access.accessibility {
                                    "macOS пока не разрешает ввод этой копии приложения. Включи доступ в настройках; при необходимости перезапусти Keyscribe.".into()
                                } else {
                                    "Accessibility разрешён, но подключить движок ввода не удалось. Перезапусти Keyscribe и проверь ещё раз.".into()
                                });
                            }
                        });
                        if let Some(notice) = &self.permissions.notice {
                            ui.label(RichText::new(notice).color(p.muted));
                        }
                        ui.add_space(8.0);
                        egui::CollapsingHeader::new("Уже включено, но после пересборки не работает?")
                            .default_open(true)
                            .show(ui, |ui| {
                                ui.label("После перемещения или пересборки macOS может хранить разрешение для старого пути или подписи. Включённая галочка тогда не подтверждает доступ текущей копии.");
                                if ui.button("Сбросить старое разрешение…").clicked() {
                                    self.permissions.reset_confirmation = true;
                                }
                                if self.permissions.reset_confirmation {
                                    ui.label("Будет сброшено только разрешение Accessibility приложения local.keyscribe.desktop (Keyscribe). Права других приложений не меняются. После сброса нужно снова включить Keyscribe в настройках и перезапустить приложение.");
                                    ui.horizontal_wrapped(|ui| {
                                        if ui.button("Подтвердить сброс Keyscribe").clicked() {
                                            self.permissions.reset_access();
                                        }
                                        if ui.button("Отмена").clicked() {
                                            self.permissions.reset_confirmation = false;
                                        }
                                    });
                                }
                                ui.small("Вручную: удали старую запись Keyscribe кнопкой «−», добавь текущую Keyscribe.app через «+» и перезапусти её. Путь показан ниже.");
                            });
                        if let Some(path) = permissions::application_path() {
                            ui.add_space(6.0);
                            ui.label(RichText::new("Текущая копия приложения").strong());
                            ui.label(RichText::new(path.display().to_string()).monospace().small());
                            if ui.button("Показать в Finder").clicked() {
                                if let Err(error) = permissions::reveal_application() {
                                    self.permissions.notice = Some(error);
                                }
                            }
                            if path.extension().is_none_or(|extension| extension != "app") {
                                ui.small("Запущен отдельный бинарник. Для предсказуемого выбора в настройках используй Keyscribe.app из make build.");
                            }
                        }
                    });
                ui.add_space(10.0);
                ui.separator();
                ui.label(RichText::new("До подтверждения доступа запуск всех режимов заблокирован. Статус проверяется автоматически; выполнение само не начинается.").small().color(p.muted));
                if ui.add(egui::Button::new(RichText::new("Продолжить").font(crate::appearance::bold(15.0)).color(p.on_lime)).fill(p.lime).corner_radius(22).min_size(egui::vec2(160.0, 44.0))).clicked() {
                    if self.permissions.confirm() {
                        self.ready = false;
                        self.guidance.point_to(self.next_required_field());
                        self.status = "Доступ macOS подтверждён. Заполни подсвеченный пункт перед запуском.".into();
                    } else {
                        self.guidance.point_to(Some(Field::Permissions));
                        self.permissions.notice = Some("Доступ ещё не подтверждён. Выполни шаг в подсвеченном блоке и проверь ещё раз.".into());
                    }
                }
            });
    }
}
