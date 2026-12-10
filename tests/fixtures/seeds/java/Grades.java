import java.util.*;

public class Grades {
    private final Map<Character, Integer> counts = new HashMap<>();
    private int passed = 0;
    private int failed = 0;
    private int best = 0;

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

    void add(int score) {
        if (score < 0) score = 0;
        if (score > 100) score = 100;
        char g = grade(score);
        counts.put(g, counts.getOrDefault(g, 0) + 1);
        if (score >= 40) passed++;
        else failed++;
        if (score > best) best = score;
    }

    void print() {
        for (char g : "ABCDF".toCharArray()) {
            System.out.println(g + " " + counts.getOrDefault(g, 0));
        }
        System.out.println(passed + " " + failed);
        System.out.println(best);
    }

    public static void main(String[] args) {
        Scanner sc = new Scanner(System.in);
        Grades book = new Grades();
        while (sc.hasNextInt()) book.add(sc.nextInt());
        book.print();
    }
}
