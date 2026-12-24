//! Step by step instructions with drawn examples: what to press, where and in which order.
use crate::{
    appearance::{bold, Palette},
    permissions,
    stage::paint_pointer,
    App,
};
use eframe::egui::{
    self, pos2, vec2, Align2, Color32, FontId, Painter, Pos2, Rect, RichText, Sense, Stroke,
    StrokeKind,
};

const PICTURE: egui::Vec2 = vec2(560.0, 236.0);

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Picture {
    Idea,
    OldAccess,
    AccessList,
    AccessChoice,
    AccessConfirm,
    Languages,
    Start,
    Target,
    Stop,
    Cycle,
}

#[derive(Clone, Copy)]
struct Page {
    title: &'static str,
    picture: Option<Picture>,
    /// Numbers match the numbers in the picture.
    steps: &'static [&'static str],
    note: &'static str,
}

const IDEA: Page = Page {
    title: "Как это работает",
    picture: Some(Picture::Idea),
    steps: &[
        "Вставляешь текст в Keyscribe.",
        "Нажимаешь запуск и кликаешь в нужное окно: Citrix, браузер, терминал.",
        "Keyscribe набирает этот текст обычными нажатиями клавиш.",
    ],
    note: "Дальше разберём пример: набрать «Hello! ¡Hola, señor!» на английском и испанском.",
};

const OLD_ACCESS: [Page; 1] = [Page {
    title: "Дай доступ в macOS",
    picture: Some(Picture::OldAccess),
    steps: &[
        "В Keyscribe слева нажми «Доступ…», затем «Запросить доступ».",
        "В настройках macOS открой «Универсальный доступ» и включи Keyscribe.",
        "Вернись в Keyscribe. Должно быть написано «Готово».",
    ],
    note: "Без этого доступа macOS молча отбрасывает нажатия.",
}];

const NEW_ACCESS: [Page; 3] = [
    Page {
        title: "Доступ macOS: добавь Keyscribe",
        picture: Some(Picture::AccessList),
        steps: &[
            "В Keyscribe слева нажми «Доступ…», затем «Открыть настройки».",
            "В разделе System & App Protection Override нажми «+».",
            "Выбери Keyscribe в списке Recently Requested или в папке Applications.",
        ],
        note: "Если Keyscribe уже есть в списке, но не работает, сначала выдели его и нажми «−».",
    },
    Page {
        title: "Доступ macOS: какую кнопку нажать",
        picture: Some(Picture::AccessChoice),
        steps: &["Нажми Override System Protections. Кнопку Choose Apps не выбирай."],
        note: "Choose Apps разрешает только управление отдельными приложениями, а нажатия клавиш macOS с ним отбрасывает. Если закрыть её список пустым, Keyscribe пропадёт из настроек. Отдельного разрешения только на клавиши в macOS нет.",
    },
    Page {
        title: "Доступ macOS: подтверди",
        picture: Some(Picture::AccessConfirm),
        steps: &[
            "Нажимай OK у каждого пункта до конца списка.",
            "Нажми Allow и введи пароль Mac.",
            "Вернись в Keyscribe. Должно быть написано «Готово».",
        ],
        note: "Забрать доступ можно там же: выдели Keyscribe в списке и нажми «−».",
    },
];

