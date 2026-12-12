import sys


def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0])
    best_name, best_score = None, -1
    passed = 0
    total = 0
    for i in range(n):
        name = data[1 + 2 * i].decode()
        score = int(data[2 + 2 * i])
        if score > best_score:
            best_name, best_score = name, score
        if score >= 60:
            passed += 1
        total += score
    sys.stdout.write(f"{best_name} {best_score}\n{passed}\n{total}\n")


main()
