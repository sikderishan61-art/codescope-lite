"""Functions and a class with hand-computed complexity values."""


def simple(a, b):
    return a + b


def branchy(n):
    if n == 0:
        return "zero"
    elif n == 1:
        return "one"
    elif n == 2:
        return "two"
    elif n == 3:
        return "three"
    elif n == 4:
        return "four"
    elif n == 5:
        return "five"
    elif n == 6:
        return "six"
    elif n == 7:
        return "seven"
    elif n == 8:
        return "eight"
    elif n == 9:
        return "nine"
    elif n == 10:
        return "ten"
    return "many"


def nested(rows):
    total = 0
    for row in rows:
        if row:
            for cell in row:
                if cell > 0:
                    while cell > 10:
                        cell -= 10
                        if cell == 3:
                            total += 1
    return total


class Calculator:
    def add(self, a, b):
        return a + b

    def sign(self, value):
        if value > 0:
            return 1
        if value < 0:
            return -1
        return 0
