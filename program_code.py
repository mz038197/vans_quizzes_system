"""Program-code questions (program_code): output normalization and digests.

The rules follow ADR 0016 and ADR 0017. static/js/runner/digest.mjs has the same
rules in JS; static/js/runner/digest_vectors.json keeps the two equal.
"""
import hashlib
import re

# Only the 6 ASCII white-space characters split tokens. U+3000 and other
# Unicode spaces are part of a token.
_ASCII_WHITESPACE = re.compile('[ \t\n\r\v\f]+')
_ASCII_UPPER_TO_LOWER = str.maketrans('ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz')


def normalize(text):
    """Return the tokens of text, A-Z lower-cased, joined by one space."""
    tokens = [t for t in _ASCII_WHITESPACE.split(text) if t]
    # Do not use str.lower(): it changes non-ASCII letters, and JS must give the same result.
    return ' '.join(tokens).translate(_ASCII_UPPER_TO_LOWER)


def digest(salt, text):
    """Return SHA-256(salt + "\\n" + normalize(text)) as lower-case hex."""
    return hashlib.sha256((salt + '\n' + normalize(text)).encode('utf-8')).hexdigest()
