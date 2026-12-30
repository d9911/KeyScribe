//! Timeline of a run: what is pressed, when, and how long everything takes.
//! It never sends anything; the interface uses it for the preview and the estimates.
use crate::{
    cycle::{Cycle, Step},
    keyboard::{Action, Layout, Stroke},
    shortcut::{Modifier, Shortcut, ShortcutKey},
};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Tempo {
    pub hold_ms: u64,
    pub interval_ms: u64,
    pub switch_delay_ms: u64,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum Beat {
    /// A key of the source text; `index` counts characters, CRLF being one.
    Type {
        index: usize,
        character: char,
        stroke: Stroke,
    },
    /// An accent key before the letter.
    Part(Stroke),
    Switch(Layout),
    Step(usize),
}

#[derive(Clone, Debug, Default)]
pub struct Timeline {
    pub beats: Vec<(u64, Beat)>,
    pub characters: Vec<char>,
    pub switches: usize,
    pub total_ms: u64,
}

/// Characters as they are typed: every line break is one Enter.
pub fn typed_characters(text: &str) -> Vec<char> {
    let mut previous = None;
    let mut result = Vec::new();
    for character in text.chars() {
        if !(character == '\n' && previous == Some('\r')) {
            result.push(if character == '\r' { '\n' } else { character });
        }
        previous = Some(character);
    }
    result
}

impl Timeline {
    pub fn text(text: &str, actions: &[Action], shortcut: Shortcut, tempo: Tempo) -> Self {
        let mut timeline = Self {
            characters: typed_characters(text),
            ..Self::default()
        };
        let mut index = 0;
        for action in actions {
            let (beat, duration) = match action {
                Action::Key(stroke) => {
                    let Some(&character) = timeline.characters.get(index) else {
                        break;
                    };
                    index += 1;
                    (
                        Beat::Type {
                            index: index - 1,
                            character,
                            stroke: *stroke,
                        },
                        tempo.hold_ms + tempo.interval_ms,
                    )
                }
                Action::Part(stroke) => (Beat::Part(*stroke), tempo.hold_ms + tempo.interval_ms),
                Action::SwitchLayout(layout) => {
                    timeline.switches += 1;
                    (
                        Beat::Switch(*layout),
                        shortcut.keys().len() as u64 * tempo.hold_ms + tempo.switch_delay_ms,
                    )
                }
            };
            timeline.beats.push((timeline.total_ms, beat));
            timeline.total_ms += duration;
        }
        timeline
    }

    /// One repetition, slow enough to see every step; the estimate uses `cycle_duration_ms`.
    pub fn cycle(steps: &[Step]) -> Self {
        let mut timeline = Self::default();
        for (index, step) in steps.iter().enumerate() {
            timeline.beats.push((timeline.total_ms, Beat::Step(index)));
            timeline.total_ms += step_show_ms(step);
        }
        timeline
    }
}

pub fn step_show_ms(step: &Step) -> u64 {
    match step {
        Step::Wait(ms) => (*ms).clamp(700, 1500),
        Step::Press(_) => 1100,
        Step::Click { .. } => 1400,
        Step::Move { .. } => 1000,
    }
}

pub fn step_duration_ms(step: &Step, tempo: Tempo) -> u64 {
    match step {
        Step::Wait(ms) => *ms,
        Step::Press(shortcut) => shortcut.keys().len() as u64 * tempo.hold_ms + tempo.interval_ms,
        Step::Click { double, .. } => {
            tempo.hold_ms * if *double { 2 } else { 1 }
                + if *double { 60 } else { 0 }
                + tempo.interval_ms
        }
        Step::Move { .. } => tempo.interval_ms,
    }
}

pub fn cycle_duration_ms(cycle: &Cycle, tempo: Tempo) -> u64 {
    let once: u64 = cycle
        .steps
        .iter()
        .map(|step| step_duration_ms(step, tempo))
        .sum();
    let repetitions = u64::from(cycle.repetitions);
    once * repetitions + cycle.between_ms * repetitions.saturating_sub(1)
}

/// Set-1 codes of the keys in a shortcut; the drawn keyboard uses the same codes.
pub fn shortcut_codes(shortcut: Shortcut) -> Vec<u16> {
    shortcut
        .keys()
        .into_iter()
        .map(|key| match key {
            ShortcutKey::Modifier(Modifier::Control) => 0x1d,
            ShortcutKey::Modifier(Modifier::Alt) => 0x38,
            ShortcutKey::Modifier(Modifier::Shift) => 0x2a,
            ShortcutKey::Modifier(Modifier::Meta) => 0xe05b,
            ShortcutKey::Key(stroke) => stroke.windows,
        })
        .collect()
}

pub fn duration_label(ms: u64) -> String {
    let seconds = ms.div_ceil(1000);
    match seconds {
        0..=59 => format!("{seconds} с"),
        60..=3599 if seconds.is_multiple_of(60) => format!("{} мин", seconds / 60),
        60..=3599 => format!("{} мин {:02} с", seconds / 60, seconds % 60),
        _ => format!("{} ч {:02} мин", seconds / 3600, seconds % 3600 / 60),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::keyboard::prepare_plan;

    const TEMPO: Tempo = Tempo {
        hold_ms: 25,
        interval_ms: 100,
        switch_delay_ms: 400,
    };

    #[test]
    fn text_timeline_counts_keys_switches_and_line_breaks() {
        let text = "aЯ\r\nb";
        let plan = prepare_plan(text, Layout::Us, Some(Layout::Russian)).expect("plan");
        let timeline = Timeline::text(text, &plan, Shortcut::WIN_SPACE, TEMPO);
        assert_eq!(timeline.characters, ['a', 'Я', '\n', 'b']);
        assert_eq!(timeline.switches, 2);
        // 4 keys × 125 ms + 2 switches × (2 keys × 25 ms + 400 ms).
        assert_eq!(timeline.total_ms, 4 * 125 + 2 * 450);
        assert_eq!(timeline.beats[1], (125, Beat::Switch(Layout::Russian)));
        assert!(matches!(
            timeline.beats[2],
            (
                575,
                Beat::Type {
                    index: 1,
                    character: 'Я',
                    ..
                }
            )
        ));
    }

    #[test]
    fn cycle_duration_includes_pauses_only_between_repetitions() {
        let cycle = Cycle {
            steps: vec![Step::Wait(500), Step::Move { x: 1, y: 1 }],
            repetitions: 3,
            between_ms: 1000,
        };
        assert_eq!(cycle_duration_ms(&cycle, TEMPO), 3 * 600 + 2 * 1000);
        assert_eq!(Timeline::cycle(&cycle.steps).total_ms, 700 + 1000);
    }

    #[test]
    fn durations_are_rounded_up_and_readable() {
        assert_eq!(duration_label(0), "0 с");
        assert_eq!(duration_label(1001), "2 с");
        assert_eq!(duration_label(60_000), "1 мин");
        assert_eq!(duration_label(61_000), "1 мин 01 с");
        assert_eq!(duration_label(3_660_000), "1 ч 01 мин");
    }
}
