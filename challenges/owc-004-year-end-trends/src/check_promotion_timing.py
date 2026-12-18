"""Recheck OWC-004 from the two weekly CSVs. No database or output writes."""

from pathlib import Path

import pandas as pd

from schedule_keys import CONDITIONS, PLANS, validate_candidates, validate_history

ROOT = Path(__file__).resolve().parents[1]
FIRST = ("선물", "홈파티", "파티게임", "다이어리", "플래너")
SECOND = ("보드게임", "달력", "집밥/장보기")
METRICS = ["적기", "조기", "지연", "신호 없음"]


def read_weekly(name):
    return pd.read_csv(
        ROOT / "data" / f"owc004_{name}.csv",
        header=[0, 1],
        index_col=0,
        parse_dates=True,
    )


def signals(series, year, base_month, start_month, threshold):
    weeks = series.index
    baseline = series[
        (weeks.year == year)
        & (weeks.month == base_month)
        & ((weeks + pd.Timedelta(days=6)).month == base_month)
    ]
    season = series.loc[f"{year}-{start_month:02}" : f"{year + 1}-01"]
    assert baseline.median() > 0 and season.notna().all() and baseline.notna().all()
    high = season >= baseline.median() * (100 + threshold) / 100
    ends = season.index[high.rolling(2).sum() == 2]
    onset = ends[0] - pd.Timedelta(days=7) if len(ends) else pd.NaT
    return onset, season.idxmax()


def evaluate(frame, first, second):
    result = []
    for row in frame.itertuples():
        code = first if row.그룹 in FIRST else second
        start = pd.date_range(
            f"{row.시즌}-{code // 10}-01", periods=code % 10, freq="W-MON"
        )[-1]
        days = (row.상승주 - start).days
        if pd.isna(days):
            status = "신호 없음"
        elif days < 0:
            status = "지연"
        else:
            status = "적기" if days <= 14 else "조기"
        result.append((row.그룹, status, 0 <= (row.최고점주 - start).days < 21))
    return pd.DataFrame(result, columns=["그룹", "판정", "정점포함"])


def counts(result):
    return result.판정.value_counts().reindex(METRICS, fill_value=0).tolist()


def main():
    weekly = read_weekly("weekly")["일반"]
    terms = read_weekly("keywords").droplevel(0, axis=1)
    raw = weekly.join(terms)
    assert raw.index.equals(pd.date_range("2021-01-04", "2026-01-19", freq="W-MON"))
    assert raw.columns.is_unique
    out = ROOT / "outputs" / "final"
    hist = pd.read_csv(out / "expanded_history.csv", parse_dates=["상승주", "최고점주"])
    summary = pd.read_csv(out / "expanded_comparison.csv")
    validate_history(hist, FIRST + SECOND)
    validate_candidates(summary)
    groups = hist.groupby(CONDITIONS)
    for key, frame in groups:
        assert set(frame.그룹) == set(FIRST + SECOND) and len(frame) == 40
        for row in frame.itertuples():
            onset, peak = signals(raw[row.그룹], row.시즌, *key)
            assert peak == row.최고점주
            assert onset == row.상승주 or (pd.isna(onset) and pd.isna(row.상승주))
    for code in PLANS:
        expected = evaluate(hist, code, code)["판정"]
        mismatch = hist[str(code)].ne(expected)
        if mismatch.any():
            details = hist.loc[mismatch, CONDITIONS + ["그룹", "시즌", str(code)]]
            raise ValueError(f"일정 {code}의 저장 판정 불일치\n{details.head()}")
    for plan in summary.to_dict("records"):
        frame = groups.get_group(tuple(plan[k] for k in CONDITIONS))
        result = evaluate(frame, plan["1차"], plan["2차"])
        assert counts(result) == [plan[k] for k in METRICS], plan
    print("상승주·최고점주 360행, 품목별 판정 4,320건, 일정 비교 450행 일치")
    base = groups.get_group((9, 10, 15))
    for a, b in [(121, 121), (104, 104), (104, 121)]:
        result = evaluate(base, a, b)
        print(
            a,
            b,
            dict(zip(METRICS, counts(result))),
            "3주 내 정점",
            result.정점포함.sum(),
        )
        print(pd.crosstab(result.그룹, result.판정))
    for term in ("홈파티 음식", "홈파티 용품", "크리스마스 선물"):
        rows = [
            (term, y, *signals(terms[term], y, 9, 10, 15)) for y in range(2021, 2026)
        ]
        detail = pd.DataFrame(rows, columns=["그룹", "시즌", "상승주", "최고점주"])
        for code in (104, 121):
            result = evaluate(detail, code, code)
            print(
                term,
                code,
                dict(zip(METRICS, counts(result))),
                "3주 내 정점",
                result.정점포함.sum(),
            )


if __name__ == "__main__":
    main()
