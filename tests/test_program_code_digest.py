import json
from pathlib import Path

import pytest

import program_code

VECTORS_PATH = Path(__file__).resolve().parent.parent / 'static' / 'js' / 'runner' / 'digest_vectors.json'
VECTORS = json.loads(VECTORS_PATH.read_text(encoding='utf-8'))['vectors']


@pytest.mark.parametrize('vector', VECTORS, ids=[v['name'] for v in VECTORS])
def test_normalize_matches_shared_vector(vector):
    assert program_code.normalize(vector['text']) == vector['normalized']


@pytest.mark.parametrize('vector', VECTORS, ids=[v['name'] for v in VECTORS])
def test_digest_matches_shared_vector(vector):
    assert program_code.digest(vector['salt'], vector['text']) == vector['digest']