const WORK: [Page; 6] = [
    Page {
        title: "Выбери языки",
        picture: Some(Picture::Languages),
        steps: &[
            "Укажи, где работает Keyscribe.",
            "Выбери два языка, которые включены в целевом окне.",
            "Отметь, какой из них включён там сейчас. Это видно по значку языка в Windows.",
            "Проверь сочетание, которым там меняется язык.",
        ],
        note: "Если текст на одном языке, сними галочку «Переключать язык по тексту».",
    },
    Page {
        title: "Вставь текст и нажми запуск",
        picture: Some(Picture::Start),
        steps: &[
            "Вставь текст в большое поле.",
            "Поставь галочку, что всё проверено.",
            "Нажми «Начать набор».",
        ],
        note: "Если что-то забыто, Keyscribe подсветит нужный блок и ничего не отправит.",
    },
    Page {
        title: "Кликни туда, где нужен текст",
        picture: Some(Picture::Target),
        steps: &[
            "Идёт отсчёт, обычно 5 секунд.",
            "За это время кликни в поле нужного окна, чтобы там замигал курсор.",
            "Больше ничего не трогай: набор начнётся сам.",
        ],
        note: "Не успеваешь — увеличь «До начала» в блоке «Темп выполнения».",
    },
    Page {
        title: "Как остановить",
        picture: Some(Picture::Stop),
        steps: &[
            "Нажми сочетание быстрой остановки. Оно работает из любого окна.",
            "Или вернись в окно Keyscribe: набор тоже остановится.",
        ],
        note: "Перед повтором проверь, что уже набралось, и снова отметь текущий язык.",
    },
    Page {
        title: "Цикл действий",
        picture: Some(Picture::Cycle),
        steps: &[
            "Нажми «Добавить шаг» и выбери вид: клик, клавиши, движение или пауза.",
            "Для клика нажми «Захват через 3 с» и наведи мышь на нужное место: координаты запишутся сами.",
            "Укажи, сколько раз повторить. Маленький экран сверху покажет, что будет происходить.",
        ],
        note: "На картинке пример: клик в поле, копирование, пауза, Enter.",
    },
    Page {
        title: "Если что-то не так",
        picture: None,
        steps: &[
            "Набираются не те буквы. Проверь, что текущий язык отмечен верно, а в целевом окне стоит та же раскладка Windows.",
            "Язык не переключается. Проверь сочетание руками в целевом окне и выбери такое же в Keyscribe.",
            "Буквы теряются. Увеличь «Между действиями» и «Удержание клавиши».",
            "Не печатается ничего. На Mac проверь доступ. В Citrix поставь режим Scancode.",
            "После новой сборки пропал доступ. Сборка предложит создать постоянную подпись, согласись один раз.",
        ],
        note: "Японский и китайский набрать нельзя: там слова выбирает из списка сама система ввода.",
    },
];

fn pages(mac: bool, protection_override: bool) -> Vec<Page> {
    let access: &[Page] = match (mac, protection_override) {
        (false, _) => &[],
        (true, false) => &OLD_ACCESS,
        (true, true) => &NEW_ACCESS,
    };
    [&[IDEA][..], access, &WORK].concat()
}

#[derive(Default)]
pub(crate) struct Manual {
    open: bool,
    page: usize,
}

impl Manual {
    pub(crate) fn open_first(&mut self) {
        *self = Self {
            open: true,
            page: 0,
        };
    }

    pub(crate) fn open_access(&mut self) {
        *self = Self {
            open: true,
            page: 1,
        };
    }
}

