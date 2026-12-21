# -*- coding: utf-8 -*-
"""資安樹用的本機財報小工具:2026 前三季對 2025 前三季(營收、毛利率、營益率、費用率、每股盈餘)與單季毛利率。
只讀 data/fundamentals/<代號>_TaiwanStockFinancialStatements.json,不連網。merge_cyber.py 與 make_slides.py 共用。
注意:新掛牌公司(例:奧義賽博 7823)第一年的資料只有「前三季累計」一列(日期 09-30),不是單季;這裡會自動辨認。
手動檢查:python -X utf8 data/industry_trees/_src/cyber/fin_local.py 7765 6690      印出這幾檔的數字"""
import json
import os
import sys

import pandas as pd

KEYS = ["Revenue", "GrossProfit", "OperatingIncome", "OperatingExpenses", "EPS"]


def wide(code: str) -> pd.DataFrame:
    p = f"data/fundamentals/{code}_TaiwanStockFinancialStatements.json"
    if not os.path.exists(p):
        return pd.DataFrame()
    d = pd.DataFrame(json.load(open(p, encoding="utf-8")))
    d = d[d["type"].isin(KEYS)]
    return d.pivot_table(index="date", columns="type", values="value", aggfunc="first").sort_index()


def _ytd(w: pd.DataFrame, y: int):
    """y 年前三季合計。只有 09-30 一列(沒有 03-31、06-30)時,那一列就是累計。資料不齊回 None。"""
    x = w[(w.index >= f"{y}-01-01") & (w.index <= f"{y}-09-30")]
    if len(x) == 3 or (len(x) == 1 and x.index[0].endswith("09-30")):
        return x.sum()
    return None


def one(code: str) -> dict:
    """回傳 dict(rev 億元, g 營收年增%, gm/gm0 毛利率 今年/去年, opm/opm0, opx/opx0 費用率, op/op0 營業利益億元, eps/eps0, q 單季毛利率序列[(季, %)])。缺資料回 {}。"""
    w = wide(code)
    if w.empty:
        return {}
    a, b = _ytd(w, 2026), _ytd(w, 2025)
    if a is None or b is None or not b["Revenue"]:
        return {}
    pct = lambda n, d: round(100 * n / d, 1) if d else None                     # noqa: E731
    qs = []
    for dte, r in w[w.index >= "2025-09-30"].iterrows():
        single = not (dte.endswith("09-30") and len(w[(w.index >= dte[:4] + "-01-01") & (w.index < dte)]) == 0)
        if single and r.get("Revenue"):
            qs.append((f"{dte[:4]}Q{(int(dte[5:7]) + 2) // 3}", pct(r["GrossProfit"], r["Revenue"]), pct(r["OperatingIncome"], r["Revenue"])))
    return dict(rev=round(a["Revenue"] / 1e8, 1), g=round(100 * (a["Revenue"] / b["Revenue"] - 1), 1),
                gm=pct(a["GrossProfit"], a["Revenue"]), gm0=pct(b["GrossProfit"], b["Revenue"]),
                opm=pct(a["OperatingIncome"], a["Revenue"]), opm0=pct(b["OperatingIncome"], b["Revenue"]),
                opx=pct(a["OperatingExpenses"], a["Revenue"]), opx0=pct(b["OperatingExpenses"], b["Revenue"]),
                op=round(a["OperatingIncome"] / 1e8, 2), op0=round(b["OperatingIncome"] / 1e8, 2),
                eps=round(float(a["EPS"]), 2), eps0=round(float(b["EPS"]), 2), q=qs)


def line(f: dict) -> str:
    """公司卡上的一行字。"""
    if not f:
        return ""
    n = lambda v: f"{v:.1f}".replace("-", "−")                                   # noqa: E731
    s = lambda v: f"{v:+.1f}".replace("-", "−")                                  # noqa: E731
    return (f"2026 前三季營收 {f['rev']:.1f} 億元({s(f['g'])}%);毛利率 {n(f['gm'])}%(去年同期 {n(f['gm0'])}%);"
            f"營益率 {n(f['opm'])}%(去年同期 {n(f['opm0'])}%);費用率 {n(f['opx'])}%(去年同期 {n(f['opx0'])}%)")


def table(codes) -> pd.DataFrame:
    rows = {c: one(c) for c in codes}
    return pd.DataFrame.from_dict({c: {k: v for k, v in r.items() if k != "q"} for c, r in rows.items() if r}, orient="index")


if __name__ == "__main__":
    for c in sys.argv[1:]:
        f = one(c)
        print(c, line(f) or "沒有資料", f.get("q", ""))
