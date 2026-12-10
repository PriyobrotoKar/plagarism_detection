import java.util.Scanner;

public class Primes {
    static boolean isPrime(int n) {
        if (n < 2) return false;
        for (int d = 2; d * d <= n; d++) {
            if (n % d == 0) return false;
        }
        return true;
    }

    static int gcd(int a, int b) {
        a = Math.abs(a);
        b = Math.abs(b);
        while (b != 0) {
            int t = a % b;
            a = b;
            b = t;
        }
        return a;
    }

    static int digitSum(int n) {
        int s = 0;
        n = Math.abs(n);
        while (n > 0) {
            s += n % 10;
            n /= 10;
        }
        return s;
    }

    public static void main(String[] args) {
        Scanner sc = new Scanner(System.in);
        int[] nums = new int[12];
        int k = 0;
        while (k < 12 && sc.hasNextInt()) {
            nums[k] = sc.nextInt();
            k++;
        }
        int count = 0, g = 0;
        for (int i = 0; i < k; i++) {
            if (isPrime(nums[i])) count++;
            g = gcd(g, nums[i]);
        }
        System.out.println(count + " " + g);
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < k; i++) {
            sb.append(digitSum(nums[i]));
            if (i + 1 < k) sb.append(" ");
        }
        System.out.println(sb.toString());
        if (count > 2) System.out.println("many"); else System.out.println("few");
    }
}