impl App {
    pub(crate) fn show_manual(&mut self, ctx: &egui::Context) {
        if !self.manual.open {
            return;
        }
        let p = self.theme.palette();
        let pages = pages(
            cfg!(target_os = "macos"),
            permissions::uses_protection_override(),
        );
        let last = pages.len() - 1;
        let page = pages[self.manual.page.min(last)];
        let modal = egui::Modal::new(egui::Id::new("manual"))
            .frame(
                egui::Frame::popup(&ctx.style())
                    .fill(p.surface)
                    .inner_margin(24)
                    .corner_radius(24),
            )
            .show(ctx, |ui| {
                ui.set_width(PICTURE.x);
                ui.horizontal(|ui| {
                    ui.heading(page.title);
                    ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                        ui.label(
                            RichText::new(format!("{} из {}", self.manual.page + 1, last + 1))
                                .size(13.5)
                                .color(p.muted),
                        );
                    });
                });
                ui.add_space(4.0);
                egui::ScrollArea::vertical()
                    .id_salt(("manual", self.manual.page))
                    .max_height((ctx.content_rect().height() - 220.0).max(180.0))
                    .show(ui, |ui| {
                        // Every page keeps the same height, so the buttons do not jump.
                        ui.set_min_height(440.0);
                        if let Some(picture) = page.picture {
                            let (rect, response) = ui.allocate_exact_size(PICTURE, Sense::hover());
                            response.widget_info(|| {
                                egui::WidgetInfo::labeled(
                                    egui::WidgetType::Image,
                                    true,
                                    format!("Рисунок: {}", page.title),
                                )
                            });
                            Sketch {
                                painter: ui.painter().with_clip_rect(rect),
                                rect,
                                p,
                            }
                            .paint(picture);
                            ui.add_space(8.0);
                        }
                        for (index, step) in page.steps.iter().enumerate() {
                            ui.horizontal_top(|ui| {
                                let (rect, _) =
                                    ui.allocate_exact_size(vec2(24.0, 24.0), Sense::hover());
                                badge(ui.painter(), rect.center(), index + 1, p);
                                ui.vertical(|ui| {
                                    ui.add_space(1.0);
                                    ui.label(*step);
                                });
                            });
                        }
                        ui.add_space(4.0);
                        ui.label(RichText::new(page.note).size(13.5).color(p.muted));
                    });
                ui.add_space(8.0);
                ui.horizontal(|ui| {
                    let size = vec2(112.0, 42.0);
                    let back = egui::Button::new("Назад").corner_radius(21).min_size(size);
                    if ui.add_enabled(self.manual.page > 0, back).clicked() {
                        self.manual.page -= 1;
                    }
                    let next = RichText::new(if self.manual.page == last {
                        "Понятно"
                    } else {
                        "Дальше"
                    });
                    let next = egui::Button::new(next.font(bold(15.0)).color(p.on_lime))
                        .fill(p.lime)
                        .corner_radius(21)
                        .min_size(vec2(140.0, 42.0));
                    if ui.add(next).clicked() {
                        if self.manual.page == last {
                            self.manual.open = false;
                        } else {
                            self.manual.page += 1;
                        }
                    }
                    ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                        let close = egui::Button::new("Закрыть").corner_radius(21);
                        if self.manual.page < last && ui.add(close.min_size(size)).clicked() {
                            self.manual.open = false;
                        }
                    });
                });
            });
        let (left, right) = ctx.input(|input| {
            (
                input.key_pressed(egui::Key::ArrowLeft),
                input.key_pressed(egui::Key::ArrowRight),
            )
        });
        if right {
            self.manual.page = (self.manual.page + 1).min(last);
        }
        if left {
            self.manual.page = self.manual.page.saturating_sub(1);
        }
        if modal.should_close() {
            self.manual.open = false;
        }
    }
}

fn badge(painter: &Painter, center: Pos2, number: usize, p: Palette) {
    painter.circle_filled(center, 11.0, p.accent);
    painter.text(center, Align2::CENTER_CENTER, number, bold(13.0), p.surface);
}

/// Simplified windows. Coordinates count from the corner of the picture.
struct Sketch {
    painter: Painter,
    rect: Rect,
    p: Palette,
}

impl Sketch {
    fn at(&self, x: f32, y: f32) -> Pos2 {
        self.rect.min + vec2(x, y)
    }

    fn area(&self, x: f32, y: f32, width: f32, height: f32) -> Rect {
        Rect::from_min_size(self.at(x, y), vec2(width, height))
    }

    fn text(&self, x: f32, y: f32, text: &str, size: f32, color: Color32) {
        self.painter.text(
            self.at(x, y),
            Align2::LEFT_CENTER,
            text,
            FontId::proportional(size),
            color,
        );
    }

    fn title(&self, x: f32, y: f32, text: &str) {
        self.painter.text(
            self.at(x, y),
            Align2::LEFT_CENTER,
            text,
            bold(13.0),
            self.p.ink,
        );
    }

