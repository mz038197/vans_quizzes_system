import sys


def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0])
    xs = data[1 : 1 + 2 * n : 2]
    ys = data[2 : 2 + 2 * n : 2]
    pts = sorted(zip(map(int, xs), map(int, ys)))
    sys.stdout.write("".join(f"{x} {y}\n" for x, y in pts))


main()
