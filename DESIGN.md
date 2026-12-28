---
name: VCQuiz
description: A clean, light quiz site where the Teacher sees the running class first.
colors:
  primary: "#2563EB"
  primary-hover: "#1D4ED8"
  primary-strong: "#1E40AF"
  primary-soft: "#EFF6FF"
  secondary: "#8B5CF6"
  success: "#15803D"
  success-soft: "#F0FDF4"
  success-line: "#86EFAC"
  warning: "#B45309"
  warning-soft: "#FFFBEB"
  danger: "#DC2626"
  danger-hover: "#B91C1C"
  danger-soft: "#FEF2F2"
  danger-line: "#FCA5A5"
  surface: "#FFFFFF"
  bg: "#F9FAFB"
  border: "#E5E7EB"
  border-strong: "#CBD5E1"
  text: "#111827"
  muted: "#6B7280"
  focus: "#2563EB"
  on-primary: "#FFFFFF"
typography:
  headline:
    fontFamily: "Poppins, 'Noto Sans TC', 'Microsoft JhengHei', sans-serif"
    fontSize: "24px"
    fontWeight: 600
    lineHeight: 1.3
    letterSpacing: "0"
  title:
    fontFamily: "Poppins, 'Noto Sans TC', 'Microsoft JhengHei', sans-serif"
    fontSize: "16px"
    fontWeight: 600
    lineHeight: 1.3
    letterSpacing: "0"
  body:
    fontFamily: "Roboto, 'Noto Sans TC', 'Microsoft JhengHei', system-ui, sans-serif"
    fontSize: "14px"
    fontWeight: 400
    lineHeight: 1.6
    letterSpacing: "0"
  label:
    fontFamily: "Roboto, 'Noto Sans TC', 'Microsoft JhengHei', system-ui, sans-serif"
    fontSize: "12px"
    fontWeight: 500
    lineHeight: 1.6
    letterSpacing: "0"
  mono:
    fontFamily: "Inconsolata, 'JetBrains Mono', Consolas, 'Noto Sans TC', 'Microsoft JhengHei', monospace"
rounded:
  r-sm: "6px"
  r: "8px"
  r-lg: "12px"
  r-pill: "999px"
spacing:
  s0: "4px"
  s1: "8px"
  s1-5: "12px"
  s2: "16px"
  s3: "24px"
  s4: "32px"
  s5: "48px"
components:
  button:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.text}"
    rounded: "{rounded.r}"
    padding: "0 16px"
    height: "44px"
  button-primary:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.on-primary}"
    rounded: "{rounded.r}"
    padding: "0 16px"
    height: "44px"
  button-primary-hover:
    backgroundColor: "{colors.primary-hover}"
  session-card:
    backgroundColor: "{colors.surface}"
    rounded: "{rounded.r}"
    padding: "16px"
  session-card-live:
    backgroundColor: "{colors.success-soft}"
    rounded: "{rounded.r}"
    padding: "16px 24px 24px"
---

# Design System: VCQuiz

The whole site has one style: the Teacher pages and the Student pages. Read this file before you make or change a page. The words Teacher, Student, Class Session and Quiz Bank have the meaning in `GLOSSARY.md`.

`static/css/tokens.css` holds each value one time. Other stylesheets use only `var(--...)`.

## Four rules

These rules win over the rest of this file, except for an exception that this file names.

1. **Chinese text**: name a Chinese font in each font list. Set the spacing for Chinese, not for English. The line height is at least 1.6 for body text and at least 1.3 for headings. The letter spacing is 0.
2. **Fonts**: keep the font files in the project. Do not load a font from another site. For Chinese, use a font that the computer already has, because a Chinese font file is very large.
3. **Buttons**: make each button at least 44 pixels high and 44 pixels wide.
4. **Content**: keep all data and all buttons. List them before the change, and compare each item after the change.

## Overview

The site is light, plain and quiet. White boxes with thin borders sit on a very light grey page. Colour has a meaning, so a page uses little of it.

A Teacher uses the site during a lesson and has only a moment to look. The thing that the Teacher needs now is the largest and the first on the page.

## Colors

- **Primary blue** (`primary`): the main action, links and the active item in the menu.
- **Green** (`success`): a Class Session that runs now, and a correct or completed result.
- **Orange** (`warning`): something that needs attention.
- **Red** (`danger`): an error, or an action that deletes data.
- **Grey** (`muted`): small extra text. Use it on `surface` or `bg`.
- The question types and the Folders have their own colours in `tokens.css`. They are labels, not states.
- The sign-in page has its own dark green background and its own `--hero-*` colours. This is an exception for that page.

**The contrast rule.** Text has a contrast of at least 4.5 with its background. White text on `primary` has 5.17. These texts are still lower. Do not copy them:

