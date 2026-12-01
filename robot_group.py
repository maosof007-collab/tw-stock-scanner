# -*- coding: utf-8 -*-
"""robot_group.py — 機器人族群的系統讀數(營收排名、股價、量能、展覽前後)。只讀本機檔,不發請求。
名單(誰算機器人、角色、證據等級)寫在 make_poster_robot.py;這裡只負責算數字。

  stats(codes)        每檔一列:月營收(億)、年增、月增、近3月合計年增、前3月、累計年增、是否創高、
                      近 1/2/5/20 日漲跌、大盤高點以來、距 250 日高、20 日均額、今天量是均量幾倍、是否漲停、是否在季線上
  market()            大盤同一組數字(對照用)
  rev_trend(codes)    這群公司每個月的營收年增中位數(近 13 個月)
  expo_study(codes, expos)  歷年開展前 PRE 日、開展後 POST 日,這群等權 − 全部個股等權

手動檢查:python -X utf8 robot_group.py show 2049 4576   (不帶參數只印這段說明)"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

D = Path(__file__).parent / "data"
PRE, POST = 20, 20          # 展覽前後看幾個交易日(跟「季節與展覽」海報同一口徑)
LIMIT_UP = 9.4              # 當日漲幅 ≥ 這個數當成漲停


def _px(code: str) -> pd.DataFrame | None:
    f = next((D / f"{code}{s}.csv" for s in (".TW", ".TWO") if (D / f"{code}{s}.csv").exists()), None)
    if f is None:
        return None
    p = pd.read_csv(f, parse_dates=["Date"]).set_index("Date")
    return p[p["Close"].notna()]


def _bm() -> pd.Series:
    return pd.read_csv(D / "benchmark_TWII.csv", index_col=0, parse_dates=True).iloc[:, 0].dropna()


def peak_day() -> pd.Timestamp:
    """大盤近 250 個交易日的最高收盤日。"""
    return _bm().iloc[-250:].idxmax()


def _ret(cl: pd.Series, n: int) -> float:
    return float(cl.iloc[-1] / cl.iloc[-1 - n] - 1) * 100 if len(cl) > n else np.nan


def market() -> dict:
    bm = _bm()
    pk = peak_day()
    return dict(date=bm.index[-1], close=float(bm.iloc[-1]), d1=_ret(bm, 1), d2=_ret(bm, 2), d5=_ret(bm, 5), r20=_ret(bm, 20),
                since=float(bm.iloc[-1] / bm[pk] - 1) * 100, peak=pk)


def _rev_one(x: pd.DataFrame) -> dict:
    """x=單檔月營收(千元),依 ym 排序。"""
    out = dict(ym=None, rev=np.nan, yoy1=np.nan, mom=np.nan, yoy3=np.nan, yoy3_prev=np.nan, ytd=np.nan, hi=False, hi12=False, up_n=0)
    r = pd.to_numeric(x["rev"], errors="coerce").to_numpy(float)
    if len(r) < 2:
        return out
    ym = str(x["ym"].iloc[-1])
    out.update(ym=ym, rev=r[-1] / 1e5, mom=(r[-1] / r[-2] - 1) * 100 if r[-2] > 0 else np.nan)
    if len(r) >= 13 and r[-13] > 0:
        out["yoy1"] = (r[-1] / r[-13] - 1) * 100
    if len(r) >= 15 and r[-15:-12].sum() > 0:
        out["yoy3"] = (r[-3:].sum() / r[-15:-12].sum() - 1) * 100
    if len(r) >= 18 and r[-18:-15].sum() > 0:
        out["yoy3_prev"] = (r[-6:-3].sum() / r[-18:-15].sum() - 1) * 100
    m = int(ym[5:7])                                        # 累計:今年 1 月到最新月 vs 去年同期
    if len(r) >= 12 + m and r[-12 - m:-12].sum() > 0:
        out["ytd"] = (r[-m:].sum() / r[-12 - m:-12].sum() - 1) * 100
    out["hi"] = bool(len(r) >= 24 and r[-1] >= np.nanmax(r) - 1e-9)          # 2019 年以來單月最高
    out["hi12"] = bool(len(r) >= 12 and r[-1] >= np.nanmax(r[-12:]) - 1e-9)   # 近 12 個月最高
    n = 0                                                   # 連續幾個月年增為正
    for k in range(1, min(len(r) - 12, 36) + 1):
        if r[-k - 12] > 0 and r[-k] > r[-k - 12]:
            n += 1
        else:
            break
    out["up_n"] = n
    return out


def stats(codes) -> pd.DataFrame:
    rev = pd.read_csv(D / "_rev_history.csv", dtype={"code": str})
    rev = rev[rev["code"].isin(set(codes))].sort_values("ym")
    pk = peak_day()
    try:
        import disposal
        dis = disposal.current_set()                    # 上市+上櫃(直接讀 _disposal_now.csv 只有上市)
    except Exception:
        dis = set()
    rows = []
    for c in codes:
        d: dict = {"code": c}
        d.update(_rev_one(rev[rev["code"] == c]))
        p = _px(c)
        if p is not None and len(p) > 25:
            cl = p["Close"]
            amt = cl * p["Volume"] / 1e8
            base = cl[:pk]
            d.update(date=cl.index[-1], close=float(cl.iloc[-1]), d1=_ret(cl, 1), d2=_ret(cl, 2), d5=_ret(cl, 5), r20=_ret(cl, 20),
                     since=float(cl.iloc[-1] / base.iloc[-1] - 1) * 100 if len(base) else np.nan,
                     off_hi=float(cl.iloc[-1] / cl.iloc[-250:].max() - 1) * 100,
                     amt=float(amt.iloc[-1]), amt20=float(amt.iloc[-21:-1].mean()),
                     vr=float(p["Volume"].iloc[-1] / p["Volume"].iloc[-21:-1].mean()) if p["Volume"].iloc[-21:-1].mean() > 0 else np.nan,
                     above60=bool(len(cl) >= 60 and cl.iloc[-1] >= cl.iloc[-60:].mean()),
                     lim1=bool(_ret(cl, 1) >= LIMIT_UP),
                     lim2=int(sum(float(cl.iloc[-k] / cl.iloc[-k - 1] - 1) * 100 >= LIMIT_UP for k in (1, 2))))
        d["disposal"] = c in dis
        rows.append(d)
    return pd.DataFrame(rows).set_index("code")


def rev_trend(codes, months: int = 13) -> pd.DataFrame:
    """每個月:這群公司營收年增的中位數、年增為正的家數比例、合計營收年增。"""
    rev = pd.read_csv(D / "_rev_history.csv", dtype={"code": str})
    R = rev[rev["code"].isin(set(codes))].pivot_table(index="ym", columns="code", values="rev", aggfunc="last").sort_index()
    Y = (R / R.shift(12) - 1) * 100
    both = R.notna() & R.shift(12).notna()
    tot = (R.where(both).sum(axis=1) / R.shift(12).where(both).sum(axis=1) - 1) * 100
    out = pd.DataFrame(dict(med=Y.median(axis=1), pos=(Y > 0).sum(axis=1) / Y.notna().sum(axis=1) * 100, n=Y.notna().sum(axis=1), tot=tot))
    return out.dropna(subset=["med"]).iloc[-months:]


def expo_study(codes, expos: list[dict]) -> pd.DataFrame:
    """expos=[{name, dates:{年: 'YYYY-MM-DD'}}]。回傳每個展、每一年:這群等權 − 全部個股等權(展前 PRE 日、展後 POST 日)。"""
    import make_poster_gapup as gp
    C = gp.panel()["Close"]
    sl = pd.read_csv(D / "stock_list.csv", dtype=str, encoding="utf-8-sig").drop_duplicates("code").set_index("code")
    allc = [c for c in C.columns if c in sl.index and pd.notna(sl.sector[c])]
    Cs = C[allc]
    mine = [c for c in codes if c in Cs.columns]
    rows = []
    for e in expos:
        for y, d in e["dates"].items():
            i = int(np.searchsorted(C.index.values, np.datetime64(pd.Timestamp(d)), side="left"))
            if i - PRE - 1 < 0:
                continue
            pre_all = Cs.iloc[i - 1] / Cs.iloc[i - 1 - PRE] - 1
            a = pre_all[mine].dropna()
            if len(a) < 5:
                continue
            r = dict(expo=e["name"], y=int(y), n=len(a), pre=float(a.mean() - pre_all.mean()) * 100, post=np.nan)
            if i + POST - 1 < len(C):
                post_all = Cs.iloc[i - 1 + POST] / Cs.iloc[i - 1] - 1
                b = post_all[mine].dropna()
                if len(b) >= 5:
                    r["post"] = float(b.mean() - post_all.mean()) * 100
            rows.append(r)
    return pd.DataFrame(rows)


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "show":
        pd.set_option("display.width", 250)
        pd.set_option("display.max_columns", 40)
        print({k: (round(v, 2) if isinstance(v, float) else v) for k, v in market().items()})
        print(stats(sys.argv[2:]).round(1).T.to_string())
    else:
        print(__doc__)
