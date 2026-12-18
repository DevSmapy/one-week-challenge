"""Run after final_data.ipynb. All candidate starts use Monday rank in month."""

from itertools import combinations
from pathlib import Path

import pandas as pd

from schedule_keys import validate_candidates, validate_history

out = Path(__file__).resolve().parents[1] / "outputs/final"
data = pd.read_csv(out / "baseline_check.csv", parse_dates=["상승주"])
first = ["선물", "홈파티", "다이어리", "플래너", "파티게임"]
second = ["보드게임", "달력", "집밥/장보기"]
data = data[data.그룹.isin(first + second)].copy()
validate_history(data, first + second)
plans = [10 * m + w for m in (10, 11, 12) for w in range(1, 5)]
dates = {
    (y, p): pd.date_range(f"{y}-{p // 10}-01", periods=p % 10, freq="W-MON")[-1]
    for y in range(2021, 2026)
    for p in plans
}
for p in plans:
    delta = (data.시즌.map(lambda y, plan=p: dates[y, plan]) - data.상승주).dt.days
    data[p] = delta.map(
        lambda d: (
            "신호 없음"
            if pd.isna(d)
            else "지연"
            if d > 0
            else "조기"
            if d < -14
            else "적기"
        )
    )
metrics = ["적기", "조기", "지연", "신호 없음"]
rows = []
for k, g in data.groupby(["기준월", "탐색시작월", "기준율"]):
    valid = [p for p in plans if p // 10 >= k[1]]
    for a, b in [*combinations(valid, 2), *((p, p) for p in valid)]:
        v = g[a].where(g.그룹.isin(first), g[b])
        counts = v.value_counts().reindex(metrics, fill_value=0)
        assert counts.sum() == 40
        rows.append([*k, a, b, *counts])
summary = pd.DataFrame(
    rows, columns=["기준월", "탐색시작월", "기준율", "1차", "2차", *metrics]
)
validate_candidates(summary)
for k, g in summary.groupby(["기준월", "탐색시작월", "기준율"]):
    print(
        k,
        g.nlargest(2, "적기").iloc[:, 3:].values.tolist(),
        g[(g["1차"].isin([104, 111, 121])) & (g["2차"] == 121)]
        .iloc[:, 3:]
        .values.tolist(),
    )

# Illustrative 2027 calendar. Start earlier if preparation falls on a holiday.
bd = pd.offsets.CustomBusinessDay(holidays=["2027-10-04", "2027-10-11"])
calendar = []
for name in first + second:
    start = pd.Timestamp("2027-10-25" if name in first else "2027-12-06")
    lead = 14 if name in ["다이어리", "플래너", "파티게임"] else 7
    notice = bd.rollforward(start - pd.Timedelta(days=lead))
    assert 0 < (start - notice).days <= 14
    calendar.append(
        [
            name,
            notice - 3 * bd,
            bd.rollback(start - pd.Timedelta(days=14)),
            notice,
            start,
        ]
    )
df = pd.DataFrame(
    calendar, columns=["품목", "예고준비", "본행사준비", "고객예고", "할인"]
)
summary.to_csv(out / "expanded_comparison.csv", index=False, encoding="utf-8-sig")
data.to_csv(out / "expanded_history.csv", index=False, encoding="utf-8-sig")
df.to_csv(out / "recommended_2027.csv", index=False, encoding="utf-8-sig")
