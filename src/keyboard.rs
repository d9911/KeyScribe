use std::{collections::HashMap, fmt, sync::OnceLock};

/// Windows layouts. The data comes from Unicode CLDR, see scripts/generate-layouts.py.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Hash)]
pub enum Layout {
    #[default]
    Us,
    Uk,
    Russian,
    Ukrainian,
    Spanish,
    SpanishLatin,
    French,
    German,
    Italian,
    Portuguese,
    Brazilian,
    Polish,
    Dutch,
    Turkish,
    Czech,
    Swedish,
    Norwegian,
    Danish,
    Finnish,
    Greek,
    Hungarian,
    Romanian,
    Vietnamese,
    Thai,
    Korean,
}

impl Layout {
    pub const ALL: [Self; 25] = [
        Self::Us,
        Self::Uk,
        Self::Russian,
        Self::Ukrainian,
        Self::Spanish,
        Self::SpanishLatin,
        Self::French,
        Self::German,
        Self::Italian,
        Self::Portuguese,
        Self::Brazilian,
        Self::Polish,
        Self::Dutch,
        Self::Turkish,
        Self::Czech,
        Self::Swedish,
        Self::Norwegian,
        Self::Danish,
        Self::Finnish,
        Self::Greek,
        Self::Hungarian,
        Self::Romanian,
        Self::Vietnamese,
        Self::Thai,
        Self::Korean,
    ];

    fn describe(self) -> [&'static str; 5] {
        match self {
            Self::Us => ["us", "English US", "EN", "", "Hello!"],
            Self::Uk => ["uk", "Английская (Великобритания)", "GB", "", "Hello!"],
            Self::Russian => ["russian", "Русская ЙЦУКЕН", "RU", "", "Привет!"],
            Self::Ukrainian => ["ukrainian", "Украинская", "UA", "В Windows это Ukrainian (Enhanced).", "Привіт!"],
            Self::Spanish => ["spanish", "Испанская (Испания)", "ES", "", "¡Hola, señor!"],
            Self::SpanishLatin => ["spanish-latin", "Испанская (Латинская Америка)", "LA", "", "¡Hola, señor!"],
            Self::French => ["french", "Французская AZERTY", "FR", "В Windows это обычная French. Букв É, Ç и œ на ней нет.", "Où êtes-vous ?"],
            Self::German => ["german", "Немецкая", "DE", "", "Schöne Grüße!"],
            Self::Italian => ["italian", "Итальянская", "IT", "На ней нет знаков ~ и `, а также заглавных À È É Ì Ò Ù.", "Così è, ciao!"],
            Self::Portuguese => ["portuguese", "Португальская (Португалия)", "PT", "", "Olá, coração!"],
            Self::Brazilian => ["brazilian", "Португальская (Бразилия, ABNT2)", "BR", "Знаки / и ? стоят на отдельной клавише ABNT2.", "Olá, coração!"],
            Self::Polish => ["polish", "Польская (программиста)", "PL", "В Windows это Polish (Programmers).", "Cześć, żółw!"],
            Self::Dutch => ["dutch", "Нидерландская", "NL", "В Windows это Dutch, а не United States-International.", "Hallo, reünie!"],
            Self::Turkish => ["turkish", "Турецкая Q", "TR", "", "Merhaba, nasılsın?"],
            Self::Czech => ["czech", "Чешская", "CZ", "", "Dobrý den, příteli!"],
            Self::Swedish => ["swedish", "Шведская", "SE", "", "Hej på dig!"],
            Self::Norwegian => ["norwegian", "Норвежская", "NO", "", "Hei på deg!"],
            Self::Danish => ["danish", "Датская", "DK", "", "Hej, smørrebrød!"],
            Self::Finnish => ["finnish", "Финская", "FI", "", "Hyvää päivää!"],
            Self::Greek => ["greek", "Греческая", "GR", "", "Καλημέρα!"],
            Self::Hungarian => ["hungarian", "Венгерская", "HU", "", "Jó napot, tűz!"],
            Self::Romanian => ["romanian", "Румынская", "RO", "В Windows это Romanian (Standard).", "Bună ziua, știință!"],
            Self::Vietnamese => ["vietnamese", "Вьетнамская", "VN", "Нужна раскладка Vietnamese, а не Telex. Тон набирается отдельной клавишей после буквы.", "Tiếng Việt!"],
            Self::Thai => ["thai", "Тайская", "TH", "", "สวัสดี"],
            Self::Korean => ["korean", "Корейская (2-set)", "KR", "Перед запуском включи в корейской IME режим 한. Буквы складываются в слоги самой системой.", "안녕하세요!"],
        }
    }

