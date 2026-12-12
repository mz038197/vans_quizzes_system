#include <stdio.h>
#include <stdlib.h>

typedef struct { long long x, y; } Point;

static int cmp(const void *a, const void *b) {
    const Point *p = a, *q = b;
    if (p->x != q->x) return p->x < q->x ? -1 : 1;
    if (p->y != q->y) return p->y < q->y ? -1 : 1;
    return 0;
}

int main(void) {
    int n;
    if (scanf("%d", &n) != 1) return 0;
    Point *pts = malloc(sizeof(Point) * (size_t)n);
    for (int i = 0; i < n; i++) scanf("%lld %lld", &pts[i].x, &pts[i].y);
    qsort(pts, (size_t)n, sizeof(Point), cmp);
    for (int i = 0; i < n; i++) printf("%lld %lld\n", pts[i].x, pts[i].y);
    free(pts);
    return 0;
}
