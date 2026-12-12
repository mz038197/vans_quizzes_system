# Vans Quizzes

Teachers open Courses, and inside a Course they open Class Sessions that offer one or more of their quiz banks; students open a Class Session through its code and take its quiz banks one by one, only inside its time window.

## Language

**Teacher**:
A person with the teacher or admin role on vans_coding_router who signed in here through the router. This system has no accounts of its own; the router decides who is a Teacher, and an admin is a Teacher like any other. Students are never Teachers and never sign in.
_Avoid_: Account, user, admin (as a separate role here)

**Quiz Bank**:
A teacher-owned collection of questions. Students reach it only through a Class Session that offers it; the Quiz Bank itself has no code. Modes are fixed (all questions) or practice (drawn subset). A Quiz Bank sits in at most one Folder. Deleting a Quiz Bank permanently removes it with its questions, Class Sessions and Submissions.
_Avoid_: Exam, test paper, quiz set

**Time Limit**:
An optional duration, in minutes, that a Class Session sets for one Quiz Bank it offers: how long one Take of that Quiz Bank may last. A Quiz Bank on its own has no Time Limit; it is only the questions. When set, it applies to both fixed and practice Takes. It is separate from the Class Session's start and end, which decide when a Take may happen at all. It can change only before the Class Session starts. When unset, the Take shows Elapsed Time counting up instead of a countdown. It is not the Case Time Limit of a 程式題.
_Avoid_: Exam duration, deadline, timeout (as the setting name)

**Fragment** (程式片段):
One piece of code or text that a student moves into a Slot of a Parsons question (程式碼排序題). A Fragment that is right in no Slot is a distractor (干擾片段).
_Avoid_: Code block, tile

**Slot** (空格):
A place in a program that the student fills: a whole row, or a part of a line. In a Parsons question (程式碼排序題) a Slot takes one Fragment. In a 下拉選單填空題 a Slot has its own options, and the student picks one of them.
_Avoid_: Blank (that is the fill-in question), drop zone

**Test Case** (測資):
One input and its expected output for a 程式題 (`program_code`). A Test Case is public or hidden: the student sees the input and the expected output of a public one and can run it, and sees only the Verdict of a hidden one. Every 程式題 has at least one public Test Case.
_Avoid_: Test data, testcase, 範例 (as the concept name)

**Case Time Limit** (每筆時間限制):
The longest time, in milliseconds, that a student's 程式題 program may run on one Test Case. Each 程式題 has one, and it applies to each of its Test Cases. It counts only the student program, not the time to load or compile. It is not the Time Limit of a Take.
_Avoid_: Time Limit (that is the Take), timeout, 時限 (alone)

**Reference Solution** (參考解答):
The Teacher's correct program for a 程式題, stored with the question. It can make the expected outputs of the Test Cases. Students never see it.
_Avoid_: Answer key, 標準答案, model answer

**Verdict** (判定):
The result of one Test Case after one run of a student's 程式題 program. It is one of: 通過 (correct), 答案錯誤 (wrong-answer), 逾時 (timelimit), 執行錯誤 (run-error), 輸出超過上限 (output-limit), 編譯錯誤 (compiler-error). A Test Case that was stopped, or that the last Judging did not run (未執行), has no Verdict and does not score.
_Avoid_: Result, status, 狀態 (as the concept name)

**Judging** (評分):
One run of all the Test Cases of a 程式題 (`program_code`) that the student starts during a Take, which gives a Verdict for each Test Case. Only the last Judging of a question in a Take counts for the score; a 程式題 with no Judging is unanswered. The student cannot stop a Judging, and no program runs at hand-in. A run of only the public Test Cases is not a Judging and does not count.
_Avoid_: Submit (too close to Submission), 提交, Run (as a noun)

**Take**:
One in-progress answering of a Quiz Bank in one Class Session, from the moment the student can answer on screen until hand-in. The Time Limit countdown starts at the beginning of a Take; continuity across refresh is kept in the student's browser only (clearing site data may start a fresh countdown). Each Take has a Take Order fixed when the Take begins.
_Avoid_: Attempt, session (for the answering period), exam sitting

