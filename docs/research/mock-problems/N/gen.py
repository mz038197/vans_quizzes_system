"""N 的測資產生器。"""

SAMPLE = "5\n3 1\n-2 7\n3 -4\n0 0\n-2 7\n"
LIM = 10**9


def gen(rng, n, span):
    """span 是座標的範圍。span 小時，相同的 x 和相同的點比較多。"""
    lines = [str(n)]
    for _ in range(n):
        lines.append(f"{rng.randint(-span, span)} {rng.randint(-span, span)}")
    return "\n".join(lines) + "\n"


CASES = [
    ("small-1", None, None),
    ("small-2", 201, (1, LIM)),
    ("small-3", 202, (30, 3)),
    ("large-1", 203, (100000, LIM)),  # 隨機的點，範圍最大
    ("large-2", 204, (100000, 50)),   # 很多相同的 x 和相同的點
]


def make(name, seed, param, rng_factory):
    if seed is None:
        return SAMPLE
    n, span = param
    return gen(rng_factory(seed), n, span)
