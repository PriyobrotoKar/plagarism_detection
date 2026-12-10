import java.util.*;

public class Stats {
    // Read the values announced by the first number.
    static int[] readValues(Scanner sc) {
        if (!sc.hasNextInt()) return new int[0];
        int n = sc.nextInt();
        if (n < 0) n = 0;
        if (n > 1000) n = 1000;
        int[] buf = new int[n];
        int count = 0;
        for (int i = 0; i < n; i++) {
            if (!sc.hasNextInt()) break;
            buf[count] = sc.nextInt();
            count++;
        }
        return Arrays.copyOf(buf, count);
    }

    static String label(int total) {
        int r = Math.abs(total % 4);
        String name;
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

    public static void main(String[] args) {
        Scanner sc = new Scanner(System.in);
        int[] values = readValues(sc);
        if (values.length == 0) {
            System.out.println("empty");
            return;
        }
        int total = 0;
        int largest = values[0];
        int smallest = values[0];
        int evens = 0;
        for (int i = 0; i < values.length; i++) {
            total += values[i];
            if (values[i] > largest) largest = values[i];
            if (values[i] < smallest) smallest = values[i];
            if (values[i] % 2 == 0) evens++;
        }
        double mean = total / (double) values.length;
        int spread = largest - smallest;
        System.out.println(total + " " + largest + " " + smallest + " " + evens);
        System.out.println(String.format("%.2f", mean * 1.0));
        System.out.println(spread + " " + label(total));
    }
}
