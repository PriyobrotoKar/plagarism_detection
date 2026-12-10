#include <stdio.h>
#include <stdlib.h>

int is_prime(int n) {
    if (n < 2) return 0;
    for (int d = 2; d * d <= n; d++) {
        if (n % d == 0) return 0;
    }
    return 1;
}

int gcd(int a, int b) {
    a = abs(a);
    b = abs(b);
    while (b != 0) {
        int t = a % b;
        a = b;
        b = t;
    }
    return a;
}

int digit_sum(int n) {
    int s = 0;
    n = abs(n);
    while (n > 0) {
        s += n % 10;
        n /= 10;
    }
    return s;
}

int main() {
    int nums[12];
    int k = 0;
    while (k < 12 && scanf("%d", &nums[k]) == 1) k++;
    int count = 0, g = 0;
    for (int i = 0; i < k; i++) {
        if (is_prime(nums[i])) count++;
        g = gcd(g, nums[i]);
    }
    printf("%d %d\n", count, g);
    for (int i = 0; i < k; i++) {
        printf("%d", digit_sum(nums[i]));
        if (i + 1 < k) printf(" ");
    }
    printf("\n");
    if (count > 2) printf("many\n"); else printf("few\n");
    return 0;
}
