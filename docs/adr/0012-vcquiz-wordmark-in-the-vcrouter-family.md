# The product is VCQuiz, with a wordmark in the VCRouter family

Status: accepted.

The product shows the name VCQuiz. It no longer shows 智慧題庫. The wordmark follows the VCRouter one (vans_coding_router ADRs 0084 and 0085). A 12x14 pixel glyph takes the place of the letter V, then the text "CQuiz" follows. The whole word has one colour, and one node has the accent colour. The VCRouter glyph is a route that splits in two. The VCQuiz glyph is a tick, with a hollow node in the Quizzes primary blue where the tick turns. So a Teacher or a Student who comes from the router sees the same family, and can tell the two services apart.

- The top bar on the teacher pages and on the student pages shows the still wordmark.
- The sign-in page shows a big wordmark that draws the tick like a pen. The short arm goes down, the node lands at the corner, and then the long arm goes up. Each frame is 120 ms, the same step as the VCRouter runner. The tick holds for about 4 s, fades, and is drawn again.
- The favicon has the same glyph on a white tile with a dark blue border.
- The tab title is the page name, then "· VCQuiz".

A throwaway prototype on the branch `prototype/vcquiz-logo` compared four glyphs and the animation.

## Two exceptions to the design system

The design system (`.claude/skills/design-system/SKILL.md`) does not allow two parts of this wordmark. Both are accepted on purpose:

1. **The sign-in animation loops with no pause control.** The design system asks for WCAG 2.2 AA. WCAG 2.2.2 (Pause, Stop, Hide) asks for a way to stop motion that starts by itself, lasts more than 5 s and is shown next to other content. The Teacher chose to keep the loop, the same as the VCRouter runner. The limits:
   - It is only on the sign-in page. A Teacher sees that page for a short time before sign-in. The top bars, where the Teacher and the Student work, do not move.
   - With reduced motion, the page shows the finished tick and does not draw it.
2. **The wordmark font is Segoe UI, not a font from the design system** (Roboto, Poppins and Inconsolata). It is the same font stack as the VCRouter wordmark, so the two words look the same. The `--wordmark` token holds it, and only the wordmark uses it.

## Considered Options

- **Keep 智慧題庫 with the book icon**: rejected. It has no link to the router, which is where the Teacher and the Students sign in.
- **The same glyph as VCRouter in another colour**: rejected. The two services then look the same when both are open.
- **Draw the tick 2 or 3 times, then stop**: rejected by the Teacher. This would meet WCAG 2.2.2, but the loop matches the router.
- **Stop the loop on hover or click**: rejected. Few people would find the control.

## Consequences

- If the sign-in page gets more content to read, think again about the loop.
- The favicon cannot read CSS variables. Its glyph and colours are copies of the ones in `templates/_brand.html` and `static/css/tokens.css`. Change them together.