    /// Section in assets/layouts/windows.txt.
    fn id(self) -> &'static str {
        self.describe()[0]
    }

    pub fn name(self) -> &'static str {
        self.describe()[1]
    }

    pub fn short(self) -> &'static str {
        self.describe()[2]
    }

    /// What to check in the target window; empty when there is nothing special.
    pub fn note(self) -> &'static str {
        self.describe()[3]
    }

    /// Short greeting for the preview.
    pub fn sample(self) -> &'static str {
        self.describe()[4]
    }

    /// Whether the character can be typed in this layout.
    pub fn supports(self, character: char) -> bool {
        self.strokes(character).is_some()
    }

    /// Letter drawn on a key of this layout.
    pub fn legend(self, code: u16) -> Option<char> {
        self.table().legends.get(&code).copied()
    }

    /// Whether the layout uses a key that ordinary US keyboards do not have.
    pub fn has_key(self, code: u16) -> bool {
        self.table().needs.contains(&code)
    }

    fn table(self) -> &'static Table {
        static TABLES: OnceLock<HashMap<&'static str, Table>> = OnceLock::new();
        &TABLES.get_or_init(|| parse(include_str!("../assets/layouts/windows.txt")))[self.id()]
    }

    /// Keys for one character: one press, or an accent key and then a letter.
    fn strokes(self, character: char) -> Option<Vec<Stroke>> {
        let characters = &self.table().characters;
        if let Some(strokes) = characters.get(&character) {
            return Some(strokes.clone());
        }
        if self != Self::Korean {
            return None;
        }
        let mut result = Vec::new();
        for letter in hangul_letters(character)?.chars() {
            result.extend(characters.get(&letter)?);
        }
        Some(result)
    }
}

#[derive(Default)]
struct Table {
    characters: HashMap<char, Vec<Stroke>>,
    legends: HashMap<u16, char>,
    /// Keys without which some character of the layout cannot be typed.
    needs: Vec<u16>,
}

