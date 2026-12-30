Apply this design to the interface I describe next. Keep the existing behaviour and texts; change only the presentation.

# Idea

A light, airy workspace with one memorable object: a floating keyboard that types the user's own text. Everything around it is calm. White cards rest on a pale mint sky, and a single lime colour marks only what is active or can be pressed now.

# Colours

| Role | Light | Dark |
| --- | --- | --- |
| Background | #F3F8F5 | #0E1814 |
| Sky, top of the gradient | #D6EEE3 | #19362B |
| Card | #FFFFFF | #17251F |
| Field, quiet button | #F0F6F2 | #1F3129 |
| Border, side of a key | #D9E5DE | #2F463C |
| Text | #143027 | #EDF6F0 |
| Secondary text | #52695F | #A4BBAE |
| Green for links, lines and focus | #007048 | #7FDDB2 |
| Mint, hover | #CDEDDE | #244E3D |
| Lime, active and primary action | #D6F56A | #CFF25E |
| Text on lime | #182E10 | #182E10 |

Lime is only for the selected section, the selected option, the primary button, a ticked box and the key being pressed. Do not use it as decoration.

# Typography

Onest for everything, Regular 400 and SemiBold 600; it covers Latin and Cyrillic. Headline 27/34 SemiBold, large figures 21 SemiBold, countdown 52 SemiBold, card title 17 SemiBold, body 15, secondary 13.5, notes 12.5. Monospace only for the source text and the text ribbon. Sentence case, no capitals for labels.

# Layout

- Left column 248 px on the card colour, without a dividing line: brand, three sections, emergency stop drawn as small keys, theme switch, footer.
- Workspace: headline, three calculated figures and the keyboard side by side directly on the sky, without a card. Below 760 px the keyboard moves under the headline.
- Settings in white cards, radius 20, padding 20. Fields radius 14, buttons 10, primary button is a pill 46 px high.
- Controls of the run live in a floating panel at the bottom, radius 24.
- Shadow: 8 px down, 28 px blur, about 8% of a dark green. No borders around cards.

# Keyboard

Five rows of 15 units. A key is two plates: a side 3 px lower in the border colour and a face with radius 8. Legends follow the current layout and change with it; European and Brazilian layouts get their extra key next to Shift. A cycle uses a lower keyboard, because the small screen stands above it. Above the keyboard a ribbon shows typed text, the current character on lime, and upcoming text.

# Small screen of the cycle

A white plate 186 px high with a mint desktop and one plain window inside. The pointer travels to the point of the step along a dashed line in 0.55 s, a click spreads rings and shows a mouse with the pressed button filled, a key combination appears as large keycaps, a pause as an emptying ring with seconds. The line below names the step in words. Until there is a visible step, an example plays and says so.

# Instructions

A dialog 560 px wide, one step per page: a drawn window on mint, numbers in green circles that match the numbered text, one lime button to press, then Back, Next and Close.

# Motion

- A pressed key sinks 2 px, turns lime and fades back in 0.45 s.
- The typed letter leaves its key in a small lime circle, rises 34 px and dissolves in 0.8 s.
- The countdown lights the digit keys.
- Mouse mode replaces the keyboard with a pointer that draws a real random curve inside a white area.
- At most 24 frames per second. The preview stops when the window loses focus and has a pause button. A real run shows real progress, never an imitation.

# Accessibility

Text contrast at least 4.5:1 in both themes. Visible 2 px green focus. Every control works from the keyboard. State is never shown by colour alone: a tick, a fill and a label change together.
