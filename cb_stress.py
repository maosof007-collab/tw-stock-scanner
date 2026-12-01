# -*- coding: utf-8 -*-
"""
cb_stress.py — 可轉債壓力:跌破面額的比例、等權指數的波動,跟歷次大盤低點比
=================================================================
起因(2026-11-28):「可轉債歷史波動觀察,是否追上 2008 金融海嘯?」「有沒有可能出現歷史低點、很好的入場點?」
來源:櫃買中心「轉(交)換公司債買賣斷交易行情表」每日檔
      https://www.tpex.org.tw/storage/bond_zone/tradeinfo/cb/YYYY/YYYYMM/RSta0113.YYYYMMDD-C.csv
      (Big5;每檔可轉債一列「等價」:收市、均價、明日參價…;2007 年的檔還抓得到)
存檔:data/cb_ref.csv.gz — date,code,close,ref
      ref=明日參價(當天沒成交的沿用前一個價),用它才看得到全部掛牌的可轉債;close 只有當天有成交的才有
指標(daily()):
  lt100/lt90/lt80  參考價低於 100/90/80 元的檔數比例(%)。跌破 90 通常是市場開始擔心還不出錢
  ew / idx         每檔參考價日漲跌的等權平均、累積成指數(各段從 100 起算)
  vol20            ew 的 20 日標準差年化(%)。沒成交的檔漲跌是 0,所以這個數字偏低,各期都一樣偏
雷點:漲跌幅限制 2015-06 前是 7%(2008-10 還一度把跌幅砍半),之後 10%,波動不能直接比大小;
      只抓了 2007-07~2009-01、歷次大盤低點前後、2026-07 以後,中間是空的(daily() 的 seg 分段)。

用法(不帶參數只印這段說明):
  python -X utf8 cb_stress.py fetch 10        補最近 10 個日曆天(已有的日期跳過)
  python -X utf8 cb_stress.py ingest <資料夾>  把已經下載好的每日檔併進存檔
"""
from __future__ import annotations

import csv
import io
import re
import subprocess
import sys
import tempfile
import time
from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from twtime import now_tw

ROOT = Path(__file__).parent
STORE = ROOT / "data" / "cb_ref.csv.gz"
CA = ROOT / "_ca_bundle.pem"
URL = "https://www.tpex.org.tw/storage/bond_zone/tradeinfo/cb/{y}/{ym}/RSta0113.{ymd}-C.csv"
# 歷次加權指數收盤最低的那一天(2026 是到目前為止)
LOWS = [("2008", "2008-11-20"), ("2011", "2011-12-19"), ("2015", "2015-08-24"), ("2018", "2019-01-04"),
        ("2020", "2020-03-19"), ("2022", "2022-10-25")]


def parse(raw: bytes) -> list[tuple]:
    out = []

    def num(x: str) -> float:
        try:
            return float(x.strip().replace(",", ""))
        except ValueError:
            return np.nan
    for r in csv.reader(io.StringIO(raw.decode("big5", errors="replace"))):
        if len(r) >= 16 and r[0] == "BODY" and r[3].strip() == "等價" and re.fullmatch(r"\d{5,6}", r[1].strip()):
            out.append((r[1].strip(), num(r[4]), num(r[13])))
    return out


def store() -> pd.DataFrame:
    if not STORE.exists():
        return pd.DataFrame(columns=["date", "code", "close", "ref"])
    return pd.read_csv(STORE, dtype={"date": str, "code": str})


def _merge(new: list[tuple]) -> int:
    if not new:
        return 0
    df, old = pd.DataFrame(new, columns=["date", "code", "close", "ref"]), store()
    if len(old):
        df = pd.concat([old, df])
    df = df.drop_duplicates(["date", "code"], keep="last").sort_values(["date", "code"])
    df.to_csv(STORE, index=False, compression="gzip")
    return len({r[0] for r in new})


def ingest_dir(path: str) -> int:
    new = []
    for f in sorted(Path(path).glob("RSta0113.*-C.csv")):
        d = re.search(r"\.(\d{8})-C", f.name)[1]
        new += [(f"{d[:4]}-{d[4:6]}-{d[6:]}", *r) for r in parse(f.read_bytes())]
    return _merge(new)


def fetch(days: int = 10) -> int:
    have = set(store()["date"])
    new, today = [], now_tw().date()
    with tempfile.TemporaryDirectory() as tmp:          # 暫存放 C:(G: 碟大量寫入會 I/O 錯誤)
        for k in range(days, -1, -1):
            d = today - timedelta(days=k)
            if d.weekday() >= 5 or f"{d:%Y-%m-%d}" in have:
                continue
            p = Path(tmp) / f"{d:%Y%m%d}.csv"
            r = subprocess.run(["curl", "-s", "--cacert", str(CA), "-A", "Mozilla/5.0", "-o", str(p), "-w", "%{http_code}",
                                URL.format(y=f"{d:%Y}", ym=f"{d:%Y%m}", ymd=f"{d:%Y%m%d}")], capture_output=True, timeout=90)
            if r.stdout.decode().strip() == "200" and p.exists() and p.read_bytes()[:5] == b"TITLE":
                new += [(f"{d:%Y-%m-%d}", *x) for x in parse(p.read_bytes())]
            time.sleep(1)
    return _merge(new)


