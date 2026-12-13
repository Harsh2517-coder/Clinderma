# FaceVeda design brief

Written before the redesign, following the "DESIGN.md first" step of
https://blusteak.com/blog/make-website-ui-look-less-ai-slop/ . Every question
that article asks is answered here, so the build has no defaults left to fall
back on. Change a decision here first, then in `static/css/tokens.css`.

## 1. Who it is for, and the one job

| Who | What they must be able to do in 10 seconds |
|---|---|
| Patient (18 to 35, India, mostly on a phone) | See a **Scan my face** button on the first screen, and see how last week went. |
| Doctor (clinic desk, laptop) | See **who is coming today** and **which patients need a look**. |
| Admin (college or clinic office) | See the numbers that matter (patients, scans, visits) and add a doctor. |

The patient path is one straight line, and the same line is reused every week:

```
first time:  Sign up -> Health form -> Scan -> Questions -> Results -> Pick a doctor -> Pick a time -> Home
every week:  Home (Scan my face) -> Scan -> Questions -> Results -> (book a visit only if you want to)
```

Rules that follow from it:

- One primary button per screen, and it is always the next step of that line.
- A patient never has to choose between pages to continue: each step ends in the next one.
- History, visits and the doctor are one click away, never in the way.
- Nothing asks for something the person already gave (the health form is asked once and editable later).

## 2. Direction, in one line

**A clinic notebook, not a SaaS dashboard.** Warm paper, ink-navy type, one leaf-green action colour taken from the logo, editorial headings, hairline rules instead of boxes.

Mood references (for feel, not to copy): the printed look of a good patient-information leaflet, a field notebook with ruled lines, and a magazine's numbered feature sections.

## 3. Hard constraints

| Thing | Decision |
|---|---|
| Base | Paper `#F6F2EA`, second tone `#ECE6D9`, hairline `rgba(20,40,61,.16)` |
| Text | Ink `#14283D`; secondary `#44546A` (7:1 on paper); hint `#5B6A7E` (5:1) |
| Dominant colour | Deep sea-navy `#0D3B52` (headings, active nav, the login panel) |
| The one accent | Leaf green `#1F7A5C` (primary buttons, links, focus). White on it is 5.3:1. |
| Signals only | Amber `#8A5A00`, red `#A3281D`, terracotta `#B5471B`. Never decoration. |
| Display type | **Newsreader** (serif), weight 500, tight, one italic accented word per headline |
| Body type | **Public Sans** (built for plain legibility, with clean numerals for dates and times), 16 px, line 1.6, 70 characters wide at most |
| Radius | 2 px tags, 4 px controls and cards, 8 px for things that float (menu, dialog, toast). Nothing else. |
| Elevation | **Hairline borders only.** One shadow style, used only on things that float. No shadow on cards. |
| Callouts | A 3 px green left rule and serif text (pull-quote style), never a tinted box |
| Icons | One line-icon set, and only where it is a tap target (the phone tab bar). Desktop navigation is text. |
| Buttons | One filled primary. Secondary is an outlined button. Everything else is a text link. |
| Imagery | A drawn face-zone diagram (SVG, the five zones the scan reports on) and the user's own photos. No stock photos, no 3D blobs. |

## 4. Forbidden clichés

No purple or blue-to-purple gradients, no Inter / Roboto / Arial / Segoe as the identity font, no row of three identical feature cards, no glassmorphism, no glow, no drop shadow on every box, no pill badge with a dot on every label, no emoji, no centred-everything hero, no "Unleash / Empower / Supercharge / Seamless".

## 5. Layout rules

- **Asymmetric**: the home hero puts the scan action on the left and the last result (a live number and a small trend line) on the right; the login puts the message on a deep panel on the left and the form on paper on the right.
- **Different rhythm per section**: a full-width statement, then a two-column block, then a dense table. No page is a stack of equal cards.
- **Editorial devices**: numbered sections (`01`, `02`), pull quotes for the plain-language reason, hairline rules.
- **Navigation is named by task**: *Scan*, *Results*, *History*, *Visits* for patients; *Today*, *Appointments*, *My hours* for doctors. On a phone it becomes a bottom tab bar.
- **Wide screens**: content is capped at 1120 px; text columns at 70 characters.

## 6. Copy rules

Say what it does, who it is for, and what happens next. Examples of the voice:

| Not this | This |
|---|---|
| Powerful insights for your skin journey | See where your spots are, what kind they are, and what may be causing them. |
| Get started | Create my account |
| Submit | Save and continue |
| Analyse | Check my face |
| Resources | History |

Plain words for acne types, and always a next step. Honest limits stay in the text where they matter (for example the simulated outlook is labelled a simulation).

## 7. Motion

Only to show state, never to decorate:

- 120 ms colour change on hover and focus.
- The page fades in over 180 ms.
- Bars and the question progress line grow once when they appear.
- That is all. `prefers-reduced-motion` turns everything off.

## 8. Checks before it is called done

- Open every role at desktop width and at phone width.
- Tab through the first screen of each role with the keyboard.
- Look for any of the forbidden clichés in section 4.
- Check text contrast against the table in section 3.
