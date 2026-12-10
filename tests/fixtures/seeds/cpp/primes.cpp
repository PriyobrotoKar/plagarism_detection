#include <iostream>
#include <vector>
#include <cstdlib>
using namespace std;

bool isPrime(int n) {
    if (n < 2) return false;
    for (int d = 2; d * d <= n; d++) {
        if (n % d == 0) return false;
    }
    return true;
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

int digitSum(int n) {
    int s = 0;
    n = abs(n);
    while (n > 0) {
        s += n % 10;
        n /= 10;
    }
    return s;
}

int main() {
    vector<int> nums;
    int x;
    while (nums.size() < 12 && cin >> x) nums.push_back(x);
    int count = 0, g = 0;
    for (int v : nums) {
        if (isPrime(v)) count++;
        g = gcd(g, v);
    }
    cout << count << " " << g << "\n";
    for (size_t i = 0; i < nums.size(); i++) {
        cout << digitSum(nums[i]);
        if (i + 1 < nums.size()) cout << " ";
    }
    cout << "\n";
    if (count > 2) cout << "many\n"; else cout << "few\n";
    return 0;
}
