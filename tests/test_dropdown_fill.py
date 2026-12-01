"""Module seam: dropdown_fill.py reads the stored shape of a 下拉選單填空題 (ADR 0014).

A question is a program in rows, as a Parsons question. A Slot (空格) has its own options; the student picks one.
"""

import dropdown_fill

DATA = {
    'lines': [
        {'indent': 0, 'parts': [{'slot': '1'}]},
        {'indent': 0, 'parts': ['x = ', {'slot': '2'}, '(input())']},
        {'indent': 1, 'parts': ['print(x)']},
    ],
    'slots': {
        '1': {'answer': 'n = 0', 'options': ['n = 1', 'n = 0']},
        '2': {'answer': 'int', 'options': ['str', 'int', 'list']},
    },
    'explanation': 'why',
}

LEGACY = {'fillblank_text': 'x = {{1}}', 'blanks': [{'options': ['m', 'n'], 'correct_answer': 'n'}]}


# ---- take view ----

def test_take_view_has_the_rows_and_sorted_options_but_no_answer():
    view = dropdown_fill.take_view(DATA)

    assert view == {
        'lines': DATA['lines'],
        'slots': {'1': {'options': ['n = 0', 'n = 1']}, '2': {'options': ['int', 'list', 'str']}},
    }


def test_take_view_rows_have_only_the_indent_and_text_or_slot_parts():
    view = dropdown_fill.take_view(DATA)

    assert [sorted(row) for row in view['lines']] == [['indent', 'parts']] * 3
    assert all(isinstance(part, str) or part == {'slot': part['slot']} for row in view['lines'] for part in row['parts'])


# ---- disabled ----

def test_the_old_shape_and_bad_data_are_disabled_and_have_no_take_view():
    assert dropdown_fill.is_disabled(LEGACY)
    assert dropdown_fill.is_disabled({})
    assert dropdown_fill.is_disabled({'lines': 'x', 'slots': {}})
    assert not dropdown_fill.is_disabled(DATA)
    assert dropdown_fill.take_view(LEGACY) is None


# ---- data_error ----

def _with_slot(item, parts=None):
    return {'lines': [{'indent': 0, 'parts': parts or ['x = ', {'slot': '1'}]}], 'slots': {'1': item}}


def test_good_data_has_no_error():
    assert dropdown_fill.data_error(DATA) is None


def test_the_old_shape_is_refused_with_the_disabled_message():
    assert dropdown_fill.data_error(LEGACY) == dropdown_fill.DISABLED


def test_a_slot_needs_two_unique_non_empty_options_that_contain_the_answer():
    bad_items = [
        {'answer': 'int', 'options': ['int']},                  # one option
        {'answer': 'int', 'options': ['int', 'int']},           # not unique
        {'answer': 'int', 'options': ['int', 'int ']},          # the same after the outer spaces go
        {'answer': 'a b', 'options': ['a b', ' a b']},          # the same after the outer spaces go
        {'answer': 'int', 'options': ['int', 'str'], 'note': 'x'},  # a key that is not answer or options
        {'answer': 'int', 'options': ['int', '  ']},            # empty option
        {'answer': 'int', 'options': ['str', 'list']},          # answer not offered
        {'answer': '', 'options': ['', 'str']},                 # empty answer
        {'answer': 'int', 'options': ['int', 3]},               # not text
        {'options': ['int', 'str']},                            # no answer
        'int',                                                  # not a Slot
    ]
    for item in bad_items:
        assert dropdown_fill.data_error(_with_slot(item)) == dropdown_fill.INVALID, item


def test_an_option_can_have_spaces_inside_it():
    assert dropdown_fill.data_error(_with_slot({'answer': 'a  b', 'options': ['a  b', 'a b']})) is None


def test_the_new_shape_with_the_old_keys_is_refused():
    for key, value in [('fillblank_text', 'x = {{1}}'), ('blanks', [])]:
        assert dropdown_fill.data_error(dict(DATA, **{key: value})) == dropdown_fill.INVALID, key


def test_rows_parts_and_slot_parts_have_no_other_keys():
    item = {'answer': 'int', 'options': ['int', 'str']}
    for row in [{'indent': 0, 'parts': [{'slot': '1', 'answer': 'int'}]},
                {'indent': 0, 'parts': [{'slot': '1'}], 'answer': 'int'}]:
        assert dropdown_fill.data_error({'lines': [row], 'slots': {'1': item}}) == dropdown_fill.INVALID, row