def daily() -> pd.DataFrame:
    """每個交易日一列;相隔超過 20 天沒有資料就另起一段(seg),指數各段從 100 起算。"""
    D = store()
    W = D.pivot_table(index="date", columns="code", values="ref", aggfunc="last")
    T = D.pivot_table(index="date", columns="code", values="close", aggfunc="last").reindex(index=W.index, columns=W.columns)
    seg = (pd.Series(pd.to_datetime(W.index)).diff().dt.days.fillna(0) > 20).cumsum().values
    out = []
    for s in np.unique(seg):
        w, t = W[seg == s], T[seg == s]
        ret = w.pct_change(fill_method=None).where(w.shift(1).notna())
        n = w.notna().sum(1)
        g = pd.DataFrame({"n": n, "traded": t.notna().sum(1), "median": w.median(1),
                          "lt100": (w < 100).sum(1) / n * 100, "lt90": (w < 90).sum(1) / n * 100, "lt80": (w < 80).sum(1) / n * 100,
                          "ew": ret.mean(1).fillna(0)})
        g["idx"] = (1 + g["ew"]).cumprod() * 100
        g["dd"] = (g["idx"] / g["idx"].cummax() - 1) * 100
        g["vol20"] = g["ew"].rolling(20).std() * np.sqrt(252) * 100
        g["seg"] = s
        out.append(g)
    return pd.concat(out)


def episodes(tw: pd.Series, R: pd.DataFrame | None = None) -> list[dict]:
    """歷次大盤低點那天的可轉債,加上這一次到目前最低的那天。tw=加權指數收盤(DatetimeIndex)。"""
    R = daily() if R is None else R
    tw = tw.copy()
    tw.index = pd.to_datetime(tw.index).strftime("%Y-%m-%d")
    tv = tw.pct_change().rolling(20).std() * np.sqrt(252) * 100
    last_seg = R[R.seg == R.seg.max()]
    cur_low = tw[last_seg.index[0]:last_seg.index[-1]].idxmin()
    out = []
    for y, d in LOWS + [(cur_low[:4], cur_low)]:
        if d not in R.index:
            continue
        g = R[R.seg == R.loc[d, "seg"]]
        i = tw.index.get_loc(d)

        def fwd(k: int) -> float:
            return (tw.iloc[i + k] / tw.iloc[i] - 1) * 100 if i + k < len(tw) else np.nan
        out.append(dict(y=y, low=d, tw_dd=(tw.iloc[i] / tw.iloc[max(0, i - 260):i + 1].max() - 1) * 100, n=int(g.loc[d, "n"]),
                        median=g.loc[d, "median"], lt100=g.loc[d, "lt100"], lt90=g.loc[d, "lt90"], lt80=g.loc[d, "lt80"],
                        lt100_max=g["lt100"].max(), lt100_max_d=g["lt100"].idxmax(), lt90_max=g["lt90"].max(),
                        vol_max=g["vol20"].max(), vol_max_d=g["vol20"].idxmax(), tw_vol_max=tv[g.index[0]:g.index[-1]].max(),
                        cb70=(g.loc[d, "idx"] / g.loc[:d, "idx"].iloc[-70:].max() - 1) * 100,
                        f20=fwd(20), f60=fwd(60), f250=fwd(250), cur=(d == cur_low)))
    return out


def first_cross(tw: pd.Series, R: pd.DataFrame, level: float, a: str = "2007-07-01", b: str = "2009-01-31") -> dict:
    """a~b 之間,跌破面額比例第一次超過 level 的那天:大盤位置、到那一段最低點還差多少、之後 250 個交易日。"""
    tw = tw.copy()
    tw.index = pd.to_datetime(tw.index).strftime("%Y-%m-%d")
    g = R[(R.index >= a) & (R.index <= b)]
    d = g.index[g["lt100"] > level][0]
    i = tw.index.get_loc(d)
    lo = tw[a:b].min()
    return dict(d=d, tw=tw.iloc[i], lt90=g.loc[d, "lt90"], more=(lo / tw.iloc[i] - 1) * 100, f250=(tw.iloc[i + 250] / tw.iloc[i] - 1) * 100)


if __name__ == "__main__":
    arg = sys.argv[1:]
    if arg[:1] == ["fetch"]:
        print("新增", fetch(int(arg[1]) if len(arg) > 1 else 10), "天 →", STORE)
    elif arg[:1] == ["ingest"] and len(arg) == 2:
        print("併入", ingest_dir(arg[1]), "天 →", STORE)
    else:
        print(__doc__)