    fn window(&self, area: Rect, title: &str) {
        self.painter.rect(
            area,
            12,
            self.p.surface,
            Stroke::new(1.0_f32, self.p.border),
            StrokeKind::Inside,
        );
        for dot in 0..3 {
            self.painter.circle_filled(
                area.min + vec2(14.0 + dot as f32 * 10.0, 13.0),
                3.0,
                self.p.border,
            );
        }
        self.painter.text(
            pos2(area.center().x, area.top() + 13.0),
            Align2::CENTER_CENTER,
            title,
            bold(11.5),
            self.p.muted,
        );
    }

    fn field(&self, area: Rect, text: &str) {
        self.painter.rect_filled(area, 8, self.p.soft);
        self.painter.text(
            area.left_center() + vec2(10.0, 0.0),
            Align2::LEFT_CENTER,
            text,
            FontId::proportional(13.0),
            self.p.ink,
        );
    }

    /// `press` marks what has to be clicked now.
    fn button(&self, area: Rect, text: &str, press: bool) {
        let p = self.p;
        self.painter
            .rect_filled(area, 9, if press { p.lime } else { p.soft });
        if press {
            self.painter.rect_stroke(
                area.expand(3.0),
                11,
                Stroke::new(2.0_f32, p.accent),
                StrokeKind::Outside,
            );
        }
        self.painter.text(
            area.center(),
            Align2::CENTER_CENTER,
            text,
            bold(12.5),
            if press { p.on_lime } else { p.muted },
        );
    }

    fn pointer(&self, x: f32, y: f32) {
        paint_pointer(&self.painter, self.at(x, y), 22.0, self.p.lime, self.p.ink);
    }

    fn mark(&self, x: f32, y: f32, number: usize) {
        badge(&self.painter, self.at(x, y), number, self.p);
    }

    fn arrow(&self, from: Pos2, to: Pos2) {
        let line = Stroke::new(2.0_f32, self.p.accent);
        let back = (to - from).normalized() * 9.0;
        self.painter.line_segment([from, to], line);
        for turn in [-0.6, 0.6] {
            let side = egui::emath::Rot2::from_angle(turn) * back;
            self.painter.line_segment([to, to - side], line);
        }
    }

    fn app_row(&self, area: Rect, name: &str) {
        self.painter.rect_filled(area, 8, self.p.soft);
        let icon = Rect::from_center_size(area.left_center() + vec2(18.0, 0.0), vec2(16.0, 16.0));
        self.painter.rect_filled(icon, 5, self.p.mint);
        self.painter.text(
            area.left_center() + vec2(34.0, 0.0),
            Align2::LEFT_CENTER,
            name,
            FontId::proportional(13.0),
            self.p.ink,
        );
    }

