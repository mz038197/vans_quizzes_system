n = int(input())
best_name, best_score = None, -1
passed = 0
total = 0
for _ in range(n):
    name, score = input().split()
    score = int(score)
    if score > best_score:
        best_name, best_score = name, score
    if score >= 60:
        passed += 1
    total += score
print(best_name, best_score)
print(passed)
print(total)
