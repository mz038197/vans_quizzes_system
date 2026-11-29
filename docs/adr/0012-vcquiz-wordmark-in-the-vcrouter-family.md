# The product is VCQuiz, with a wordmark in the VCRouter family

Status: accepted.

The product shows the name VCQuiz. It no longer shows 智慧題庫. The wordmark follows the VCRouter one (vans_coding_router ADRs 0084 and 0085). A pixel glyph takes the place of the letter V, then the text "CQuiz" follows. The letters have one colour, and one node has the accent colour. VCQuiz also gives the accent colour to the dot of the "i". The VCRouter glyph is a route that splits in two. The VCQuiz glyph is a tick, with a hollow node in the Quizzes primary blue where the tick turns. Its arms are 4 columns wide, so they are about as heavy as the bold letters. The short arm starts high, so the left side of the tick is not empty. So a Teacher or a Student who comes from the router sees the same family, and can tell the two services apart.

- The top bar on the teacher pages and on the student pages shows the still wordmark.
- The sign-in page shows a big wordmark that draws the tick like a pen. The short arm goes down, the node lands at the corner, and then the long arm goes up. Each frame is 120 ms, the same step as the VCRouter runner. The tick holds for about 4 s, fades, and is drawn again. One loop is 6.36 s.
- The favicon has the same glyph on a white tile with a dark blue border.
- The tab title is the page name, then "· VCQuiz".

A throwaway prototype on the branch `prototype/vcquiz-logo` compared four glyphs and the animation.

## The dot of the "i"

The "i" has a round dot in the Quizzes primary blue. The dot is as wide as the node of the tick, and its top is level with the top of the tick. So the word has a high point at the left and at the right.

The page draws the whole "i" as SVG, with the stem width of Segoe UI Bold. The dot then has the same place on a device without Segoe UI. On such a device, the "i" can look a little different from the other letters. The dot does not move in the sign-in animation. The favicon has no "i", so it does not change.

A throwaway prototype on the branch `prototype/vcquiz-i-dot` compared square dots and round dots.

## Two exceptions to the design system

The design system (`.claude/skills/design-system/SKILL.md`) does not allow two parts of this wordmark. Both are accepted on purpose:

1. **The sign-in animation loops with no pause control.** The design system asks for WCAG 2.2 AA. WCAG 2.2.2 (Pause, Stop, Hide) asks for a way to stop motion that starts by itself, lasts more than 5 s and is shown next to other content. The Teacher chose to keep the loop, the same as the VCRouter runner. The limits:
   - It is only on the sign-in page. A Teacher sees that page for a short time before sign-in. The top bars, where the Teacher and the Student work, do not move.
   - With reduced motion, the page shows the finished tick and does not draw it.
2. **The wordmark font is Segoe UI, not a font from the design system** (Roboto, Poppins and Inconsolata). It is the same font stack as the VCRouter wordmark, so the two words look the same. The `--wordmark` token holds it, and only the wordmark uses it.

## One difference from the VCRouter glyph

The VCRouter glyph stays inside the 12x14 box of the cap height. The long arm of the VCQuiz tick goes 2 rows (about 0.1em) over the cap height. The tail of the Q goes about 0.09em under the baseline, so the tick at the left balances it. With the tick inside the box, the word looked light at the left and heavy at the right. The glyph box is 13 columns by 16 rows, and its bottom is on the baseline.

## Considered Options

- **Keep 智慧題庫 with the book icon**: rejected. It has no link to the router, which is where the Teacher and the Students sign in.
- **The same glyph as VCRouter in another colour**: rejected. The two services then look the same when both are open.
- **Arms 3 columns wide, the short arm from half the height, all inside the cap height** (the first version): replaced. The arms were about 30% thinner than the letters, and the top left was empty.
- **A solid node**: rejected. The hollow node is the shape that links the glyph to the VCRouter one.
- **Draw the tick 2 or 3 times, then stop**: rejected by the Teacher. This would meet WCAG 2.2.2, but the loop matches the router.
- **Stop the loop on hover or click**: rejected. Few people would find the control.

- **A square dot**: rejected by the Teacher in favour of a round dot.
- **A round dot with the size of the font dot, or lower over the stem**: rejected by the Teacher. The large dot level with the top of the tick was chosen.
- **The dot as the only accent, with the node in the text colour**: rejected by the Teacher. The node keeps its blue.

## Consequences

- If the sign-in page gets more content to read, think again about the loop.
- The favicon cannot read CSS variables. Its glyph and colours are copies of the ones in `templates/_brand.html` and `static/css/tokens.css`. Change them together.
