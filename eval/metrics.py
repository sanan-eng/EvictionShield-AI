"""Aggregate exact-match counts without exposing individual notice values."""

from collections import Counter


def accuracy(expected: dict, actual: dict, correct: Counter, total: Counter) -> None:
    for field, value in expected.items():
        total[field] += 1
        correct[field] += int(field in actual and actual[field] == value)


def ratio(correct: int, total: int) -> str:
    return f"{correct}/{total} ({correct / total:.1%})" if total else "Not measured"
