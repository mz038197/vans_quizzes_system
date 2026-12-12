# 程式題 output is compared as the DOMjudge default compares it

Status: proposed.

The contest that students practise for uses DOMjudge 8.3.1 with its default output compare. A program that the contest judges correct must also be correct here. So a 程式題 uses the same rule:

- Split the output into tokens at whitespace, and compare the tokens one by one. The number of spaces, the spaces at the start and the end of a line, and empty lines have no effect.
- Only the 6 ASCII whitespace characters are whitespace: space, `\t`, `\n`, `\r`, `\v`, `\f`. The full-width space U+3000 is not.
- Case does not matter, but only ASCII A–Z changes to lower case. Python code must not use `str.lower()` for this.
- A floating-point number is compared as text. There is no tolerance.

All 程式題 use this one rule. "執行" and "送出評分" use the same compare code.

The rule is hard to change later. The server stores a salted digest of each expected output after this normalization (ADR 0017). A new rule needs new digests for every question, and the stored Verdicts of old Submissions came from the old rule.

## Considered Options

- **Line by line, trailing spaces ignored** (the first plan): rejected. It is stricter than the contest, so a student can fail here and pass there.
- **A rule for each question, set by the Teacher**: rejected. None of the 92 contest problems from 110 to 114 needs a different rule.
- **A float tolerance or a special judge**: rejected for the same reason. Contest problems fix the number of decimals and make the answer unique.

## Consequences

- An output with wrong case or wrong spaces passes, and the student gets no note about it.
- For a public Test Case with 答案錯誤, the page shows the expected and the student output side by side, and names the first token that is different.
- The JS and the Python normalization share one file of test vectors (`node --test` and `pytest`).
