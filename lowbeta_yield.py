# -*- coding: utf-8 -*-
"""
lowbeta_yield.py — 低 beta × 現金殖利率 5% 以上:全市場篩一遍
=================================================================
起因(2026-12-01):「幫我找低 beta 股票、配息 5% 股票,可以耐心等待」。
資料:
  beta        本機日線(還原價)對加權指數(data/benchmark_TWII.csv)的日報酬,近 500 個交易日;
              另算「大盤下跌日的 beta」和大盤單日跌 2% 以上那些天的平均漲跌
  除息紀錄    證交所「除權除息計算結果表」、櫃買「除權除息計算結果表」,2021 年起 → data/_exdiv_events.csv
              上市的表只有「權值+息值」合計:純除息那一列就是現金股利;同一天又除權又除息的拆不開,
              先用合計當上限(殖利率會高估),再由 fix_mixed() 逐筆抓證交所明細補上真正的現金股利 → data/_exdiv_detail.csv
  股票分割    本機日線沒有還原分割(例:寶雅 2026-07-22 一拆十,日線那天 −90%)。單日漲跌超出漲跌停很多(< −45% 或 > +80%)
              視為分割/面額變更:之前的股價和現金股利都乘上那天的比例,那天的報酬不算進 beta
  官方殖利率  證交所/櫃買 OpenAPI 的個股本益比、殖利率、股價淨值比(每天一份)→ data/_yield_now.csv(只當對照)
  EPS         data/bulk_fin/fin_q_all.csv.gz 近四季
算法:
  現金殖利率 = 近 12 個月已除息的現金股利合計 ÷ 最新收盤(本機日線最後一筆是實際收盤)
  連續配息   = 2021~今年每一年有沒有除息(現金>0)
  配息率     = 近 12 個月現金股利 ÷ 近四季 EPS;超過 100% 代表配的比賺的多
  高點以來   = 大盤近 250 日最高收盤那天到現在,個股的還原報酬
門檻(screen() 的參數):beta ≤ 0.5(全市場中位數約 0.58)、現金殖利率 ≥ 5%、20 日均成交值 ≥ 0.2 億、日線滿 400 天;處置中、ETF/特別股不列。
低 beta 的陷阱:成交很少的股票常常沒有成交、報酬是 0,beta 會假性偏低,所以有成交值門檻。

用法(不帶參數只印這段說明):
  python -X utf8 lowbeta_yield.py fetch     抓殖利率和除息紀錄(14 個請求),再替通過門檻的股票補「又除權又除息」的明細
  python -X utf8 lowbeta_yield.py screen    只讀本機,印出通過的名單
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests

from twtime import now_tw

ROOT = Path(__file__).parent
D = ROOT / "data"
EV = D / "_exdiv_events.csv"
YL = D / "_yield_now.csv"
DT = D / "_exdiv_detail.csv"
HDR = {"User-Agent": "Mozilla/5.0"}
Y0 = 2021
CRASH = -2.0


def _verify():
    try:
        import ssl_trust
        return str(ssl_trust.build())
    except Exception:
        return True


def _num(x) -> float:
    try:
        return float(str(x).replace(",", "").strip())
    except ValueError:
        return np.nan


def _roc(s: str) -> str:
    s = str(s).replace("年", "/").replace("月", "/").replace("日", "").strip()
    y, m, d = s.split("/")
    return f"{int(y) + 1911}-{int(m):02d}-{int(d):02d}"


def fetch() -> dict:
    v, today = _verify(), now_tw()
    rows = []
    for y in range(Y0, today.year + 1):
        a, b = f"{y}0101", f"{y}1231" if y < today.year else f"{today:%Y%m%d}"
        j = requests.get("https://www.twse.com.tw/rwd/zh/exRight/TWT49U", params={"startDate": a, "endDate": b, "response": "json"},
                         headers=HDR, timeout=60, verify=v)
        if j.status_code != 200:
            raise RuntimeError(f"證交所除權息表 HTTP {j.status_code}(被擋就停,不重試)")
        for r in j.json().get("data", []):
            kind = str(r[6]).strip()
            # 上市的表只有「權值+息值」合計:純除息=現金股利;又除權又除息的拆不開 → 現金先記空值,ub 留合計當上限,明細由 fix_mixed() 補
            rows.append((_roc(r[0]), str(r[1]).strip(), "上市", kind, _num(r[5]) if kind == "息" else (0.0 if kind == "權" else np.nan), _num(r[5])))
        time.sleep(2.5)
        j = requests.get("https://www.tpex.org.tw/www/zh-tw/bulletin/exDailyQ",
                         params={"startDate": f"{y}/01/01", "endDate": f"{b[:4]}/{b[4:6]}/{b[6:]}", "response": "json"}, headers=HDR, timeout=60, verify=v)
        if j.status_code != 200:
            raise RuntimeError(f"櫃買除權息表 HTTP {j.status_code}")
        for r in ((j.json().get("tables") or [{}])[0].get("data") or []):
            kind = str(r[8]).strip().replace("除", "")
            rows.append((_roc(r[0]), str(r[1]).strip(), "上櫃", kind, _num(r[13]), _num(r[7])))
        time.sleep(2.5)
    ev = pd.DataFrame(rows, columns=["date", "code", "market", "kind", "cash", "ub"]).drop_duplicates().sort_values(["code", "date"])
    ev.to_csv(EV, index=False, encoding="utf-8-sig")
    yl = []
    for r in requests.get("https://openapi.twse.com.tw/v1/exchangeReport/BWIBBU_ALL", headers=HDR, timeout=60, verify=v).json():
        yl.append((r["Code"], "上市", _roc(f"{r['Date'][:3]}/{r['Date'][3:5]}/{r['Date'][5:]}"), _num(r["DividendYield"]), _num(r["PEratio"]), _num(r["PBratio"])))
    time.sleep(2)
    for r in requests.get("https://www.tpex.org.tw/openapi/v1/tpex_mainboard_peratio_analysis", headers=HDR, timeout=60, verify=v).json():
        yl.append((r["SecuritiesCompanyCode"], "上櫃", _roc(f"{r['Date'][:3]}/{r['Date'][3:5]}/{r['Date'][5:]}"), _num(r["YieldRatio"]), _num(r["PriceEarningRatio"]),
                   _num(r["PriceBookRatio"])))
    pd.DataFrame(yl, columns=["code", "market", "date", "yld_off", "pe", "pb"]).to_csv(YL, index=False, encoding="utf-8-sig")
    return {"除息列數": len(ev), "年份": f"{Y0}~{today.year}", "殖利率檔數": len(yl)}


def events() -> pd.DataFrame:
    """除息紀錄,補上已抓到的明細。cash 還是空值的列=又除權又除息、明細還沒抓;eff=算殖利率用的值(空值用合計上限頂著)。"""
    ev = pd.read_csv(EV, dtype={"code": str})
    if DT.exists():
        d = pd.read_csv(DT, dtype={"code": str}).drop_duplicates(["date", "code"], keep="last").set_index(["date", "code"])["cash"]
        k = pd.MultiIndex.from_frame(ev[["date", "code"]])
        ev["cash"] = ev["cash"].where(ev["cash"].notna(), pd.Series(d.reindex(k).values, index=ev.index))
    ev["eff"] = ev["cash"].fillna(ev["ub"])
    return ev


def fix_mixed(codes: list[str]) -> int:
    """這幾檔「又除權又除息」的列,查 FinMind 股利政策表(一檔一個請求),用除息交易日對回每股現金股利。限流就停。
    (證交所的逐筆明細 TWT49UDetail 也有,但連續打幾十次會被擋,2026-12-01 試過。)"""
    ev = events()
    todo = ev[ev["code"].isin(codes) & ev["cash"].isna() & (ev["market"] == "上市")]
    v, got = _verify(), []
    for code, g in todo.groupby("code"):
        j = requests.get("https://api.finmindtrade.com/api/v4/data", params={"dataset": "TaiwanStockDividend", "data_id": code, "start_date": f"{Y0 - 2}-01-01"},
                         timeout=40, verify=v)
        time.sleep(0.8)
        if j.status_code != 200 or j.json().get("status") != 200:
            print(f"  FinMind 股利政策 {code} 沒回資料({j.status_code}),停")
            break
        d = pd.DataFrame(j.json().get("data", []))
        if d.empty or "CashExDividendTradingDate" not in d:
            continue
        d["c"] = d[["CashEarningsDistribution", "CashStatutorySurplus"]].astype(float).sum(axis=1)
        m = d.groupby("CashExDividendTradingDate")["c"].sum()
        for r in g.itertuples():
            if r.date in m.index:
                got.append((r.date, code, round(float(m[r.date]), 6)))
    if got:
        new = pd.DataFrame(got, columns=["date", "code", "cash"])
        if DT.exists():
            new = pd.concat([pd.read_csv(DT, dtype={"code": str}), new], ignore_index=True).drop_duplicates(["date", "code"], keep="last")
        new.to_csv(DT, index=False, encoding="utf-8-sig")
    return len(got)


def _bench() -> pd.Series:
    b = pd.read_csv(D / "benchmark_TWII.csv", usecols=["Date", "Close"]).dropna()
    return b.set_index("Date")["Close"].astype(float)


def universe(win: int = 500, min_obs: int = 400) -> pd.DataFrame:
    """全市場一檔一列(只讀本機)。"""
    bm = _bench()
    mr = bm.pct_change() * 100
    last = bm.index[-1]
    pk = bm.iloc[-250:].idxmax()
    sl = pd.read_csv(D / "stock_list.csv", dtype=str, encoding="utf-8-sig").drop_duplicates("code")
    sl = sl[sl["code"].str.fullmatch(r"\d{4}") & ~sl["code"].str.startswith("00") & sl["sector"].fillna("").ne("")]   # ETF、特別股不列
    ev = events()
    yl = pd.read_csv(YL, dtype={"code": str}).set_index("code")
    q = pd.read_csv(D / "bulk_fin" / "fin_q_all.csv.gz", dtype={"code": str}).sort_values(["code", "季度"])
    eps4 = q.groupby("code")["EPS"].apply(lambda s: s.tail(4).sum(min_count=4))
    eps4p = q.groupby("code")["EPS"].apply(lambda s: s.iloc[-8:-4].sum(min_count=4) if len(s) >= 8 else np.nan)
    try:
        import disposal
        dis = set(disposal.current_set())
    except Exception:
        dis = set()
    y12 = f"{pd.Timestamp(last) - pd.DateOffset(years=1):%Y-%m-%d}"
    years = list(range(Y0, int(last[:4]) + 1))
    out = []
    for r in sl.itertuples():
        fs = sorted(D.glob(f"{r.code}.TW*.csv"))
        if not fs:
            continue
        p = pd.read_csv(fs[0], usecols=["Date", "Close", "Volume"]).dropna(subset=["Close"])
        p = p[p.Close > 0]
        if len(p) < min_obs or p.Date.iloc[-1] != last:
            continue
        s = p.set_index("Date")["Close"]
        raw_r = s.pct_change()
        jumps = raw_r[(raw_r < -0.45) | (raw_r > 0.8)]          # 分割/面額變更(漲跌停 10%,這種幅度只可能是沒還原的公司行動)
        split = ""
        if len(jumps):
            f = pd.Series(1.0, index=s.index)
            for d, v in jumps.items():
                f[f.index < d] *= (1 + v)
            s = s * f
            split = ";".join(f"{d} ×{1 + v:.3g}" for d, v in jumps.items())
        sr = s.pct_change() * 100
        sr[jumps.index] = np.nan
        x = pd.DataFrame({"m": mr, "s": sr}).dropna().iloc[-win:]
        if len(x) < min_obs:
            continue
        cov = np.cov(x.s, x.m)
        beta = cov[0, 1] / cov[1, 1]
        dn = x[x.m < 0]
        cd = x[x.m <= CRASH]
        e = ev[ev.code == r.code].copy()
        for d, v in jumps.items():                              # 分割前配的現金股利換算成現在的股數
            e.loc[e.date < d, ["cash", "eff"]] *= (1 + v)
        e12 = e[(e.date > y12) & (e.date <= last)]
        cash12 = float(e12.eff.sum()) if len(e12) else 0.0
        mixed = bool(e.cash.isna().any())                       # 還有沒補明細的列:現金股利是上限,殖利率會高估
        paid = [bool(((e.date.str[:4] == str(y)) & (e.eff > 0)).any()) for y in years]
        streak = 0
        for ok in reversed(paid if paid[-1] else paid[:-1]):      # 今年還沒除息的不算斷
            if not ok:
                break
            streak += 1
        per_year = [round(float(e[(e.date.str[:4] == str(y))].eff.sum()), 2) for y in years]
        prev3 = [v for v in per_year[-4:-1] if v > 0]
        full = per_year[:-1]                                    # 今年可能還沒除完,穩不穩看到去年為止,今年用近 12 個月對去年
        stable = all(v > 0 for v in full) and all(b >= 0.8 * a for a, b in zip(full, full[1:])) and cash12 >= 0.8 * full[-1]
        px = float(s.iloc[-1])
        e4 = eps4.get(r.code, np.nan)
        zero = float((p.Volume.iloc[-250:] == 0).mean() * 100)
        out.append(dict(
            code=r.code, name=r.name, market=r.market, sector=r.sector if isinstance(r.sector, str) else "", px=px,
            beta=beta, beta_dn=np.cov(dn.s, dn.m)[0, 1] / np.cov(dn.s, dn.m)[1, 1] if len(dn) > 50 else np.nan,
            corr=x.corr().iloc[0, 1], vol=x.s.std() * np.sqrt(252), crash_n=len(cd), crash_avg=cd.s.mean() if len(cd) else np.nan,
            crash_mkt=cd.m.mean() if len(cd) else np.nan, since=(px / s[pk] - 1) * 100 if pk in s.index else np.nan,
            mdd=float((s.iloc[-win:] / s.iloc[-win:].cummax() - 1).min() * 100),
            amt=float((p.Close * p.Volume).iloc[-20:].mean() / 1e8), zero=zero,
            cash12=cash12, yld=cash12 / px * 100 if pd.notna(cash12) else np.nan, mixed=mixed, n_pay12=int((e12.eff > 0).sum()),
            streak=streak, years_paid=int(sum(paid)), per_year="/".join(f"{v:g}" for v in per_year),
            eps4=e4, eps_chg=(e4 / eps4p.get(r.code, np.nan) - 1) * 100 if pd.notna(e4) and eps4p.get(r.code, np.nan) > 0 else np.nan, split=split,
            div_stable=bool(stable), special=bool(prev3 and pd.notna(cash12) and cash12 > 1.5 * np.mean(prev3)), paid5=all(v > 0 for v in per_year[:-1]),
            payout=cash12 / e4 * 100 if pd.notna(e4) and e4 > 0 and pd.notna(cash12) else np.nan,
            yld_off=yl.yld_off.get(r.code, np.nan), pe=yl.pe.get(r.code, np.nan), pb=yl.pb.get(r.code, np.nan), disposal=r.code in dis))
    U = pd.DataFrame(out)
    U.attrs.update(last=last, peak=pk, mkt_since=(bm.iloc[-1] / bm[pk] - 1) * 100, years=years, win=win)
    return U


def screen(U: pd.DataFrame | None = None, beta_max: float = 0.5, yld_min: float = 5.0, amt_min: float = 0.2) -> pd.DataFrame:
    U = universe() if U is None else U
    S = U[(U.beta <= beta_max) & (U.yld >= yld_min) & (U.amt >= amt_min) & ~U.disposal].copy()
    # A=過去五年每年都配現金、配息率不超過 100%、近四季 EPS 沒有比前四季少兩成以上、今年不是特別多的一次
    S["tier"] = np.where(S.paid5 & (S.payout <= 100) & ~(S.eps_chg < -20) & ~S.special, "A", "B")
    # 最嚴格那幾檔:A 之外再加 beta ≤ 0.35、五年內股利沒有哪一年比前一年少兩成以上、這波跌幅不到大盤一半
    S["core"] = (S.tier == "A") & (S.beta <= 0.35) & S.div_stable & (S.since > U.attrs["mkt_since"] / 2)
    S.attrs.update(U.attrs)
    return S.sort_values(["tier", "yld"], ascending=[True, False]).reset_index(drop=True)


if __name__ == "__main__":
    arg = sys.argv[1:]
    if arg[:1] == ["fetch"]:
        print(fetch())
        print("補明細", fix_mixed(list(screen().code)), "筆")
    elif arg[:1] == ["screen"]:
        U = universe()
        S = screen(U)
        print(f"資料日 {U.attrs['last']}|母體 {len(U)} 檔|大盤高點 {U.attrs['peak']} 以來 {U.attrs['mkt_since']:+.1f}%|通過 {len(S)} 檔(A {int((S.tier == 'A').sum())}、最嚴格 {int(S.core.sum())})")
        pd.set_option("display.width", 250, "display.max_rows", 200, "display.unicode.east_asian_width", True)
        print(S[["tier", "core", "code", "name", "sector", "px", "beta", "beta_dn", "yld", "yld_off", "cash12", "paid5", "payout", "eps_chg", "special", "since", "crash_avg", "amt", "per_year", "split"]].round(2).to_string(index=False))
    else:
        print(__doc__)