- The question-type labels, except 「程式題」: from 2.86 to 3.96.
- The labels 「隨機抽題」 (4.23) and 「LaTeX 數學式」 (3.68) on the sign-in page.
- The grey text in the selected box on the page that makes a Quiz Bank: 4.44.
- Some text on the page for the PDF export, which has its own colours.

**The green rule.** A wide card with a green background always means that the class runs now. Do not use it for a class that starts soon.

## Typography

- **Poppins**: headings and large numbers.
- **Roboto**: all other text.
- **Inconsolata**: program code, class codes and links.
- **Chinese**: `Noto Sans TC` when the computer has it. If not, `Microsoft JhengHei`.
- **Icons**: Font Awesome Free 5.15.4.

The files of Poppins, Roboto, Inconsolata and Font Awesome are in the project, with their licenses.

The sizes are 12, 14, 16, 20, 24 and 32 pixels. The sizes 40 and 52 are only for a projector title, a countdown, a score or the sign-in title. Numbers in a column use `tabular-nums`.

The VCQuiz wordmark is an exception. It uses the `--wordmark` font list, and it has no Chinese text. See ADR 0012.

## Layout

- A Teacher page has a maximum width of 1200 pixels. A Student page has a maximum width of 720 pixels, except the page where the Student answers: 1080 pixels, or 1400 pixels when the quiz has a 「程式題」.
- The spacing follows the scale from `s0` to `s5`.
- The shared breakpoints are 900 and 760 pixels.
- On a phone, a name, a score or a time stays on one line.

## Elevation & Depth

Boxes on the page are flat and have a 1 pixel border. A small shadow is for a thing that the user can pick up or open, such as a Folder card. A large shadow is only for a layer above the page: a menu, a message or a dialog.

## Shapes

Boxes and buttons have a radius of 8 pixels. Chips have 6 pixels, dialogs have 12 pixels, and a status label is a full pill.

## Components

### Buttons

- A normal button is white with a border. The main button is `primary` with white text.
- A group of equal cards does not fill each main button with blue. Only the card that matters now has a filled button.
- Each button has a hover, a focus and a disabled state.
- The focus outline is 3 pixels of `focus`, with a gap of 2 pixels. In a text field, the gap is 0. The 「需要注意」 number on the dashboard and the small switch in the 「程式碼排序題」 editor have the outline inside the item. The code editor of a 「程式題」 and the crop box of a Folder cover have an outline of 2 pixels.
- On the sign-in button and on the close button of a message, `focus` is too dark for the background. Their outline is light: `--hero-fg` on the sign-in button and `on-primary` on the close button.

### Tables

A row changes colour under the pointer only if the user can click the row. The dashboard follows this now. The other pages follow it when they change next.

### Empty state

An empty part of a page has an icon, one sentence, and the button for the next step if there is one.

## The dashboard

1. The Class Sessions are first, under the page title.
2. Each running Class Session has the same look: two of the four columns, a green background, a green border and a filled blue 「投影 QR」 button. Two of them fill one row. The page does not choose one of them, because the system does not know which one the Teacher teaches.
3. A Class Session that starts soon has a white card of one column. Its 「投影 QR」 button is white with blue text. This is also true when no class runs.
4. When there is no running or upcoming Class Session, the text and the 「開課堂」 button stay. The empty box is low, so the numbers below it are in view.
5. The four numbers are one low strip under the Class Sessions.
6. The scores align to the right.
7. A pressed button gets darker.
8. On a phone, the cards are in one column, and 「上課發題」 comes before 「最近的作答」.

## Accessibility

- The site follows WCAG 2.2 AA. ADR 0012 has one exception, for the animation on the sign-in page.
- Each action works with the keyboard, and the focus is always visible.
- With reduced motion, nothing moves.
- Use the correct HTML element before you use ARIA.

## Known gaps

These places do not follow the four rules yet. Do not copy them. Correct them when the page changes next.

- Some buttons are 32 or 36 pixels high: icon buttons in tables, the message buttons, the short time buttons in the 「開課堂」 dialog, and some buttons on the Student pages.
- The sign-in title has a line height of 1.15 and a letter spacing of -1 pixel. The small labels on that page have a letter spacing of 0.04em.
- Some program code and answer text has a line height of 1.4 or 1.5.

A class code has a letter spacing of 0.05em. This is an exception and it stays: the code has only English letters and numbers, and a Student must read each one.

## Do's and Don'ts

- **Do** use the tokens. **Do not** write a colour value in another stylesheet.
- **Do** design the empty, the loading and the error state of a page.
- **Do** write clear and friendly text. **Do not** use a label with two possible meanings.
- **Do not** add motion that has no purpose.
- **Do not** use colour as the only sign of a state. Add a word or an icon.
