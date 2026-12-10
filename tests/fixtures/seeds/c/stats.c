#include <stdio.h>

/* Read up to n integers and print simple statistics. */
static int read_values(int *values, int limit) {
    int n = 0, count = 0;
    if (scanf("%d", &n) != 1) return 0;
    if (n > limit) n = limit;
    for (int i = 0; i < n; i++) {
        if (scanf("%d", &values[count]) != 1) break;
        count++;
    }
    return count;
}

static const char *label(int total) {
    int r = total % 4;
    if (r < 0) r = -r;
    const char *name;
    if (r == 0) {
        name = "zero";
    } else if (r == 1) {
        name = "one";
    } else if (r == 2) {
        name = "two";
    } else {
        name = "three";
    }
    return name;
}

int main(void) {
    int values[1000];
    int n = read_values(values, 1000);
    if (n <= 0) {
        printf("empty\n");
        return 0;
    }
    int total = 0;
    int largest = values[0];
    int smallest = values[0];
    int evens = 0;
    for (int i = 0; i < n; i++) {
        total += values[i];
        if (values[i] > largest) largest = values[i];
        if (values[i] < smallest) smallest = values[i];
        if (values[i] % 2 == 0) evens++;
    }
    double mean = total / (double)n;
    int spread = largest - smallest;
    printf("%d %d %d %d\n", total, largest, smallest, evens);
    printf("%.2f\n", mean * 1.0);
    printf("%d %s\n", spread, label(total));
    return 0;
}
