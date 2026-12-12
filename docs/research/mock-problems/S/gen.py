"""S 的測資產生器。"""

SAMPLE = "6 4\n1 2\n2 3\n5 5\n4 6\n"


def gen_random(rng, n, m):
    lines = [f"{n} {m}"]
    for _ in range(m):
        lines.append(f"{rng.randint(1, n)} {rng.randint(1, n)}")
    return "\n".join(lines) + "\n"


def gen_chain(rng, n, m):
    """先放一條打亂順序的長鏈（n - 1 條邊），再補隨機的邊。
    鏈的邊用隨機順序輸出，讓 union-find 的樹比較深。"""
    order = list(range(1, n + 1))
    rng.shuffle(order)
    edges = [(order[i], order[i + 1]) for i in range(n - 1)]
    rng.shuffle(edges)
    while len(edges) < m:
        edges.append((rng.randint(1, n), rng.randint(1, n)))
    lines = [f"{n} {m}"] + [f"{u} {v}" for u, v in edges[:m]]
    return "\n".join(lines) + "\n"


CASES = [
    ("small-1", None, None),
    ("small-2", 301, ("random", 1, 0)),
    ("small-3", 302, ("random", 30, 20)),
    ("large-1", 303, ("random", 100000, 200000)),
    ("large-2", 304, ("chain", 100000, 200000)),
]


def make(name, seed, param, rng_factory):
    if seed is None:
        return SAMPLE
    kind, n, m = param
    f = gen_random if kind == "random" else gen_chain
    return f(rng_factory(seed), n, m)
