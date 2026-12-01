"""領漲股先跌 —— Jeremy Grantham 說的泡沫破掉前訊號,拿台股日線驗。

他的說法(Bloomberg Odd Lots 訪談,2026-06):大盤還在漲,前一年漲最多的那批股票卻先跌(1929、2021 都這樣)。
這裡有兩種算法(台股版,只用本機日線 2015 起;領漲股 = 漲幅排前 10% 的普通股,那段期間每日成交值中位數 >= 0.5 億):
  calendar() 照原話:Y 年領漲股,在 Y+1 年到大盤當年最高點那天是漲是跌。
  at()/monthly() 滾動版:觀察日 T 往回 126 個交易日 = 「最後半年」,再往回 252 個交易日 = 「前一年」;
                 訊號 = 最後半年大盤上漲,而領漲股的漲跌中位數是負的。每個月底算一次,看亮了之後大盤怎樣。
海報:make_poster_leaders_first.py
只讀本機檔,不發請求。  python -X utf8 leaders_first.py
"""
from __future__ import annotations

import glob
import os
import re

import numpy as np
import pandas as pd

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
TEST, FORM = 126, 252            # 最後半年、前一年(交易日)
TOP, MINVAL = 0.10, 5e7          # 領漲=前 10%;成交值門檻 0.5 億


def panels() -> tuple[pd.DataFrame, pd.DataFrame]:
    """(收盤, 成交值) 兩張寬表;只收 4 碼普通股(00 開頭的 ETF 不收)。"""
    cl, tv = {}, {}
    for p in glob.glob(os.path.join(DATA, "*.TW*.csv")):
        m = re.match(r"(\d{4})\.TWO?\.csv$", os.path.basename(p))
        if not m or m.group(1).startswith("00"):
            continue
        try:
            d = pd.read_csv(p, usecols=["Date", "Close", "Volume"], parse_dates=["Date"]).dropna(subset=["Close"])
        except Exception:
            continue
        if len(d) < 60:
            continue
        d = d.drop_duplicates("Date").set_index("Date")
        cl[m.group(1)] = d.Close
        tv[m.group(1)] = d.Close * d.Volume
    c = pd.DataFrame(cl).sort_index()
    return c, pd.DataFrame(tv).reindex(c.index)


def index_close() -> pd.Series:
    s = pd.read_csv(os.path.join(DATA, "benchmark_TWII.csv"), parse_dates=["Date"]).set_index("Date").Close.dropna()
    return s[~s.index.duplicated()].sort_index()


def at(c: pd.DataFrame, tv: pd.DataFrame, ix: pd.Series, t: pd.Timestamp) -> dict | None:
    """觀察日 t 的一筆結果;資料不夠回 None。"""
    days = c.index
    i = days.searchsorted(t, side="right") - 1
    if i < TEST + FORM:
        return None
    d2, d1, d0 = days[i], days[i - TEST], days[i - TEST - FORM]
    a, b, e = c.iloc[i - TEST - FORM], c.iloc[i - TEST], c.iloc[i]
    val = tv.iloc[i - TEST - FORM:i - TEST].median()
    ok = a.notna() & b.notna() & e.notna() & (a > 0) & (val >= MINVAL)
    if ok.sum() < 100:
        return None
    form = (b / a - 1)[ok]
    test = (e / b - 1)[ok]
    n = max(int(round(len(form) * TOP)), 10)
    lead = form.sort_values(ascending=False).index[:n]
    ixs = ix.reindex(days).ffill()
    return dict(t=d2, d1=d1, d0=d0, n_all=int(ok.sum()), n=n, leaders=list(lead),
                form_med=float(form[lead].median()), lead_med=float(test[lead].median()),
                lead_down=float((test[lead] < 0).mean()), all_med=float(test.median()),
                idx=float(ixs.iloc[i] / ixs.iloc[i - TEST] - 1),
                test=test[lead].sort_values(), form=form[lead])


def fwd(ix: pd.Series, t: pd.Timestamp, n: int) -> float | None:
    i = ix.index.searchsorted(t, side="right") - 1
    return float(ix.iloc[i + n] / ix.iloc[i] - 1) if i + n < len(ix) else None


def worst(ix: pd.Series, t: pd.Timestamp, n: int = 252) -> float | None:
    """之後 n 個交易日內,收盤最低比觀察日低多少(資料不滿 n 天就用到最後一天)。"""
    i = ix.index.searchsorted(t, side="right") - 1
    w = ix.iloc[i:i + n + 1]
    return float(w.min() / ix.iloc[i] - 1) if len(w) > 1 else None


def monthly(c, tv, ix) -> pd.DataFrame:
    """每個月最後一個交易日算一次,看訊號亮的月份之後大盤怎樣。"""
    rows = []
    for t in c.groupby([c.index.year, c.index.month]).tail(1).index:
        r = at(c, tv, ix, t)
        if r is None:
            continue
        rows.append(dict(t=r["t"], idx=r["idx"], lead_med=r["lead_med"], lead_down=r["lead_down"], all_med=r["all_med"],
                         sig=bool(r["idx"] > 0 and r["lead_med"] < 0),
                         sig10=bool(r["idx"] >= 0.10 and r["lead_med"] < 0),
                         f6=fwd(ix, r["t"], 126), f12=fwd(ix, r["t"], 252), worst=worst(ix, r["t"])))
    return pd.DataFrame(rows)


