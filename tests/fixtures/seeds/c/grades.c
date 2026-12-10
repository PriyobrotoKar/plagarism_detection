#include <stdio.h>

char grade(int score) {
    int k = score / 10;
    char g;
    if (k == 10) g = 'A';
    else if (k == 9) g = 'A';
    else if (k == 8) g = 'B';
    else if (k == 7) g = 'C';
    else if (k == 6) g = 'D';
    else g = 'F';
    return g;
}

int main(void) {
    int counts[5] = {0, 0, 0, 0, 0};
    const char letters[] = "ABCDF";
    int v, passed = 0, failed = 0, best = 0;
    while (scanf("%d", &v) == 1) {
        if (v < 0) v = 0;
        if (v > 100) v = 100;
        char g = grade(v);
        for (int j = 0; j < 5; j++) {
            if (letters[j] == g) counts[j]++;
        }
        if (v >= 40) passed++;
        else failed++;
        if (v > best) best = v;
    }
    for (int j = 0; j < 5; j++) printf("%c %d\n", letters[j], counts[j]);
    printf("%d %d\n%d\n", passed, failed, best);
    return 0;
}
