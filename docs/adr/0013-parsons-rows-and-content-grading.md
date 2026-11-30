# Parsons questions: rows with slots, graded by fragment text

A Parsons question (程式碼排序題) is a program in rows. A row has an indent level and parts: fixed text or a slot. The student moves one Fragment into each Slot. The Teacher writes the question from the whole program (paste, then say per row what the student fills), and can make Slots inside one line.

## Two stored shapes, one reader

Questions with whole-row Slots keep the old `question_data` shape (`answer_slots`, `slot_indents`, `fixed_blocks`). Only a question with a Slot inside a line is stored as `lines`. `parsons.py` reads both; templates, grading and the API go through it, and the editor loads rows from the API. The editor writes both shapes. So no stored question needs a change.

## Graded by text

Two Fragments with the same text are the same answer, for example two `else:` lines. Before, grading compared labels, so the student could pick the "wrong" one of two equal Fragments. The question is still all or nothing.

A Submission stores labels. So when the Teacher saves the question again, a label stays with its Slot and its text, and stays with its Slot when only the text changes.

## Consequences

- A Fragment that is right in two Slots is offered twice, because a Fragment moves from the list into a Slot.
- In the editor, the buttons for single words are smaller than 44 px (an accepted exception, as for ADR 0012): the words of a code line must stay together.
- The old Submissions of a question are shown with the question as it is now, as before.
- The take page names each Fragment by an identifier, not by its label (issue #33). The identifier is a keyed hash of the Take, the question and the label. At hand-in the server turns each identifier back into its label before grading and before it stores the Submission, and it still accepts a hand-in with labels.
