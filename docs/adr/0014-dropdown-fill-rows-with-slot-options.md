# 下拉選單填空題: Parsons-style rows with options per Slot; the old format is dropped

A 下拉選單填空題 (`dropdown_fillblank`) is now a program in rows, as a Parsons question (ADR 0013). A row has an indent level and parts: fixed text or a Slot. Each Slot has its own options, and the student picks one option in each Slot from a drop-down list in the program.

    {"lines": [{"indent": 0, "parts": ["x = ", {"slot": "1"}, "(input())"]}],
     "slots": {"1": {"answer": "int", "options": ["int", "str", "list"]}}}

`dropdown_fill.py` is the only Python reader of this shape. It and `parsons.py` share the row rules in `program_rows.py`. Rows, parts and Slots have no other keys. The options of a Slot must be different and not empty after their outer spaces are removed; spaces inside an option stay. The Teacher pastes the program and selects text in it to make a Slot; the correct option is that text.

## The old format is dropped, not converted

The user decided this. Questions in the old shape (`fillblank_text` with `{{}}` marks and `blanks`) are not read and not converted, and nothing deletes them automatically. Every page shows 「此題格式已停用，請重新出題」 for such a question, and it scores 0. The Quiz Bank page lists these questions for the Teacher, who deletes them and writes them again. Create and update refuse the old shape.

## Consequences

- Grading compares the option text in each Slot. The question is all or nothing; a missing or unknown value is wrong.
- The take page gets the options of each Slot in text order and no answer (issue #33).
- Old Submissions of an old-format question show the notice, not the answers the student gave.
- Markdown import does not make this question type.
