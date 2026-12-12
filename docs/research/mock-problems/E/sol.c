#include <stdio.h>

int main(void) {
    int n;
    if (scanf("%d", &n) != 1) return 0;
    char name[16], best_name[16] = "";
    int best_score = -1, passed = 0;
    long long total = 0;
    for (int i = 0; i < n; i++) {
        int score;
        scanf("%15s %d", name, &score);
        if (score > best_score) {
            best_score = score;
            int j = 0;
            while ((best_name[j] = name[j]) != '\0') j++;
        }
        if (score >= 60) passed++;
        total += score;
    }
    printf("%s %d\n%d\n%lld\n", best_name, best_score, passed, total);
    return 0;
}
