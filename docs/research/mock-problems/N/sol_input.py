n = int(input())
pts = []
for _ in range(n):
    x, y = map(int, input().split())
    pts.append((x, y))
pts.sort()
for x, y in pts:
    print(x, y)