**Take Order**:
The per-Take sequence of questions shown to the student — a shuffle of the fixed bank (or of the practice draw), chosen when the Take begins and unchanged until hand-in. The same order is stored on the Submission and used on the student result and the teacher's submission detail.
_Avoid_: Shuffle, random order (as the concept name), question sequence

**Review Flag**:
A student-set toggle on a question during a Take meaning “come back to this later” (e.g. hard or unsure). It does not affect scoring and is independent of whether the question already has an answer. During the Take, flags live in the student's browser with other Take continuity; flags still on at hand-in are stored on the Submission and shown on both the student result and the teacher's submission views.
_Avoid_: Bookmark, deferred, mark for grading, difficult tag (as the concept name)

**Submission**:
A student's completed set of answers for one Take of one Quiz Bank in one Class Session, including score, when it was handed in, Elapsed Time, the Take Order for that Take, and which questions still had a Review Flag at hand-in. For a 程式題 it keeps the program and the Verdicts of the last Judging, and that score stays fixed when the Teacher changes the Test Cases later. Hand-in time is shown in UTC+8.
_Avoid_: Attempt, result record (for the persisted hand-in itself)

**Result Link**:
The unguessable link that opens one Submission's result for the student who handed it in. Anyone who holds the link can open it, so it is shared only on purpose; the Teacher opens the same result from the submissions list after signing in.
_Avoid_: Result URL with a submission number, score link

**Elapsed Time**:
How long a Take lasted from start until hand-in, stored on the Submission and shown on the student result and the teacher's submission list.
_Avoid_: Duration, time spent (as the persisted field name)

**UTC+8**:
The fixed product timezone for every wall-clock time shown to users (teachers and students), including UI and exports — Submission hand-in, Quiz Bank created day, and date-only calendar days use the UTC+8 day boundary. No timezone label is shown. Does not apply to Elapsed Time.
_Avoid_: Taiwan time, local time, browser timezone

**Time-up Hand-in**:
When the Time Limit expires or the Class Session ends, whichever comes first, the Take is submitted immediately with answers so far (blank items score as unanswered), then the student is told which one happened; confirming that message opens the result. The Submission records Elapsed Time only — not a separate “timed out” reason.
_Avoid_: Forced submit (as the user-facing name)

**Class Session**:
One run of one or more Quiz Banks for students, inside exactly one Course, with a name, a start and an end, and its own code. Students open it with its code and take each Quiz Bank it offers as a separate Take, each with its own Submission, only between the start and the end, and only while its Course is open. An ended Course makes every one of its Class Sessions ended, whatever their own end says. A Quiz Bank can be offered by many Class Sessions, also at the same time, and each Class Session keeps its own Submissions. Deleting a Class Session permanently deletes its Submissions too.
_Avoid_: 教室, Classroom, session (alone), access code (as a Quiz Bank property)

**Course** (課程):
A teacher-owned container of Class Sessions that outlives one lesson, such as one class for one term. It has a name, an optional end, and is open or ended. Every Class Session belongs to one Course. The Teacher can end a Course at any time (結束課程), and it also ends when its end passes; the Teacher can open it again, and its Class Sessions whose own end is still ahead work again. An ended Course takes no new Class Session. It has no student list and holds no Quiz Banks. Deleting a Course permanently deletes its Class Sessions and their Submissions. It is the same idea as Class on vans_coding_router.
_Avoid_: Class (alone, too close to Class Session), 班級, semester, Folder (Folders hold Quiz Banks, not Class Sessions)

**Folder**:
A teacher-owned, named place for Quiz Banks, shown as 資料夾. A Quiz Bank sits in at most one Folder; one with no Folder is shown under “未分類”, which is not a Folder. Folders do not nest. Deleting a Folder moves its Quiz Banks back to “未分類” and deletes no Quiz Bank. A Folder can have a cover picture (封面圖片); without one it shows its colour. When the Teacher picks the picture, they also pick the 16:9 part of it to keep, the crop (裁切範圍); only that part is kept, not the whole picture.
_Avoid_: Group, 分組, tag, category (as the concept name)
