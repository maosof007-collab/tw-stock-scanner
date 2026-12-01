"""金融風暴預警燈 —— 股市已經在跌了,怎麼分辨「只是股市跌」還是「金融體系出事」。

七顆燈,全部是公開數據、1997 年以前就有、而且只用「當時已經公布」的值(日資料晚 1 天、週資料晚 6 天、
銀行放款調查晚 40 天、薩姆指標晚 37 天),拿加權指數 1997-07 以來每一次跌破 20% 來對:
  A 公司債利差急升  BAA10Y 比過去 250 個交易日最低高 0.75 點以上
  B 金融情勢轉緊    芝加哥聯準銀行 NFCI >= 0
  C 金融壓力升高    聖路易聯準銀行 STLFSI4 >= 1
  D 恐慌           VIX >= 30
  E 銀行收傘        美國銀行放款調查(對大中型企業緊縮標準的淨比例)>= 20
  F 台幣急貶        美元兌台幣 63 個交易日升幅 >= 5%
  G 失業升溫        薩姆指標 >= 0.5
資料:FRED(聖路易聯準銀行)公開 CSV,存 data/fred/<代號>.csv;Python 連 FRED 會逾時,所以用 curl 抓。
另抓一批美國信用/AI 融資相關 ETF 與個股(yfinance)存 data/fred/_yf_px.csv,只拿來看「這一次」,不進回測。
  python -X utf8 crisis_watch.py fetch   重抓(約 20 秒)
  python -X utf8 crisis_watch.py         印出現在的燈、歷次同一天、每月回測
海報:make_poster_crisis_watch.py
"""
from __future__ import annotations

import os
import subprocess
import sys

import numpy as np
import pandas as pd

import make_poster_2008 as M

BASE = os.path.dirname(os.path.abspath(__file__))
FDIR = os.path.join(BASE, "data", "fred")
CA = os.path.join(BASE, "_ca_bundle.pem")
SERIES = ["BAA10Y", "NFCI", "STLFSI4", "VIXCLS", "DRTSCILM", "DEXTAUS", "SAHMREALTIME",          # 七顆燈
          "BAMLH0A0HYM2", "BAMLC0A0CM", "T10Y3M", "DGS10", "DGS2", "DFF", "SOFR", "IORB", "DTWEXBGS", "UNRATE",  # 只顯示
          "BAMLC0A4CBBB", "BAMLH0A3HYC"]            # BBB 級、CCC 級利差(指數的最低兩層,近三年)
YF = ["SPY", "XLF", "KRE", "HYG", "BKLN", "BIZD", "OWL", "ARES", "APO", "BX", "KKR", "JPM", "ORCL", "CRWV", "NBIS", "SOXX",
      # 2026-11-27 加:AI 融資鏈(付租金的人 → 蓋資料中心的人 → 買貸款的壽險),七顆燈看不到的那一層
      "MSFT", "GOOGL", "AMZN", "META", "NVDA", "AVGO", "APLD", "GLXY", "HUT", "CORZ", "DLR", "MET", "PRU", "LNC", "CRBG"]
# (代號, 名稱, 白話, 來源序列, 門檻文字, 公布落後天數)
RULES = [
    ("A", "公司債利差急升", "企業借錢比政府貴多少;比一年內最低高 0.75 點以上", "BAA10Y", "比一年低點 +0.75", 1),
    ("B", "金融情勢轉緊", "芝加哥聯準銀行編的綜合指數;0 以上=比平常緊", "NFCI", "≥ 0", 6),
    ("C", "金融壓力升高", "聖路易聯準銀行編的壓力指數;1 以上=明顯高於平常", "STLFSI4", "≥ 1", 6),
    ("D", "恐慌", "美股選擇權隱含波動(VIX)", "VIXCLS", "≥ 30", 1),
    ("E", "銀行收傘", "美國銀行對企業放款「變嚴」減「變鬆」的比例(每季調查)", "DRTSCILM", "≥ 20", 40),
    ("F", "台幣急貶", "美元兌台幣三個月升幅;資金外逃的痕跡", "DEXTAUS", "三個月 ≥ +5%", 1),
    ("G", "失業升溫", "薩姆指標:美國失業率三個月平均比一年低點高多少", "SAHMREALTIME", "≥ 0.5", 37),
]
KEYS = [r[0] for r in RULES]
DEEP = {"1997", "2000", "2002", "2007"}     # 最後跌超過 40% 的四次(高點年份)


