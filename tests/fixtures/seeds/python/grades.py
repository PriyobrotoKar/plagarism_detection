import sys


def grade(score):
    k = score // 10
    if k >= 9:
        return "A"
    elif k == 8:
        return "B"
    elif k == 7:
        return "C"
    elif k == 6:
        return "D"
    return "F"


def histogram(scores):
    counts = {}
    for s in scores:
        g = grade(s)
        counts[g] = counts.get(g, 0) + 1
    return counts


def main():
    data = sys.stdin.read().split()
    scores = []
    for tok in data:
        v = int(tok)
        if v < 0:
            v = 0
        if v > 100:
            v = 100
        scores.append(v)
    counts = histogram(scores)
    passed = 0
    failed = 0
    for s in scores:
        if s >= 40:
            passed += 1
        else:
            failed += 1
    for g in "ABCDF":
        print(g, counts.get(g, 0))
    print(passed, failed)
    best = max(scores) if scores else 0
    print(best)


main()
