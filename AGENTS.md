## Tests

Run both test suites before you push. The CI (`.github/workflows/tests.yml`) runs the same two commands on each PR and on each push to `main`. The tests need no secrets.

1. Install the test tool: `py -m pip install -r requirements.txt pytest`.
2. Run the Python tests: `py -m pytest -q`. On Windows, use `py`, because `python` can be the empty Microsoft Store stub.
3. Run the JS tests of the program runner: `node --test "static/js/runner/*.test.mjs"`. This needs Node 22 or later, for the glob in `--test`.

## Agent skills

### Issue tracker

Issues and specs live in Jira, in the default project of your `jira init`, used through the `jira` CLI, with the label `vans_quizzes_system`. Code and pull requests stay on GitHub. Older issues stay in GitHub Issues. When you start or finish a ticket, move its status as in **Ticket lifecycle**. See `docs/agents/issue-tracker.md`.

### Triage labels

Five canonical labels, each string equal to its role name. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one root `GLOSSARY.md` and `docs/adr/`. See `docs/agents/domain.md`.
