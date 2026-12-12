"""E 的測資產生器。gen(rng, size) 回傳輸入的字串。"""
import string

SAMPLE = "4\nAmy 59\nBob 88\nCindy 88\nDan 60\n"


def _name(rng):
    k = rng.randint(1, 10)
    return rng.choice(string.ascii_uppercase) + "".join(
        rng.choice(string.ascii_lowercase) for _ in range(k - 1)
    )


def gen(rng, n):
    lines = [str(n)]
    for _ in range(n):
        lines.append(f"{_name(rng)} {rng.randint(0, 100)}")
    return "\n".join(lines) + "\n"


# (名稱, seed, 參數)。sample 直接用 SAMPLE。
CASES = [
    ("small-1", None, None),
    ("small-2", 101, 1),
    ("small-3", 102, 20),
    ("large-1", 103, 1000),
    ("large-2", 104, 1000),
]


def make(name, seed, param, rng_factory):
    if seed is None:
        return SAMPLE
    return gen(rng_factory(seed), param)
