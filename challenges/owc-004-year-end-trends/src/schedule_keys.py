"""Allowed OWC-004 comparison keys, independent of the input CSV contents."""

from itertools import combinations_with_replacement, product

CONDITIONS = ["기준월", "탐색시작월", "기준율"]
SETTINGS = {
    (base, start, rate)
    for (base, start), rate in product([(9, 10), (9, 11), (10, 11)], [10, 15, 20])
}
PLANS = tuple(10 * m + w for m in (10, 11, 12) for w in range(1, 5))


def validate_history(frame, items):
    expected = {
        (*setting, item, year)
        for setting, item, year in product(SETTINGS, items, range(2021, 2026))
    }
    actual = frame[CONDITIONS + ["그룹", "시즌"]]
    if len(frame) != 360 or set(actual.itertuples(index=False, name=None)) != expected:
        raise ValueError("기준별 8개 품목과 5개 시즌의 이력 360건을 확인하세요.")


def validate_candidates(summary):
    expected = {
        (base, start, rate, a, b)
        for base, start, rate in SETTINGS
        for a, b in combinations_with_replacement(PLANS, 2)
        if a // 10 >= start
    }
    actual = summary[CONDITIONS + ["1차", "2차"]]
    if (
        len(summary) != 450
        or set(actual.itertuples(index=False, name=None)) != expected
    ):
        raise ValueError("기준월·탐색 시작월·기준율별 허용 일정 450건을 확인하세요.")