    fn paint(&self, picture: Picture) {
        let p = self.p;
        self.painter.rect_filled(self.rect, 16, p.sky);
        match picture {
            Picture::Idea => {
                self.window(self.area(20.0, 34.0, 220.0, 168.0), "Keyscribe");
                self.field(self.area(36.0, 72.0, 188.0, 64.0), "Hello! ¡Hola, señor!");
                self.button(self.area(36.0, 152.0, 112.0, 32.0), "Начать набор", true);
                self.mark(224.0, 72.0, 1);
                self.arrow(self.at(252.0, 118.0), self.at(308.0, 118.0));
                self.window(self.area(320.0, 34.0, 220.0, 168.0), "Citrix");
                self.field(self.area(336.0, 72.0, 188.0, 64.0), "Hello! ¡Hola, se");
                self.painter.line_segment(
                    [self.at(438.0, 96.0), self.at(438.0, 113.0)],
                    Stroke::new(1.5_f32, p.accent),
                );
                self.mark(524.0, 72.0, 3);
                self.pointer(456.0, 112.0);
                self.mark(456.0, 160.0, 2);
            }
            Picture::OldAccess => {
                self.window(self.area(70.0, 28.0, 420.0, 180.0), "Универсальный доступ");
                for (row, name) in ["Keyscribe", "Другое приложение"].into_iter().enumerate()
                {
                    let top = 70.0 + row as f32 * 52.0;
                    self.app_row(self.area(90.0, top, 380.0, 40.0), name);
                    let on = row == 0;
                    let switch = self.area(418.0, top + 10.0, 38.0, 20.0);
                    self.painter
                        .rect_filled(switch, 10, if on { p.lime } else { p.border });
                    let side = if on { 28.0 } else { 10.0 };
                    self.painter
                        .circle_filled(switch.min + vec2(side, 10.0), 8.0, p.surface);
                }
                self.mark(400.0, 90.0, 2);
                self.pointer(446.0, 92.0);
            }
            Picture::AccessList => {
                self.window(
                    self.area(20.0, 22.0, 300.0, 192.0),
                    "System & App Protection Override",
                );
                self.text(38.0, 56.0, "Приложения с полным доступом", 12.5, p.muted);
                self.painter
                    .rect_filled(self.area(36.0, 72.0, 268.0, 92.0), 8, p.soft);
                self.text(130.0, 118.0, "No Items", 13.0, p.muted);
                self.button(self.area(38.0, 176.0, 30.0, 26.0), "+", true);
                self.button(self.area(76.0, 176.0, 30.0, 26.0), "−", false);
                self.mark(22.0, 189.0, 2);
                self.arrow(self.at(118.0, 189.0), self.at(338.0, 128.0));
                self.painter.rect(
                    self.area(346.0, 44.0, 194.0, 132.0),
                    12,
                    p.surface,
                    Stroke::new(1.0_f32, p.border),
                    StrokeKind::Inside,
                );
                self.text(362.0, 64.0, "Recently Requested", 12.0, p.muted);
                let row = self.area(356.0, 80.0, 174.0, 34.0);
                self.app_row(row, "Keyscribe.app");
                self.painter.rect_stroke(
                    row.expand(2.0),
                    10,
                    Stroke::new(2.0_f32, p.accent),
                    StrokeKind::Outside,
                );
                self.text(362.0, 146.0, "Applications…", 13.0, p.ink);
                self.mark(540.0, 97.0, 3);
                self.pointer(480.0, 98.0);
            }
            Picture::AccessChoice => {
                self.window(self.area(80.0, 18.0, 400.0, 200.0), "macOS");
                self.title(104.0, 54.0, "Что разрешить Keyscribe?");
                self.button(self.area(104.0, 78.0, 352.0, 42.0), "Choose Apps", false);
                self.button(
                    self.area(104.0, 144.0, 352.0, 42.0),
                    "Override System Protections",
                    true,
                );
                let red = Stroke::new(3.0_f32, Color32::from_rgb(214, 72, 58));
                for turn in [-1.0, 1.0] {
                    self.painter.line_segment(
                        [
                            self.at(432.0, 99.0 - 9.0 * turn),
                            self.at(450.0, 99.0 + 9.0 * turn),
                        ],
                        red,
                    );
                }
                self.mark(82.0, 165.0, 1);
                self.pointer(388.0, 168.0);
            }
            Picture::AccessConfirm => {
                self.window(self.area(20.0, 30.0, 160.0, 172.0), "macOS");
                for row in 0..3 {
                    self.painter.rect_filled(
                        self.area(
                            36.0,
                            66.0 + row as f32 * 20.0,
                            128.0 - row as f32 * 22.0,
                            8.0,
                        ),
                        4,
                        p.soft,
                    );
                }
                self.button(self.area(94.0, 158.0, 68.0, 28.0), "OK", true);
                self.mark(66.0, 172.0, 1);
                self.arrow(self.at(186.0, 116.0), self.at(206.0, 116.0));
                self.window(self.area(212.0, 30.0, 160.0, 172.0), "macOS");
                self.text(228.0, 66.0, "Пароль Mac", 12.5, p.muted);
                self.field(self.area(228.0, 80.0, 128.0, 32.0), "••••••••");
                self.button(self.area(286.0, 158.0, 68.0, 28.0), "Allow", true);
                self.mark(258.0, 172.0, 2);
                self.arrow(self.at(378.0, 116.0), self.at(398.0, 116.0));
                self.window(self.area(404.0, 30.0, 140.0, 172.0), "Keyscribe");
                self.text(420.0, 82.0, "Полный доступ", 12.5, p.ink);
                self.painter.text(
                    self.at(420.0, 104.0),
                    Align2::LEFT_CENTER,
                    "Готово",
                    bold(16.0),
                    p.accent,
                );
                self.mark(494.0, 104.0, 3);
            }
            Picture::Languages => {
                self.window(self.area(90.0, 10.0, 380.0, 216.0), "Окружение и язык");
                self.field(self.area(110.0, 36.0, 340.0, 28.0), "macOS / Citrix с Mac");
                self.mark(90.0, 50.0, 1);
                self.field(self.area(110.0, 74.0, 165.0, 28.0), "English US");
                self.field(self.area(285.0, 74.0, 165.0, 28.0), "Испанская (Испания)");
                self.mark(90.0, 88.0, 2);
                self.text(
                    110.0,
                    122.0,
                    "Какой из них включён там сейчас",
                    12.5,
                    p.muted,
                );
                self.button(self.area(110.0, 138.0, 110.0, 30.0), "English US", true);
                self.button(
                    self.area(234.0, 138.0, 160.0, 30.0),
                    "Испанская (Испания)",
                    false,
                );
                self.mark(90.0, 153.0, 3);
                self.field(
                    self.area(110.0, 184.0, 340.0, 28.0),
                    "Ctrl + Option + Space",
                );
                self.mark(90.0, 198.0, 4);
                self.pointer(196.0, 156.0);
            }
            Picture::Start => {
                self.window(self.area(70.0, 14.0, 420.0, 208.0), "Keyscribe");
                self.field(self.area(90.0, 42.0, 380.0, 72.0), "Hello! ¡Hola, señor!");
                self.mark(70.0, 78.0, 1);
                let square = self.area(92.0, 128.0, 18.0, 18.0);
                self.painter.rect(
                    square,
                    5,
                    p.lime,
                    Stroke::new(1.5_f32, p.muted),
                    StrokeKind::Inside,
                );
                self.painter.add(egui::Shape::line(
                    vec![
                        square.min + vec2(4.5, 9.0),
                        square.min + vec2(8.0, 12.5),
                        square.min + vec2(13.5, 6.0),
                    ],
                    Stroke::new(2.0_f32, p.on_lime),
                ));
                self.text(120.0, 137.0, "Текущий язык отмечен верно", 13.0, p.ink);
                self.mark(70.0, 137.0, 2);
                self.button(self.area(92.0, 164.0, 150.0, 40.0), "Начать набор", true);
                self.mark(70.0, 184.0, 3);
                self.pointer(206.0, 186.0);
            }
            Picture::Target => {
                self.window(self.area(20.0, 34.0, 150.0, 168.0), "Keyscribe");
                self.painter.text(
                    self.at(95.0, 112.0),
                    Align2::CENTER_CENTER,
                    "5",
                    bold(52.0),
                    p.ink,
                );
                self.text(48.0, 160.0, "Выбери окно", 13.0, p.muted);
                self.mark(150.0, 72.0, 1);
                self.arrow(self.at(182.0, 118.0), self.at(218.0, 118.0));
                self.window(self.area(230.0, 20.0, 310.0, 196.0), "Citrix");
                self.text(250.0, 58.0, "Комментарий", 12.5, p.muted);
                let field = self.area(248.0, 72.0, 274.0, 78.0);
                self.field(field, "");
                self.painter.rect_stroke(
                    field,
                    8,
                    Stroke::new(2.0_f32, p.accent),
                    StrokeKind::Inside,
                );
                self.painter.line_segment(
                    [self.at(262.0, 84.0), self.at(262.0, 102.0)],
                    Stroke::new(1.5_f32, p.ink),
                );
                self.painter.circle_stroke(
                    self.at(330.0, 112.0),
                    15.0,
                    Stroke::new(2.0_f32, p.accent),
                );
                self.pointer(330.0, 112.0);
                self.mark(372.0, 118.0, 2);
                self.button(self.area(446.0, 172.0, 76.0, 28.0), "Save", false);
            }
            Picture::Stop => {
                let mut row = 0.0;
                let shortcuts: Vec<&str> = crate::STOP_LABEL.split('\n').collect();
                let first = 70.0 - (shortcuts.len() - 1) as f32 * 40.0;
                for shortcut in &shortcuts {
                    let mut left = 150.0;
                    for key in shortcut.split('+').map(str::trim) {
                        let width = 34.0 + key.chars().count() as f32 * 9.0;
                        let cap = self.area(left, first + row, width, 40.0);
                        self.painter
                            .rect_filled(cap.translate(vec2(0.0, 4.0)), 10, p.border);
                        self.painter.rect_filled(cap, 10, p.surface);
                        self.painter.text(
                            cap.center(),
                            Align2::CENTER_CENTER,
                            key,
                            bold(16.0),
                            p.ink,
                        );
                        left += width + 12.0;
                    }
                    row += 56.0;
                }
                self.mark(122.0, first + 20.0, 1);
                self.window(self.area(150.0, 166.0, 230.0, 54.0), "Keyscribe");
                self.text(166.0, 202.0, "Остановлено", 13.0, p.ink);
                self.mark(122.0, 193.0, 2);
                self.pointer(330.0, 196.0);
            }
            Picture::Cycle => {
                self.window(self.area(30.0, 14.0, 290.0, 208.0), "Цикл действий");
                for (row, (name, value)) in [
                    ("Клик", "520, 420"),
                    ("Клавиши", "Ctrl + C"),
                    ("Пауза", "800 мс"),
                    ("Клавиши", "Enter"),
                ]
                .into_iter()
                .enumerate()
                {
                    let top = 40.0 + row as f32 * 34.0;
                    self.painter
                        .rect_filled(self.area(48.0, top, 254.0, 28.0), 8, p.soft);
                    self.title(60.0, top + 14.0, &format!("{}. {name}", row + 1));
                    self.text(180.0, top + 14.0, value, 13.0, p.ink);
                }
                self.button(self.area(48.0, 182.0, 126.0, 28.0), "Добавить шаг", true);
                self.mark(30.0, 196.0, 1);
                self.window(self.area(350.0, 14.0, 180.0, 118.0), "Нужное окно");
                self.field(self.area(366.0, 44.0, 148.0, 30.0), "");
                self.pointer(430.0, 58.0);
                self.mark(470.0, 90.0, 2);
                self.window(self.area(350.0, 148.0, 180.0, 74.0), "Повторы");
                self.text(368.0, 192.0, "Повторов:", 13.0, p.ink);
                self.field(self.area(444.0, 178.0, 50.0, 28.0), "10");
                self.mark(512.0, 192.0, 3);
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn access_pages_match_the_system_and_open_second() {
        assert_eq!(pages(false, false).len(), 7);
        assert_eq!(pages(true, false)[1].picture, Some(Picture::OldAccess));
        assert_eq!(pages(true, true)[1].picture, Some(Picture::AccessList));
        let mut manual = Manual::default();
        manual.open_access();
        assert_eq!((manual.open, manual.page), (true, 1));
    }
}
