#!/usr/bin/env python3
"""The id of a C image (VC-184): PREFIX-<16 hex digits>, a hash of the image tree.

    image_id.py STAGE PREFIX      prints the id

The hash covers every entry under STAGE in path order: the path, the type, the permission bits, the owner,
the link target of a symlink and the bytes of a file. It does not cover the times, or the id file
usr/lib/kw-image itself. So the same content built twice gives the same id, and other content another id.
(The research script hashed `tar --sort=name`, which busybox tar does not have, so it hashed an empty stream.)
"""
import hashlib
import os
import stat
import sys

ID_FILE = 'usr/lib/kw-image'


def _entries(stage):
    """Paths relative to STAGE, each directory before its entries, names sorted by bytes."""
    def walk(rel):
        full = os.path.join(stage, rel) if rel else stage
        for name in sorted(os.listdir(full), key=os.fsencode):
            path = f'{rel}/{name}' if rel else name
            yield path
            if stat.S_ISDIR(os.lstat(os.path.join(stage, path)).st_mode):
                yield from walk(path)
    return walk('')


def tree_id(stage, prefix):
    h = hashlib.sha256()
    for path in _entries(stage):
        if path == ID_FILE:
            continue
        full = os.path.join(stage, path)
        st = os.lstat(full)
        kind = stat.S_IFMT(st.st_mode)
        h.update(b'%s\0%o\0%o\0%d:%d\0' % (os.fsencode(path), kind, stat.S_IMODE(st.st_mode), st.st_uid, st.st_gid))
        if stat.S_ISLNK(st.st_mode):
            h.update(os.fsencode(os.readlink(full)))
        elif stat.S_ISREG(st.st_mode):
            h.update(b'%d\0' % st.st_size)
            with open(full, 'rb') as f:
                for block in iter(lambda: f.read(1 << 20), b''):
                    h.update(block)
        h.update(b'\n')
    return f'{prefix}-{h.hexdigest()[:16]}'


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit('usage: image_id.py STAGE PREFIX')
    print(tree_id(sys.argv[1], sys.argv[2]))
