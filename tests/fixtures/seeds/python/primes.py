import sys


def is_prime(n):
    if n < 2:
        return False
    d = 2
    while d * d <= n:
        if n % d == 0:
            return False
        d += 1
    return True


def gcd(a, b):
    a = abs(a)
    b = abs(b)
    while b != 0:
        t = a % b
        a = b
        b = t
    return a


def digit_sum(n):
    n = abs(n)
    s = 0
    while n > 0:
        s += n % 10
        n //= 10
    return s


def main():
    tokens = sys.stdin.read().split()
    nums = [int(t) for t in tokens[:12]]
    count = 0
    for x in nums:
        if is_prime(x):
            count += 1
    g = 0
    for x in nums:
        g = gcd(g, x)
    digits = [digit_sum(x) for x in nums]
    print(count, g)
    print(" ".join(str(d) for d in digits))
    if count > 2:
        print("many")
    else:
        print("few")


if __name__ == "__main__":
    main()
