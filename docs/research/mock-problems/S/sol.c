#include <stdio.h>
#include <stdlib.h>

static int *parent, *sz;

static int find(int a) {
    while (parent[a] != a) {
        parent[a] = parent[parent[a]];
        a = parent[a];
    }
    return a;
}

int main(void) {
    int n, m;
    if (scanf("%d %d", &n, &m) != 2) return 0;
    parent = malloc(sizeof(int) * (size_t)(n + 1));
    sz = malloc(sizeof(int) * (size_t)(n + 1));
    for (int i = 0; i <= n; i++) { parent[i] = i; sz[i] = 1; }
    int comps = n;
    for (int i = 0; i < m; i++) {
        int u, v;
        scanf("%d %d", &u, &v);
        int a = find(u), b = find(v);
        if (a != b) {
            if (sz[a] < sz[b]) { int t = a; a = b; b = t; }
            parent[b] = a;
            sz[a] += sz[b];
            comps--;
        }
    }
    int biggest = 0;
    for (int r = 1; r <= n; r++)
        if (parent[r] == r && sz[r] > biggest) biggest = sz[r];
    printf("%d\n%d\n", comps, biggest);
    free(parent);
    free(sz);
    return 0;
}
