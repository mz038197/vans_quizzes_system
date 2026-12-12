n, m = map(int, input().split())
parent = list(range(n + 1))
size = [1] * (n + 1)


def find(a):
    while parent[a] != a:
        parent[a] = parent[parent[a]]
        a = parent[a]
    return a


comps = n
for _ in range(m):
    u, v = map(int, input().split())
    a, b = find(u), find(v)
    if a != b:
        if size[a] < size[b]:
            a, b = b, a
        parent[b] = a
        size[a] += size[b]
        comps -= 1
print(comps)
print(max(size[r] for r in range(1, n + 1) if parent[r] == r))