def test_the_slots_in_the_rows_and_the_slot_list_must_match():
    item = {'answer': 'int', 'options': ['int', 'str']}
    no_slot = {'lines': [{'indent': 0, 'parts': ['x = 1']}], 'slots': {}}
    unknown = {'lines': [{'indent': 0, 'parts': [{'slot': '2'}]}], 'slots': {'1': item}}
    twice = {'lines': [{'indent': 0, 'parts': [{'slot': '1'}, {'slot': '1'}]}], 'slots': {'1': item}}
    unused = {'lines': [{'indent': 0, 'parts': [{'slot': '1'}]}], 'slots': {'1': item, '2': item}}
    for data in [no_slot, unknown, twice, unused]:
        assert dropdown_fill.data_error(data) == dropdown_fill.INVALID, data


def test_rows_need_an_indent_and_text_or_slot_parts():
    item = {'answer': 'int', 'options': ['int', 'str']}
    for row in [{'parts': [{'slot': '1'}]}, {'indent': -1, 'parts': [{'slot': '1'}]},
                {'indent': 11, 'parts': [{'slot': '1'}]}, {'indent': 0, 'parts': [{'slot': '1'}, 5]},
                {'indent': 0, 'parts': [{'slot': 1}]}, 'x = 1']:
        assert dropdown_fill.data_error({'lines': [row], 'slots': {'1': item}}) == dropdown_fill.INVALID, row


# ---- grading ----

def test_every_slot_with_its_answer_is_correct():
    assert dropdown_fill.is_correct(DATA, {'slot_answers': {'1': 'n = 0', '2': 'int'}})


def test_one_wrong_missing_or_unknown_slot_is_wrong():
    for given in [{'1': 'n = 0', '2': 'str'}, {'1': 'n = 0'}, {'1': 'n = 0', '2': 'float'},
                  {'1': 'n = 0', '2': ['int']}, {}]:
        assert not dropdown_fill.is_correct(DATA, {'slot_answers': given}), given
    for answer in [None, 'int', ['int'], {'1': 'n = 0', '2': 'int'}]:
        assert not dropdown_fill.is_correct(DATA, answer), answer


def test_a_legacy_question_is_never_correct():
    assert not dropdown_fill.is_correct(LEGACY, {'blank_0': 'n'})
    assert not dropdown_fill.is_correct(LEGACY, {'slot_answers': {}})


# ---- result program ----

def test_program_marks_each_slot_ok_bad_or_empty():
    rows = dropdown_fill.program(DATA, {'1': 'n = 1'})

    assert rows == [
        {'indent': 0, 'numbers': '1', 'inline': False, 'parts': [{'slot': '1', 'text': 'n = 1', 'state': 'bad'}]},
        {'indent': 0, 'numbers': '2', 'inline': True,
         'parts': [{'text': 'x = '}, {'slot': '2', 'text': '', 'state': 'empty'}, {'text': '(input())'}]},
        {'indent': 1, 'numbers': '3', 'inline': False, 'parts': [{'text': 'print(x)'}]},
    ]


def test_program_with_the_answers_is_all_ok():
    rows = dropdown_fill.program(DATA, dropdown_fill.answers(DATA))

    states = [part['state'] for row in rows for part in row['parts'] if 'slot' in part]
    assert states == ['ok', 'ok']
    assert rows[1]['parts'][1]['text'] == 'int'


# ---- print ----

def test_pdf_text_shows_each_slot_as_a_numbered_line_and_keeps_the_indent():
    assert dropdown_fill.pdf_text(DATA) == '___1___\nx = ___2___(input())\n    print(x)'


def test_print_slots_list_the_number_options_and_answer_in_program_order():
    assert dropdown_fill.print_slots(DATA) == [
        {'number': 1, 'options': ['n = 0', 'n = 1'], 'answer': 'n = 0'},
        {'number': 2, 'options': ['int', 'list', 'str'], 'answer': 'int'},
    ]


# ---- editor ----

def test_editor_view_has_rows_and_slots_with_answers_and_none_for_legacy():
    assert dropdown_fill.editor_view(DATA) == {'lines': DATA['lines'], 'slots': DATA['slots']}
    assert dropdown_fill.editor_view(LEGACY) is None
