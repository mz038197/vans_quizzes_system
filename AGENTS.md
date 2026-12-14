## Tests

Run both test suites before you push. The CI (`.github/workflows/tests.yml`) runs the same tests on each PR and on each push to `main`. The tests need no secrets.

On Windows, use `py` in place of `python`. There, `python` can be the empty Microsoft Store stub.

1. Install the dependencies and pytest: `python -m pip install -r requirements-dev.txt`.
2. Run the Python tests: `python -m pytest -q`.
3. Run the JS tests of the program runner: `node --test "static/js/runner/*.test.mjs"`.

The JS test command needs Node 21 or later, for the glob in `--test`. The CI uses Node 22.

## Agent skills

### Issue tracker

Issues and specs live in Jira, in the default project of your `jira init`, used through the `jira` CLI, with the label `vans_quizzes_system`. Code and pull requests stay on GitHub. Older issues stay in GitHub Issues. When you start or finish a ticket, move its status as in **Ticket lifecycle**. See `docs/agents/issue-tracker.md`.

### Triage labels

Five canonical labels, each string equal to its role name. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one root `GLOSSARY.md` and `docs/adr/`. See `docs/agents/domain.md`.
