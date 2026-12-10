import sys


def read_numbers():
    data = sys.stdin.read().split()
    if not data:
        return []
    n = int(data[0])
    n = max(0, min(n, len(data) - 1))
    return [int(x) for x in data[1:n + 1]]


def summarise(values):
    # running totals
    total = 0
    largest = values[0]
    smallest = values[0]
    evens = 0
    for i in range(len(values)):
        v = values[i]
        total += v
        if v > largest:
            largest = v
        if v < smallest:
            smallest = v
        if v % 2 == 0:
            evens += 1
    return total, largest, smallest, evens


def label(total):
    r = total % 4
    if r == 0:
        name = "zero"
    elif r == 1:
        name = "one"
    elif r == 2:
        name = "two"
    else:
        name = "three"
    return name


def main():
    values = read_numbers()
    if len(values) == 0:
        print("empty")
        return
    total, largest, smallest, evens = summarise(values)
    mean = total / len(values)
    spread = largest - smallest
    print(total, largest, smallest, evens)
    print("%.2f" % (mean * 1.0))
    print(spread, label(total))


main()