def calendar(c: pd.DataFrame, tv: pd.DataFrame, ix: pd.Series) -> list[dict]:
    """照原話的算法:Y 年領漲股(當年漲幅前 10%),在 Y+1 年「到大盤當年最高收盤那天」與「到年底(或最新)」的表現。
    sig = 到大盤最高點那天,大盤上漲而領漲股中位數下跌;short = 最高點離年初不到 20 個交易日(幾乎沒有東西可看)。"""
    ixs = ix.reindex(c.index).ffill()
    last = lambda d: c.index[c.index.searchsorted(pd.Timestamp(d), side="right") - 1]
    out = []
    for y in range(c.index[0].year, c.index[-1].year):
        a = last(f"{y - 1}-12-31") if y > c.index[0].year else c.index[0]
        b, e = last(f"{y}-12-31"), last(f"{y + 1}-12-31")
        nxt = ixs[(ixs.index > b) & (ixs.index <= e)]
        pk = nxt.idxmax()
        ok = c.loc[a].notna() & c.loc[b].notna() & (tv.loc[a:b].median() >= MINVAL)
        form = (c.loc[b] / c.loc[a] - 1)[ok]
        n = max(int(round(len(form) * TOP)), 10)
        lead = list(form.sort_values(ascending=False).index[:n])
        r_pk = (c.loc[pk, lead] / c.loc[b, lead] - 1).dropna()
        r_e = (c.loc[e, lead] / c.loc[b, lead] - 1).dropna()
        days = int((nxt.index <= pk).sum())
        idx_pk = float(ixs[pk] / ixs[b] - 1)
        out.append(dict(y=y, n=n, n_all=int(ok.sum()), form_med=float(form[lead].median()), b=b, pk=pk, e=e, days=days,
                        idx_pk=idx_pk, lead_pk=float(r_pk.median()), lead_down=float((r_pk < 0).mean()),
                        all_pk=float((c.loc[pk] / c.loc[b] - 1)[ok].median()),
                        idx_e=float(ixs[e] / ixs[b] - 1), lead_e=float(r_e.median()),
                        sig=bool(idx_pk > 0 and r_pk.median() < 0), short=days < 20,
                        leaders=lead, form=form[lead], r_pk=r_pk, r_after=(c.loc[e, lead] / c.loc[pk, lead] - 1)))
    return out


def peaks(ix_long: pd.Series | None = None) -> list[pd.Timestamp]:
    """1997 年以來每次跌破 20% 之前的收盤高點(沿用金融海嘯對照海報的定義)。"""
    import make_poster_2008 as M
    return [pd.Timestamp(e["peak"]) for e in M.episodes(M.load() if ix_long is None else ix_long)]


def summarize(m: pd.DataFrame, col: str) -> dict:
    out = {}
    for k, g in (("on", m[m[col]]), ("off", m[~m[col]]), ("all", m)):
        out[k] = dict(n=len(g), f6=g.f6.median(), f12=g.f12.median(), worst=g.worst.median(),
                      f6n=int(g.f6.notna().sum()), f12n=int(g.f12.notna().sum()),
                      f12neg=float((g.f12.dropna() < 0).mean()) if g.f12.notna().any() else np.nan,
                      bad=float((g.worst.dropna() <= -0.20).mean()))
    return out


if __name__ == "__main__":
    c, tv = panels()
    ix = index_close()
    print("個股", c.shape[1], "檔;日線", c.index[0].date(), "~", c.index[-1].date())
    print("\n== 照原話:前一年領漲股,隔年怎樣 ==")
    for r in calendar(c, tv, ix):
        print(f"{r['y']} 領漲 {r['n']}/{r['n_all']} 檔(當年 {r['form_med']:+.0%}) | {r['y'] + 1} 到大盤最高 {r['pk'].date()}(第 {r['days']} 天):"
              f"大盤 {r['idx_pk']:+.1%} 領漲股 {r['lead_pk']:+.1%} 下跌比例 {r['lead_down']:.0%} 全部個股 {r['all_pk']:+.1%}"
              f" | 到 {r['e'].date()}:大盤 {r['idx_e']:+.1%} 領漲股 {r['lead_e']:+.1%} | 訊號 {'亮' if r['sig'] else '—'}{'(太短)' if r['short'] else ''}")
    print("\n== 歷次高點(觀察日=收盤高點) ==")
    for p in peaks():
        r = at(c, tv, ix, p)
        if r is None:
            print(p.date(), "資料不夠")
            continue
        print(f"{r['t'].date()} 前一年 {r['d0'].date()}~{r['d1'].date()} 領漲 {r['n']}/{r['n_all']} 檔(前一年中位數 {r['form_med']:+.0%})"
              f" | 最後半年:大盤 {r['idx']:+.1%} 領漲股中位數 {r['lead_med']:+.1%} 下跌比例 {r['lead_down']:.0%} 全部個股 {r['all_med']:+.1%}")
    m = monthly(c, tv, ix)
    print("\n== 每月底 ==", len(m), "個月", m.t.iloc[0].date(), "~", m.t.iloc[-1].date())
    for col in ("sig", "sig10"):
        print(col, {k: {a: (round(b, 3) if isinstance(b, float) else b) for a, b in v.items()} for k, v in summarize(m, col).items()})
    print(m[m.sig].assign(t=lambda d: d.t.dt.date).round(3).to_string(index=False))
