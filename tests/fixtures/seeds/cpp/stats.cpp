#include <iostream>
#include <vector>
#include <iomanip>
using namespace std;

// Read the values announced by the first number.
vector<int> readValues() {
    int n = 0;
    vector<int> values;
    if (!(cin >> n)) return values;
    if (n > 1000) n = 1000;
    for (int i = 0; i < n; ++i) {
        int x;
        if (!(cin >> x)) break;
        values.push_back(x);
    }
    return values;
}

string label(int total) {
    int r = total % 4;
    if (r < 0) r = -r;
    string name;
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

int main() {
    vector<int> values = readValues();
    if (values.empty()) {
        cout << "empty" << endl;
        return 0;
    }
    int total = 0, largest = values[0], smallest = values[0], evens = 0;
    for (size_t i = 0; i < values.size(); i++) {
        total += values[i];
        if (values[i] > largest) largest = values[i];
        if (values[i] < smallest) smallest = values[i];
        if (values[i] % 2 == 0) evens++;
    }
    double mean = total / (double)values.size();
    int spread = largest - smallest;
    cout << total << " " << largest << " " << smallest << " " << evens << endl;
    cout << fixed << setprecision(2) << mean * 1.0 << endl;
    cout << spread << " " << label(total) << endl;
    return 0;
}
