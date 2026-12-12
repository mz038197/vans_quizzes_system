"""VC-184: the id of the tcc image is a hash of the image tree, so the same content gives the same id."""
import importlib.util
import os
import pathlib

import pytest

_PATH = pathlib.Path(__file__).resolve().parent.parent / 'tools' / 'c_image' / 'image_id.py'
_spec = importlib.util.spec_from_file_location('image_id', _PATH)
image_id = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(image_id)


def make_tree(root, files=None):
    files = files or {'bin/tcc': b'tcc binary', 'usr/include/stdio.h': b'#define EOF (-1)\n', 'etc/motd': b'hi\n'}
    for rel, data in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    (root / 'usr' / 'lib').mkdir(parents=True, exist_ok=True)
    return root


def tree_id(root):
    return image_id.tree_id(str(root), 'alpinetcc-3.24.4')


def test_the_id_has_the_prefix_and_16_hex_digits(tmp_path):
    value = tree_id(make_tree(tmp_path / 'a'))
    prefix, _, digits = value.rpartition('-')
    assert prefix == 'alpinetcc-3.24.4'
    assert len(digits) == 16
    int(digits, 16)


def test_the_same_content_built_twice_gives_the_same_id(tmp_path):
    assert tree_id(make_tree(tmp_path / 'a')) == tree_id(make_tree(tmp_path / 'b'))


def test_the_id_of_an_empty_tree_is_not_the_id_of_a_full_tree(tmp_path):
    # The research script always hashed an empty stream (busybox tar has no --sort).
    (tmp_path / 'empty').mkdir()
    assert tree_id(tmp_path / 'empty') != tree_id(make_tree(tmp_path / 'full'))


def test_other_file_content_gives_another_id(tmp_path):
    a = make_tree(tmp_path / 'a')
    b = make_tree(tmp_path / 'b')
    (b / 'etc' / 'motd').write_bytes(b'hello\n')
    assert tree_id(a) != tree_id(b)


def test_another_file_name_or_a_new_file_gives_another_id(tmp_path):
    a = make_tree(tmp_path / 'a')
    b = make_tree(tmp_path / 'b')
    (b / 'etc' / 'motd').rename(b / 'etc' / 'motd2')
    c = make_tree(tmp_path / 'c')
    (c / 'etc' / 'issue').write_bytes(b'')
    assert len({tree_id(a), tree_id(b), tree_id(c)}) == 3


def test_the_id_file_and_the_times_do_not_change_the_id(tmp_path):
    a = make_tree(tmp_path / 'a')
    before = tree_id(a)
    (a / 'usr' / 'lib' / 'kw-image').write_text('alpinetcc-3.24.4-0000000000000000\n')
    os.utime(a / 'etc' / 'motd', (1, 1))
    assert tree_id(a) == before


@pytest.mark.skipif(os.name == 'nt', reason='symlinks and modes need a POSIX file system')
def test_a_symlink_target_and_the_mode_change_the_id(tmp_path):
    a = make_tree(tmp_path / 'a')
    (a / 'bin' / 'cc').symlink_to('tcc')
    b = make_tree(tmp_path / 'b')
    (b / 'bin' / 'cc').symlink_to('gcc')
    c = make_tree(tmp_path / 'c')
    (c / 'bin' / 'cc').symlink_to('tcc')
    os.chmod(c / 'bin' / 'tcc', 0o755)
    assert len({tree_id(a), tree_id(b), tree_id(c)}) == 3
