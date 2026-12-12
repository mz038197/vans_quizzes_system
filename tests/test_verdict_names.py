"""program_code.py and static/js/runner/verdict.mjs keep the same Verdict names (shared verdict_names.json)."""

import json
from pathlib import Path

import program_code

NAMES = json.loads((Path(__file__).resolve().parent.parent / 'static' / 'js' / 'runner' / 'verdict_names.json')
                   .read_text(encoding='utf-8'))


def test_run_failures_match_the_shared_names():
    assert program_code.RUN_FAILURES == set(NAMES['run_failures'])


def test_verdict_labels_match_the_shared_names_except_compiler_error():
    shared = {verdict: label for verdict, label in NAMES['labels'].items() if verdict != 'compiler-error'}
    assert program_code.VERDICT_LABELS == shared
