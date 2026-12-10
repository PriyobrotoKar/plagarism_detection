#include <iostream>
#include <map>
#include <string>
using namespace std;

class Gradebook {
public:
    void add(int score) {
        if (score < 0) score = 0;
        if (score > 100) score = 100;
        counts[grade(score)]++;
        if (score >= 40) passed++;
        else failed++;
        if (score > best) best = score;
    }
    void print() const {
        string letters = "ABCDF";
        for (char g : letters) {
            auto it = counts.find(g);
            cout << g << " " << (it == counts.end() ? 0 : it->second) << endl;
        }
        cout << passed << " " << failed << endl << best << endl;
    }
private:
    static char grade(int score) {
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
    map<char, int> counts;
    int passed = 0;
    int failed = 0;
    int best = 0;
};

int main() {
    Gradebook book;
    int v;
    while (cin >> v) book.add(v);
    book.print();
    return 0;
}