fn parse(source: &'static str) -> HashMap<&'static str, Table> {
    const BROKEN: &str = "assets/layouts/windows.txt is generated and must be valid";
    let character = |text: &str| {
        u32::from_str_radix(text, 16)
            .ok()
            .and_then(char::from_u32)
            .expect(BROKEN)
    };
    let mut tables: HashMap<&'static str, Table> = HashMap::new();
    let mut table = None;
    for line in source.lines().filter(|line| !line.starts_with('#')) {
        if let Some(id) = line.strip_prefix('[') {
            table = Some(tables.entry(id.trim_end_matches(']')).or_default());
            continue;
        }
        let table = table.as_mut().expect(BROKEN);
        let (key, value) = line.split_once(' ').expect(BROKEN);
        if let Some(code) = key.strip_prefix('=') {
            let code = u16::from_str_radix(code, 16).expect(BROKEN);
            table.legends.insert(code, character(value));
            continue;
        }
        let strokes: Vec<Stroke> = value
            .split(' ')
            .map(|stroke| {
                let (code, level) = stroke.split_at(2);
                let windows = u16::from_str_radix(code, 16).expect(BROKEN);
                Stroke {
                    windows,
                    mac: mac_code(windows).expect(BROKEN),
                    shift: level.contains('s'),
                    altgr: level.contains('g'),
                }
            })
            .collect();
        for stroke in &strokes {
            if EXTRA_KEYS.iter().any(|(code, _)| *code == stroke.windows)
                && !table.needs.contains(&stroke.windows)
            {
                table.needs.push(stroke.windows);
            }
        }
        table.characters.insert(character(key), strokes);
    }
    tables
}

const SYLLABLES: std::ops::RangeInclusive<char> = '가'..='힣';
const JAMO: std::ops::RangeInclusive<char> = 'ㄱ'..='ㅣ';

/// 한 is typed as ㅎ, ㅏ, ㄴ; complex letters are typed as their parts.
fn hangul_letters(character: char) -> Option<String> {
    const LEADS: &str = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ";
    const VOWELS: [&str; 21] = [
        "ㅏ", "ㅐ", "ㅑ", "ㅒ", "ㅓ", "ㅔ", "ㅕ", "ㅖ", "ㅗ", "ㅗㅏ", "ㅗㅐ", "ㅗㅣ", "ㅛ", "ㅜ",
        "ㅜㅓ", "ㅜㅔ", "ㅜㅣ", "ㅠ", "ㅡ", "ㅡㅣ", "ㅣ",
    ];
    const TAILS: [&str; 28] = [
        "", "ㄱ", "ㄲ", "ㄱㅅ", "ㄴ", "ㄴㅈ", "ㄴㅎ", "ㄷ", "ㄹ", "ㄹㄱ", "ㄹㅁ", "ㄹㅂ", "ㄹㅅ",
        "ㄹㅌ", "ㄹㅍ", "ㄹㅎ", "ㅁ", "ㅂ", "ㅂㅅ", "ㅅ", "ㅆ", "ㅇ", "ㅈ", "ㅊ", "ㅋ", "ㅌ", "ㅍ",
        "ㅎ",
    ];
    if !SYLLABLES.contains(&character) {
        return None;
    }
    let index = character as usize - *SYLLABLES.start() as usize;
    let lead = LEADS.chars().nth(index / (VOWELS.len() * TAILS.len()))?;
    let vowel = VOWELS[index / TAILS.len() % VOWELS.len()];
    Some(format!("{lead}{vowel}{}", TAILS[index % TAILS.len()]))
}

/// A separate letter after Hangul would join the previous syllable: 하ㅋ becomes 핰.
fn joins_previous(previous: Option<char>, character: char) -> bool {
    JAMO.contains(&character)
        && previous.is_some_and(|previous| {
            previous != character && (SYLLABLES.contains(&previous) || JAMO.contains(&previous))
        })
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Stroke {
    pub windows: u16,
    pub mac: u16,
    pub shift: bool,
    /// Third level: the right Alt of European layouts.
    pub altgr: bool,
}

impl Stroke {
    pub const fn new(windows: u16, mac: u16, shift: bool) -> Self {
        Self {
            windows,
            mac,
            shift,
            altgr: false,
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Action {
    /// The press that completes a character.
    Key(Stroke),
    /// An earlier press of the same character, such as the accent before a letter.
    Part(Stroke),
    SwitchLayout(Layout),
}

/// A switch assumes exactly two remote layouts and a known starting layout.
/// `second` is the other layout of the pair; without it nothing is switched.
pub fn prepare_plan(
    text: &str,
    initial: Layout,
    second: Option<Layout>,
) -> Result<Vec<Action>, UnsupportedCharacter> {
    build_plan(text, initial, second)
}

#[derive(Debug, PartialEq, Eq)]
pub struct UnsupportedCharacter {
    pub character: char,
    pub line: usize,
    pub column: usize,
}

impl fmt::Display for UnsupportedCharacter {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        let Self {
            character,
            line,
            column,
        } = *self;
        write!(f, "Символа ")?;
        if !character.is_control() {
            write!(f, "«{character}» ")?;
        }
        write!(f, "U+{:04X} нет в выбранных раскладках (строка {line}, столбец {column}). Ничего не отправлено.", character as u32)?;
        let known: Vec<&str> = Layout::ALL
            .into_iter()
            .filter(|layout| layout.supports(character))
            .take(3)
            .map(Layout::name)
            .collect();
        if !known.is_empty() {
            write!(f, " Он есть здесь: {}.", known.join(", "))?;
        }
        Ok(())
    }
}

impl std::error::Error for UnsupportedCharacter {}

// PC set-1 scancodes and macOS ANSI virtual keycodes for the same physical keys.
// Sources: Microsoft Keyboard Scan Code Specification; Apple Events.h (kVK_ANSI_*).
const KEYS: [(u16, u16); 47] = [
    (0x1e, 0x00), // a
    (0x30, 0x0b), // b
    (0x2e, 0x08), // c
    (0x20, 0x02), // d
    (0x12, 0x0e), // e
    (0x21, 0x03), // f
    (0x22, 0x05), // g
    (0x23, 0x04), // h
    (0x17, 0x22), // i
    (0x24, 0x26), // j
    (0x25, 0x28), // k
    (0x26, 0x25), // l
    (0x32, 0x2e), // m
    (0x31, 0x2d), // n
    (0x18, 0x1f), // o
    (0x19, 0x23), // p
    (0x10, 0x0c), // q
    (0x13, 0x0f), // r
    (0x1f, 0x01), // s
    (0x14, 0x11), // t
    (0x16, 0x20), // u
    (0x2f, 0x09), // v
    (0x11, 0x0d), // w
    (0x2d, 0x07), // x
    (0x15, 0x10), // y
    (0x2c, 0x06), // z
    (0x02, 0x12), // 1
    (0x03, 0x13), // 2
    (0x04, 0x14), // 3
    (0x05, 0x15), // 4
    (0x06, 0x17), // 5
    (0x07, 0x16), // 6
    (0x08, 0x1a), // 7
    (0x09, 0x1c), // 8
    (0x0a, 0x19), // 9
    (0x0b, 0x1d), // 0
    (0x0c, 0x1b), // -
    (0x0d, 0x18), // =
    (0x1a, 0x21), // [
    (0x1b, 0x1e), // ]
    (0x27, 0x29), // ;
    (0x28, 0x27), // '
    (0x29, 0x32), // `
    (0x2b, 0x2a), // backslash
    (0x33, 0x2b), // ,
    (0x34, 0x2f), // .
    (0x35, 0x2c), // /
];
/// The key left of Z on ISO keyboards and the slash key of Brazilian ABNT2
/// (kVK_ISO_Section and kVK_JIS_Underscore in Events.h).
const EXTRA_KEYS: [(u16, u16); 2] = [(0x56, 0x0a), (0x73, 0x5e)];

const ENTER: Stroke = Stroke::new(0x1c, 0x24, false);
const TAB: Stroke = Stroke::new(0x0f, 0x30, false);
const SPACE: Stroke = Stroke::new(0x39, 0x31, false);

fn mac_code(windows: u16) -> Option<u16> {
    KEYS.iter()
        .chain(&EXTRA_KEYS)
        .chain(&[(SPACE.windows, SPACE.mac)])
        .find_map(|&(code, mac)| (code == windows).then_some(mac))
}

/// Validate the entire input before any OS events are emitted.
/// CRLF and lone CR each become one Enter. Tabs remain real Tab presses.
pub fn prepare(text: &str, layout: Layout) -> Result<Vec<Stroke>, UnsupportedCharacter> {
    build_plan(text, layout, None).map(|actions| {
        actions
            .into_iter()
            .filter_map(|action| match action {
                Action::Key(stroke) | Action::Part(stroke) => Some(stroke),
                Action::SwitchLayout(_) => None,
            })
            .collect()
    })
}

fn build_plan(
    text: &str,
    mut layout: Layout,
    mut second: Option<Layout>,
) -> Result<Vec<Action>, UnsupportedCharacter> {
    let mut result = Vec::new();
    let mut chars = text.chars().peekable();
    let (mut line, mut column) = (1, 1);
    let mut previous = None;
    while let Some(character) = chars.next() {
        let strokes = match character {
            '\r' | '\n' => {
                if character == '\r' && chars.peek() == Some(&'\n') {
                    chars.next();
                }
                vec![ENTER]
            }
            '\t' => vec![TAB],
            ' ' => vec![SPACE],
            _ => {
                let mut strokes = layout.strokes(character);
                if strokes.is_none() {
                    if let Some(other) = second {
                        strokes = other.strokes(character);
                        if strokes.is_some() {
                            result.push(Action::SwitchLayout(other));
                            second = Some(layout);
                            layout = other;
                        }
                    }
                }
                strokes
                    .filter(|_| !joins_previous(previous, character))
                    .ok_or(UnsupportedCharacter {
                        character,
                        line,
                        column,
                    })?
            }
        };
        if let Some((last, parts)) = strokes.split_last() {
            result.extend(parts.iter().map(|stroke| Action::Part(*stroke)));
            result.push(Action::Key(*last));
        }
        previous = Some(character);
        if matches!(character, '\r' | '\n') {
            line += 1;
            column = 1;
        } else {
            column += 1;
        }
    }
    Ok(result)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn supports_all_printable_ascii_and_actual_control_keys() {
        let text: String = (' '..='~').collect();
        assert_eq!(prepare(&text, Layout::Us).expect("ASCII").len(), 95);
        assert_eq!(
            prepare("a\r\nb\rc\n\t", Layout::Us).expect("lines"),
            vec![
                Stroke::new(0x1e, 0, false),
                Stroke::new(0x1c, 0x24, false),
                Stroke::new(0x30, 0x0b, false),
                Stroke::new(0x1c, 0x24, false),
                Stroke::new(0x2e, 8, false),
                Stroke::new(0x1c, 0x24, false),
                Stroke::new(0x0f, 0x30, false),
            ]
        );
        let mixed = include_str!("../samples/mixed.txt");
        let plan =
            prepare_plan(mixed, Layout::Us, Some(Layout::Russian)).expect("mixed user sample");
        assert_eq!(
            plan.iter()
                .filter(|action| matches!(action, Action::Key(_)))
                .count(),
            mixed.chars().count()
        );
    }

    #[test]
    fn uppercase_and_symbols_use_shift_on_the_same_physical_key() {
        assert_eq!(
            prepare("aA1!", Layout::Us).expect("ASCII"),
            vec![
                Stroke::new(0x1e, 0, false),
                Stroke::new(0x1e, 0, true),
                Stroke::new(2, 0x12, false),
                Stroke::new(2, 0x12, true),
            ]
        );
        // Independent expected physical sequence: US A, RU Я, US #, RU ё,
        // one Enter for CRLF, US z, then RU №Ж and common backslash/Tab.
        assert_eq!(
            prepare_plan("AЯ#ё\r\nz№Ж\\\t", Layout::Us, Some(Layout::Russian)).expect("mixed"),
            vec![
                Action::Key(Stroke::new(0x1e, 0, true)),
                Action::SwitchLayout(Layout::Russian),
                Action::Key(Stroke::new(0x2c, 6, true)),
                Action::SwitchLayout(Layout::Us),
                Action::Key(Stroke::new(4, 0x14, true)),
                Action::SwitchLayout(Layout::Russian),
                Action::Key(Stroke::new(0x29, 0x32, false)),
                Action::Key(Stroke::new(0x1c, 0x24, false)),
                Action::SwitchLayout(Layout::Us),
                Action::Key(Stroke::new(0x2c, 6, false)),
                Action::SwitchLayout(Layout::Russian),
                Action::Key(Stroke::new(4, 0x14, true)),
                Action::Key(Stroke::new(0x27, 0x29, true)),
                Action::Key(Stroke::new(0x2b, 0x2a, false)),
                Action::Key(Stroke::new(0x0f, 0x30, false)),
            ]
        );
    }

    #[test]
    fn russian_maps_letters_and_windows_punctuation() {
        assert_eq!(
            prepare("фФёЁ№.,", Layout::Russian).expect("Russian"),
            vec![
                Stroke::new(0x1e, 0, false),
                Stroke::new(0x1e, 0, true),
                Stroke::new(0x29, 0x32, false),
                Stroke::new(0x29, 0x32, true),
                Stroke::new(4, 0x14, true),
                Stroke::new(0x35, 0x2c, false),
                Stroke::new(0x35, 0x2c, true),
            ]
        );
        let alphabet = "АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯабвгдеёжзийклмнопрстуфхцчшщъыьэюя";
        assert_eq!(
            prepare(alphabet, Layout::Russian).expect("alphabet").len(),
            66
        );
    }

    #[test]
    fn rejects_wrong_layout_emoji_and_hidden_controls_before_typing() {
        let error = prepare("ok\r\n🙂", Layout::Us).expect_err("unsupported");
        assert_eq!((error.line, error.column, error.character), (2, 1, '🙂'));
        for text in ["a\0", "a\u{1b}", "Русский", "\u{00a0}"] {
            assert!(prepare(text, Layout::Us).is_err());
        }
        assert!(prepare("Latin", Layout::Russian).is_err());
        assert!(prepare_plan("Latin", Layout::Russian, None).is_err());
        let error = prepare_plan("AЯ\r\n№🙂", Layout::Us, Some(Layout::Russian))
            .expect_err("unsupported Unicode");
        assert_eq!((error.line, error.column, error.character), (2, 2, '🙂'));
    }

    #[test]
    fn accents_altgr_and_extra_keys_follow_the_windows_layouts() {
        let plan = |text: &str, layout| prepare_plan(text, layout, None).expect("supported");
        let altgr = |windows, mac| Stroke {
            altgr: true,
            ..Stroke::new(windows, mac, false)
        };
        // é in Spanish: the acute key right of Ñ, then E.
        assert_eq!(
            plan("é", Layout::Spanish),
            vec![
                Action::Part(Stroke::new(0x28, 0x27, false)),
                Action::Key(Stroke::new(0x12, 0x0e, false)),
            ]
        );
        assert_eq!(
            plan("@<", Layout::German),
            vec![
                Action::Key(altgr(0x10, 0x0c)),
                Action::Key(Stroke::new(0x56, 0x0a, false)),
            ]
        );
        // A lone accent needs a space after its key.
        assert_eq!(
            plan("^", Layout::German),
            vec![
                Action::Part(Stroke::new(0x29, 0x32, false)),
                Action::Key(SPACE),
            ]
        );
        assert_eq!(
            plan("ł", Layout::Polish),
            vec![Action::Key(altgr(0x26, 0x25))]
        );
        assert_eq!(plan("ế", Layout::Vietnamese).len(), 2);
    }

    #[test]
    fn hangul_is_typed_by_letters_and_ambiguous_letters_are_rejected() {
        let letters = |text| prepare(text, Layout::Korean).map(|strokes| strokes.len());
        assert_eq!(letters("한글"), Ok(6));
        assert_eq!(letters("값과"), Ok(4 + 3));
        assert_eq!(letters("ㅋㅋ ㅠㅠ"), Ok(5));
        assert!(letters("하ㅋ").is_err());
        assert_eq!(hangul_letters('뷁').as_deref(), Some("ㅂㅜㅔㄹㄱ"));
    }

    #[test]
    fn every_layout_types_its_language() {
        for (layout, text) in [
            (Layout::Uk, "£5 #1 @home"),
            (Layout::Ukrainian, "Їжак, ґанок і м'яч"),
            (Layout::Spanish, "¿Qué tal, señor? ¡Año!"),
            (Layout::SpanishLatin, "¿Qué tal, señor? a@b.mx"),
            (Layout::French, "Où êtes-vous ? À l'hôtel, ça va, naïve @"),
            (Layout::German, "Größe: 5 € für Übung @ [x] {y}"),
            (Layout::Italian, "Perché no? Così è la città @ [x] €"),
            (Layout::Portuguese, "Não, coração às três"),
            (Layout::Brazilian, "Não, coração às três / você?"),
            (Layout::Polish, "Zażółć gęślą jaźń"),
            (Layout::Dutch, "Reünie, café, €5"),
            (Layout::Turkish, "Iğdır'da şişe, İstanbul çöğür"),
            (Layout::Czech, "Příliš žluťoučký kůň úpěl"),
            (Layout::Swedish, "Får får får? Åäö é"),
            (Layout::Norwegian, "Blåbærsyltetøy"),
            (Layout::Danish, "Rødgrød med fløde på"),
            (Layout::Finnish, "Hääyöaie, €"),
            (Layout::Greek, "Καλημέρα, τι κάνεις; Ώρα ΐ"),
            (Layout::Hungarian, "Árvíztűrő tükörfúrógép"),
            (Layout::Romanian, "Știință și țară, mâine"),
            (Layout::Vietnamese, "Tiếng Việt rất đẹp, 10₫"),
            (Layout::Thai, "สวัสดีครับ ๑๒๓"),
            (Layout::Korean, "안녕하세요, 읽다"),
        ] {
            if let Err(error) = prepare(text, layout) {
                panic!("{layout:?}: {error}");
            }
        }
        for layout in Layout::ALL {
            assert!(layout.legend(0x1e).is_some(), "{layout:?}");
        }
    }
}
