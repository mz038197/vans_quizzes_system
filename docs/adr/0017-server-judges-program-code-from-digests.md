# The server judges 程式題 from salted output digests, and fixes the score at hand-in

Status: proposed.

The browser runs the student program (ADR 0015), so the server cannot trust a browser that says 通過. At hand-in, the browser sends the runner outcome and a digest of the output for each Test Case. The server compares each digest with the expected digest in the question. Then the server decides the Verdict and the score itself. It accepts 逾時 and 執行錯誤 as sent, because they can only make the score lower.

## The digest

- Normalize the output as ADR 0016 tells, and join the tokens with one space.
- The digest is `SHA-256(salt + "\n" + text)` of the UTF-8 bytes, in lower-case hex.
- Each question has one salt. The server makes it at random when the question is first saved, and never changes it.
- When the Teacher saves the question, the server calculates the expected digest of each Test Case. Public and hidden Test Cases use the same path.
- The take page gets the expected digests of the hidden Test Cases. So the browser shows each Verdict at once, and the server checks again at hand-in.

## What the student can see

The browser gets the input of each hidden Test Case. The take page does not show it, but that is not a security guarantee. This is the trade-off of ADR 0001.

The digest hides the expected output of a hidden Test Case. So a student cannot copy it into the program. A student who uses the browser developer tools can send the expected digests back without a correct program. The stored program shows that to the Teacher.

## Which Judging counts

- The score of a question comes from the last Judging of that question in the Take. No program runs at hand-in.
- Until hand-in, each 程式題 keeps its program and its last Judging in `localStorage` (`program_<takeKey>_<question id>`). Other question types keep no answer in `localStorage`. We do this because a Judging can take many seconds, and a page reload must not lose it.

## The stored answer

    {"language": "c",
     "judged": {"judged_by": "browser", "source": "...",
                "compile": {"ok": true},
                "cases": [{"id": "...", "verdict": "correct", "time_ms": 12}]},
     "draft_source": "..."}

- `judged` is `null` when the question has no Judging. Then the question scores 0.
- `draft_source` is the program in the editor at hand-in. It is stored only when it is different from `judged.source`.
- The Submission stores no digest and no stdout.
- Plan B changes only `judged_by` to `"server"`. The shape stays the same.

## The score is fixed at hand-in

At hand-in, the server changes `judged.cases` to match the Test Cases of the question at that time. A missing Test Case gets `verdict: null` (shown as 未執行, scores 0). A Test Case that no longer exists is removed. The result page counts only these stored cases. It does not use the Test Cases of the question as they are now.

Other question types work differently. The result page grades them again with the question as it is now (`render_submission_result`). For a 程式題 we keep the hand-in result for two reasons:

- A Teacher who adds a Test Case after hand-in must not make the score of an old Submission lower.
- The score of each question must agree with the total score that the Submission stored at hand-in.

## Considered Options

- **The server runs the program** (plan B): not now (ADR 0015).
- **Run all programs at hand-in**: rejected. A hand-in, also a Time-up Hand-in, cannot wait many seconds for each question.
- **Send the expected outputs of hidden Test Cases as text**: rejected. Then the student can read them and copy them into the program.

## Consequences

- The server needs only the normalization and the hash in Python, not a full judge.
- A Test Case that the Teacher deletes after hand-in still shows its Verdict with the tag 此測資已刪除, and it still counts. A Test Case that the Teacher adds after hand-in is not shown to the student and does not count.
- A Test Case keeps its id when the Teacher changes its content. The result page then shows the new content with no mark, as ADR 0013 does.