def fetch() -> None:
    os.makedirs(FDIR, exist_ok=True)
    for sid in SERIES:
        out = os.path.join(FDIR, sid + ".csv")
        tmp = out + ".tmp"
        r = subprocess.run(["curl", "-sS", "-m", "40", "--cacert", CA, "-o", tmp, "-w", "%{http_code}",
                            f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}"], capture_output=True, text=True)
        ok = r.stdout.strip() == "200" and os.path.getsize(tmp) > 500
        if ok:
            os.replace(tmp, out)
        print(sid, "ok" if ok else f"失敗({r.stdout.strip()} {r.stderr.strip()[:80]}),沿用舊檔")
    try:
        import yfinance as yf
        d = yf.download(YF, start="2024-11-01", auto_adjust=True, progress=False, threads=False)["Close"]
        if len(d) > 200:
            d.to_csv(os.path.join(FDIR, "_yf_px.csv"))
            print("yfinance ok", d.index[-1].date())
    except Exception as e:  # 抓不到就沿用舊檔
        print("yfinance 失敗,沿用舊檔:", str(e)[:100])


def fred(sid: str) -> pd.Series:
    d = pd.read_csv(os.path.join(FDIR, sid + ".csv"))
    d.columns = ["d", "v"]
    d["v"] = pd.to_numeric(d.v, errors="coerce")
    d = d.dropna()
    return pd.Series(d.v.values, index=pd.to_datetime(d.d)).sort_index()


def raw_values() -> dict[str, pd.Series]:
    """每顆燈拿來比門檻的那個數(還沒對到台股日期)。"""
    baa, twd = fred("BAA10Y"), fred("DEXTAUS")
    return {"A": baa - baa.rolling(250, min_periods=120).min(), "B": fred("NFCI"), "C": fred("STLFSI4"), "D": fred("VIXCLS"),
            "E": fred("DRTSCILM"), "F": (twd / twd.shift(63) - 1) * 100, "G": fred("SAHMREALTIME")}


TH = {"A": 0.75, "B": 0.0, "C": 1.0, "D": 30.0, "E": 20.0, "F": 5.0, "G": 0.5}


def table(idx: pd.DatetimeIndex) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(數值, 亮不亮) 兩張表,列=台股交易日;每個值都是那天「已經公布」的最新一筆。"""
    raw = raw_values()
    val = {}
    for k, _n, _w, _s, _t, lag in RULES:
        x = raw[k].dropna()
        x = pd.Series(x.values, index=x.index + pd.Timedelta(days=lag))
        val[k] = x[~x.index.duplicated(keep="last")].reindex(idx, method="ffill")
    v = pd.DataFrame(val)
    lit = pd.DataFrame({k: v[k] >= TH[k] for k in KEYS})
    return v, lit


def by_episode(s: pd.Series, v: pd.DataFrame, lit: pd.DataFrame, n: int) -> list[dict]:
    """每一次跌破 20%:高點後第 n 個交易日亮了哪幾顆;高點之後第一次同時亮兩顆是哪天、那時已經跌多少、之後還跌多少。"""
    out = []
    cnt = lit.sum(axis=1)
    for e in M.episodes(s):
        i0 = s.index.get_loc(e["peak"])
        dn = s.index[min(i0 + n, len(s) - 1)]
        cur = e["end"] == s.index[-1] and s.iloc[-1] < e["pkv"]
        w = cnt[e["peak"]:(s.index[-1] if cur else e["low_d"])]
        two = w[w >= 2]
        r = dict(peak=e["peak"], y=str(e["peak"].year), dd=e["dd"], low_d=e["low_d"], dn=dn, cur=cur,
                 on=[k for k in KEYS if lit.loc[dn, k]], vals={k: float(v.loc[dn, k]) for k in KEYS},
                 at_n=(s[dn] / e["pkv"] - 1) * 100, max_cnt=int(w.max()), two=None)
        if len(two):
            d2 = two.index[0]
            r.update(two=d2, two_day=len(s[e["peak"]:d2]) - 1, two_dd=(s[d2] / e["pkv"] - 1) * 100,
                     two_more=(e["low"] / s[d2] - 1) * 100, two_on=[k for k in KEYS if lit.loc[d2, k]])
        out.append(r)
    return out


def monthly(s: pd.Series, lit: pd.DataFrame) -> pd.DataFrame:
    """每個月最後一個交易日:亮幾顆、之後 250 個交易日內大盤收盤最低比那天低多少、250 日後漲跌。"""
    cnt = lit.sum(axis=1)
    rows = []
    for t in s.groupby([s.index.year, s.index.month]).tail(1).index:
        i = s.index.get_loc(t)
        w = s.iloc[i:i + 251]
        if len(w) < 21:
            continue
        rows.append(dict(t=t, n=int(cnt[t]), worst=(w.min() / s.iloc[i] - 1) * 100,
                         f12=(s.iloc[i + 250] / s.iloc[i] - 1) * 100 if i + 250 < len(s) else np.nan,
                         **{k: bool(lit.loc[t, k]) for k in KEYS}))
    return pd.DataFrame(rows)


def summarize(m: pd.DataFrame) -> list[dict]:
    full = m[m.f12.notna()]
    out = []
    for name, g in (("0 顆", full[full.n == 0]), ("1 顆", full[full.n == 1]), ("2 顆", full[full.n == 2]),
                    ("3 顆以上", full[full.n >= 3]), ("全部月份", full)):
        out.append(dict(name=name, n=len(g), worst=g.worst.median(), f12=g.f12.median(),
                        bad=(g.worst <= -20).mean() * 100, up=(g.f12 > 0).mean() * 100))
    return out


def per_light(m: pd.DataFrame) -> list[dict]:
    full = m[m.f12.notna()]
    return [dict(k=k, n=int(full[k].sum()), share=full[k].mean() * 100, worst=full[full[k]].worst.median(),
                 bad=(full[full[k]].worst <= -20).mean() * 100, f12=full[full[k]].f12.median()) for k in KEYS]


def first_lit(lit: pd.DataFrame, a: str, b: str) -> dict:
    """a~b 之間每顆燈第一次亮的日期(沒亮過=None)。"""
    w = lit[a:b]
    return {k: (w.index[w[k]][0] if w[k].any() else None) for k in KEYS}


def px() -> pd.DataFrame:
    return pd.read_csv(os.path.join(FDIR, "_yf_px.csv"), parse_dates=["Date"]).set_index("Date").ffill()


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "fetch":
        fetch()
        sys.exit(0)
    s = M.load()
    v, lit = table(s.index)
    last = s.index[-1]
    eps = M.episodes(s)
    n = len(s[eps[-1]["peak"]:]) - 1
    print("加權", last.date(), f"{s.iloc[-1]:,.0f}", "高點後第", n, "個交易日")
    print("\n== 現在的燈 ==")
    for k, name, _w, sid, th, _lag in RULES:
        print(f"{k} {name:<8} {v.loc[last, k]:>7.2f}  門檻 {th:<14} {'亮' if lit.loc[last, k] else '—'}  ({sid} 最新 {fred(sid).index[-1].date()})")
    print("亮", int(lit.loc[last].sum()), "顆")
    print("\n== 歷次:高點後第", n, "天 ==")
    for r in by_episode(s, v, lit, n):
        t = (f"第一次同時亮兩顆 {r['two'].date()}(第 {r['two_day']} 天,已跌 {r['two_dd']:.1f}%,之後到最低再 {r['two_more']:.1f}%,{''.join(r['two_on'])})"
             if r["two"] is not None else "到最低點前沒有同時亮過兩顆")
        print(f"{r['peak'].date()} 最深 {r['dd']:.1f}% | 第 {n} 天 {r['at_n']:.1f}% 亮 {len(r['on'])} 顆 {''.join(r['on']) or '—'}"
              f" | 期間最多 {r['max_cnt']} 顆 | {t}")
    m = monthly(s, lit)
    print("\n== 每月底 ==", len(m), "個月", m.t.iloc[0].date(), "~", m.t.iloc[-1].date())
    for r in summarize(m):
        print(f"{r['name']:<6} {r['n']:>4} 個月 | 一年內最深 中位數 {r['worst']:.1f}% | 再跌 20% 以上 {r['bad']:.0f}% | 一年後 中位數 {r['f12']:+.1f}%、上漲 {r['up']:.0f}%")
    for r in per_light(m):
        print(f"{r['k']} 亮 {r['n']} 個月({r['share']:.0f}%) | 一年內最深 {r['worst']:.1f}% | 再跌 20% 以上 {r['bad']:.0f}% | 一年後 {r['f12']:+.1f}%")
    print("\n== 2007-10 ~ 2008-11 每顆燈第一次亮 ==")
    for k, d in first_lit(lit, "2007-06-01", "2008-11-20").items():
        print(k, d.date() if d is not None else "沒亮")
