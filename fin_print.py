# -*- coding: utf-8 -*-
"""
fin_print.py — 財報指紋:從三張表讀出「這是什麼樣的生意」
=================================================================
起因(2026-11-30):博音 EP253,Vincent 拿一份遮掉名字的財報,用毛利率、推銷/管理/研發費用率、應收/存貨/應付、
使用權資產、營業現金流對淨利,一路排除到「不接受加盟的零售業」。把那套讀法做成 /個股 總覽的一張卡。

資料(只有排程/手動會抓;頁面只讀 TABLE):
  FinMind 資產負債表、現金流量表 → data/fundamentals/<代號>_TaiwanStock*.json(和財務九宮格共用,不進 git)
  損益表不另外抓:FinMind 快取有到最新一季就用,否則用全市場季報檔(bulk_fin/fin_q_all)的營收和三率還原
  公開資訊觀測站 個別公司綜合損益表(新版 API,一檔一季一個請求)→ 推銷/管理/研發費用 → SPLIT(進 git)
  算好的一檔一列 → TABLE(進 git,雲端也讀得到)
算法(q0 = 三張表都有的最新一季;「近四季」= 到 q0 為止的四季合計):
  毛利率/費用率/營益率  近四季合計相除
  收現天數 = (應收帳款+應收票據+關係人應收)÷近四季營收×365;存貨天數 = 存貨÷近四季營業成本×365
  付現天數 = (應付帳款+關係人應付)÷近四季營業成本×365;現金循環 = 收現+存貨−付現(負的=先收錢後付錢)
  資產週轉 = 近四季營收÷總資產(q0 和一年前平均);使用權資產、不動產廠房設備各占總資產幾 %
  現金流量表是年內累計:近四季 = 今年累計 + 去年全年 − 去年同期累計
  投入資本報酬率(估) = 近四季營業利益×(1−稅率)÷(權益+借款+公司債+使用權資產)。
      FinMind 沒有租賃負債這一項,用使用權資產代替;稅率 = 近四季所得稅÷稅前淨利,夾在 0~40%,算不出來用 20%
  擴張 = 近四季對前四季:營收、營業費用、營業利益各成長多少;每多 100 元營收多花幾元費用(營收成長不到 3% 不算)
  推銷/管理/研發費用率用「今年累計」對「去年同期累計」(觀測站一份報表就有這兩欄)
不算:金融保險業(報表格式不同)、季報不到 4 季、三張表缺任何一張。
排程補資料看的是「這一檔最新一季(全市場季報檔)本機有沒有」,不看檔案時間;同一檔一天只試一次。

用法(不帶參數只印這段說明):
  python -X utf8 fin_print.py fill 60      補 60 檔(追蹤股優先,其餘照營收大小);遇到限流就停
  python -X utf8 fin_print.py one 5904     只抓這一檔並印出來
  python -X utf8 fin_print.py show 5904    只讀 TABLE 印出來
  python -X utf8 fin_print.py build        用本機已有的三表重算整張 TABLE(不發請求)
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests

from twtime import now_tw

ROOT = Path(__file__).parent
DATA = ROOT / "data"
FUND = DATA / "fundamentals"
BULK = DATA / "bulk_fin"
SPLIT = BULK / "opex_split.csv.gz"
TABLE = BULK / "fin_print.csv.gz"
STATE = FUND / "_fin_print_state.json"
FM_URL = "https://api.finmindtrade.com/api/v4/data"
MOPS_URL = "https://mops.twse.com.tw/mops/api/t164sb04"
DS = {"is": "TaiwanStockFinancialStatements", "bs": "TaiwanStockBalanceSheet", "cf": "TaiwanStockCashFlowsStatement"}
START = {"bs": "2021-01-01", "cf": "2021-01-01"}     # 損益表不抓:本機快取或全市場季報檔就有,也免得把別的功能要的長歷史蓋掉
HDR = {"User-Agent": "Mozilla/5.0"}
PAUSE_FM, PAUSE_MOPS = 0.7, 2.5
SPLIT_COLS = ["code", "q", "rev", "cost", "sell", "admin", "rd", "opex", "oi", "p_rev", "p_cost", "p_sell", "p_admin", "p_rd", "p_opex", "p_oi"]


class Limit(Exception):
    """來源限流或擋下:這一輪不要再打。"""


def _verify():
    try:
        import ssl_trust
        return str(ssl_trust.build())
    except Exception:
        return True


def _atomic(path: Path, write) -> None:
    """G: 碟偶發寫入錯誤:先寫暫存檔再換名,失敗不毀原檔。"""
    tmp = path.with_name(path.name + ".tmp")
    write(tmp)
    os.replace(tmp, path)


# ══════════════════════════════════════════════════════════════ 讀本機
def _rows(code: str, tag: str) -> list[dict]:
    for p in (FUND / f"{code}_{DS[tag]}.json", DATA / "fin_cache" / f"{code}_{DS[tag]}.json"):
        if p.exists():
            try:
                got = json.loads(p.read_text(encoding="utf-8"))
                if got:
                    return got
            except Exception:
                continue
    return []


def _pivot(code: str, tag: str) -> pd.DataFrame:
    rows = _rows(code, tag)
    if not rows:
        return pd.DataFrame()
    d = pd.DataFrame(rows)
    d = d[~d["type"].astype(str).str.endswith("_per")]
    return d.pivot_table(index="date", columns="type", values="value", aggfunc="first").sort_index()


def _inc(code: str) -> pd.DataFrame:
    """單季損益。FinMind 快取有到全市場季報檔的最新一季就用它(有所得稅、稅前淨利);否則用全市場季報檔的營收和三率還原金額。"""
    inc = _pivot(code, "is")
    try:
        from fundamentals import bulk_q_all
        b = bulk_q_all()
        b = b[b["code"] == code].sort_values("季度")
    except Exception:
        b = pd.DataFrame()
    if b.empty or (len(inc) and inc.index.max() >= b["季度"].max() and "Revenue" in inc):
        return inc
    rev = b["營收(億)"].astype(float) * 1e8
    out = pd.DataFrame({"Revenue": rev, "GrossProfit": rev * b["毛利率%"] / 100, "OperatingIncome": rev * b["營益率%"] / 100,
                        "IncomeAfterTaxes": rev * b["淨利率%"] / 100})
    out["OperatingExpenses"] = out["GrossProfit"] - out["OperatingIncome"]
    out.index = b["季度"].astype(str).str[:10].values
    return out.dropna(subset=["Revenue"]).dropna(axis=1, how="all")


def _latest(code: str, tag: str) -> str:
    rows = _rows(code, tag)
    return max((str(r.get("date", "")) for r in rows), default="")


def split_all() -> pd.DataFrame:
    if not SPLIT.exists():
        return pd.DataFrame(columns=SPLIT_COLS)
    return pd.read_csv(SPLIT, dtype={"code": str, "q": str})


def table() -> pd.DataFrame:
    if not TABLE.exists():
        return pd.DataFrame()
    return pd.read_csv(TABLE, dtype={"code": str, "q": str, "split_q": str, "na": str})


def row(code: str) -> dict | None:
    t = table()
    if t.empty:
        return None
    r = t[t["code"] == str(code)]
    return None if r.empty else r.iloc[0].to_dict()


def _sectors() -> pd.Series:
    s = pd.read_csv(DATA / "stock_list.csv", dtype=str, encoding="utf-8-sig").drop_duplicates("code")
    return s.set_index("code")["sector"].fillna("")


def peers(code: str, t: pd.DataFrame | None = None) -> dict:
    """同產業(stock_list 的 sector)已經算出來的那幾檔的中位數。不到 5 檔不給。"""
    t = table() if t is None else t
    sec = _sectors()
    s = sec.get(str(code), "")
    if t.empty or not s:
        return {"sector": s, "n": 0}
    g = t[t["code"].map(sec).eq(s) & t["na"].isna()]
    out = {"sector": s, "n": int(len(g))}
    if len(g) >= 5:
        for k in ("gm", "opex_r", "om", "cost_r", "oi_r", "sell_r", "admin_r", "rd_r", "dso", "dio", "dpo", "ccc", "at", "rou_a", "ppe_a", "ocf_ni", "roic"):
            v = g[k].dropna()
            out[k] = float(v.median()) if len(v) >= 5 else np.nan
    return out


# ══════════════════════════════════════════════════════════════ 算
def _f(x) -> float:
    try:
        v = float(x)
        return v if np.isfinite(v) else np.nan
    except Exception:
        return np.nan


def _div(a, b, k: float = 1.0) -> float:
    a, b = _f(a), _f(b)
    return a / b * k if pd.notna(a) and pd.notna(b) and b > 0 else np.nan


def compute(code: str, split: pd.DataFrame | None = None) -> dict | None:
    """一檔的指紋(只讀本機)。三張表不齊回 None;金融或格式不同回 {'na': 原因}。"""
    code = str(code)
    inc, bal, cf = _inc(code), _pivot(code, "bs"), _pivot(code, "cf")
    if inc.empty or bal.empty or cf.empty:
        return None
    common = sorted(set(inc.index) & set(bal.index) & set(cf.index))
    if not common:
        return None
    q0 = common[-1]
    out: dict = {"code": code, "q": q0, "na": np.nan}
    if "Revenue" not in inc or "GrossProfit" not in inc or "OperatingIncome" not in inc:
        out["na"] = "報表沒有營業毛利這一項(金融或特殊行業),這套讀法不適用"
        return out
    qs = list(inc.index)
    i0 = qs.index(q0)
    if i0 < 3:
        out["na"] = "季報不到 4 季"
        return out

    def ttm(col: str, back: int = 0) -> float:
        if col not in inc:
            return np.nan
        a = i0 - 3 - back
        if a < 0:
            return np.nan
        return _f(inc[col].iloc[a:a + 4].sum(min_count=4))

    rev, gp, oi = ttm("Revenue"), ttm("GrossProfit"), ttm("OperatingIncome")
    opex = ttm("OperatingExpenses") if "OperatingExpenses" in inc else gp - oi
    if pd.isna(opex):
        opex = gp - oi
    ni, tax, pre = ttm("IncomeAfterTaxes"), ttm("TAX"), ttm("PreTaxIncome")
    cogs = rev - gp
    if pd.isna(rev) or rev <= 0:
        out["na"] = "近四季營收是 0 或缺資料"
        return out
    if pd.isna(gp) or pd.isna(oi):
        out["na"] = "近四季的營業毛利或營業利益缺資料(報表格式和一般行業不同)"
        return out

    def b(col: str, date: str = q0) -> float:
        return _f(bal.at[date, col]) if (col in bal and date in bal.index) else np.nan

    def bsum(cols: list, date: str = q0) -> float:
        v = [b(c, date) for c in cols]
        v = [x for x in v if pd.notna(x)]
        return float(sum(v)) if v else np.nan

    ly = f"{int(q0[:4]) - 1}{q0[4:]}"                      # 一年前同一季
    ar = bsum(["AccountsReceivableNet", "BillsReceivableNet", "AccountsReceivableDuefromRelatedPartiesNet"])
    inv = b("Inventories")
    ap = bsum(["AccountsPayable", "AccountsPayableToRelatedParties"])
    ta, ta_ly = b("TotalAssets"), b("TotalAssets", ly)
    rou, ppe = b("RightOfUseAsset"), b("PropertyPlantAndEquipment")
    debt = bsum(["ShorttermBorrowings", "LongtermBorrowings", "BondsPayable", "LongtermLiabilitiesCurrentPortion"])
    eq = b("Equity")

    def cf_ttm(col: str) -> float:
        if col not in cf:
            return np.nan
        cur = _f(cf[col].get(q0))
        if q0[5:7] == "12":
            return cur
        fy, lyq = _f(cf[col].get(f"{int(q0[:4]) - 1}-12-31")), _f(cf[col].get(ly))
        return cur + fy - lyq if pd.notna(cur) and pd.notna(fy) and pd.notna(lyq) else np.nan

    ocf = cf_ttm("CashFlowsFromOperatingActivities")
    dep = np.nansum([cf_ttm("Depreciation"), cf_ttm("AmortizationExpense")]) if "Depreciation" in cf else np.nan
    capex = abs(cf_ttm("PropertyAndPlantAndEquipment")) if "PropertyAndPlantAndEquipment" in cf else np.nan

    out.update(rev=rev / 1e8, gm=gp / rev * 100, opex_r=opex / rev * 100, om=oi / rev * 100, nm=_f(ni) / rev * 100,
               dso=_div(ar, rev, 365) if pd.notna(ar) else 0.0, dio=(_div(inv, cogs, 365) if pd.notna(inv) else 0.0) if cogs > 0 else np.nan,
               dpo=(_div(ap, cogs, 365) if pd.notna(ap) else 0.0) if cogs > 0 else np.nan,
               at=_div(rev, np.nanmean([ta, ta_ly]) if pd.notna(ta) else np.nan),
               rou_a=_div(rou, ta, 100) if pd.notna(rou) else 0.0, ppe_a=_div(ppe, ta, 100) if pd.notna(ppe) else 0.0,
               ocf=_f(ocf) / 1e8, ni=_f(ni) / 1e8, ocf_ni=_div(ocf, ni) if pd.notna(ocf) and pd.notna(ni) and ni > 0 else np.nan,
               dep_r=_div(dep, rev, 100), capex_r=_div(capex, rev, 100))
    out["ccc"] = out["dso"] + out["dio"] - out["dpo"] if pd.notna(out["dio"]) and pd.notna(out["dpo"]) else np.nan
    t = min(max(_div(tax, pre), 0.0), 0.4) if pd.notna(tax) and pd.notna(pre) and pre > 0 else 0.2
    ic = np.nansum([eq, debt, rou])
    out["roic"] = oi * (1 - t) / ic * 100 if pd.notna(eq) and ic > 0 else np.nan

    # 擴張:近四季對前四季
    rev_p, oi_p = ttm("Revenue", 4), ttm("OperatingIncome", 4)
    opex_p = ttm("OperatingExpenses", 4) if "OperatingExpenses" in inc else np.nan
    if pd.isna(opex_p) and pd.notna(oi_p):
        opex_p = ttm("GrossProfit", 4) - oi_p
    out.update(rev_g=np.nan, opex_g=np.nan, oi_g=np.nan, inc_opex=np.nan, opex_r_p=np.nan, fa_g=np.nan)
    if pd.notna(rev_p) and rev_p > 0:
        out["rev_g"] = (rev / rev_p - 1) * 100
        out["opex_r_p"] = _f(opex_p) / rev_p * 100
        if pd.notna(opex_p) and opex_p > 0:
            out["opex_g"] = (opex / opex_p - 1) * 100
        if pd.notna(oi_p) and oi_p > 0:
            out["oi_g"] = (oi / oi_p - 1) * 100
        if out["rev_g"] >= 3 and pd.notna(opex_p):
            out["inc_opex"] = (opex - opex_p) / (rev - rev_p) * 100
    fa, fa_p = np.nansum([ppe, rou]), np.nansum([b("PropertyPlantAndEquipment", ly), b("RightOfUseAsset", ly)])
    if fa_p > 0:
        out["fa_g"] = (fa / fa_p - 1) * 100

    # 推銷/管理/研發(觀測站:今年累計、去年同期累計)
    sp = split_all() if split is None else split
    s = sp[(sp["code"] == code) & sp["rev"].notna() & (sp["rev"] > 0)].sort_values("q")
    for k in ("sell", "admin", "rd", "cost", "oi"):
        out[f"{k}_r"], out[f"p_{k}_r"] = np.nan, np.nan
    out["split_q"] = np.nan
    if len(s):
        r = s.iloc[-1]
        out["split_q"] = r["q"]
        for k in ("sell", "admin", "rd", "cost", "oi"):
            out[f"{k}_r"] = (0.0 if pd.isna(r[k]) and k in ("sell", "admin", "rd") else _f(r[k])) / r["rev"] * 100
            if pd.notna(r["p_rev"]) and r["p_rev"] > 0:
                out[f"p_{k}_r"] = (0.0 if pd.isna(r[f"p_{k}"]) and k in ("sell", "admin", "rd") else _f(r[f"p_{k}"])) / r["p_rev"] * 100
    return {k: (round(v, 2) if isinstance(v, float) and pd.notna(v) else v) for k, v in out.items()}


def traits(r: dict) -> list[str]:
    """把數字翻成幾句「這是什麼樣的生意」。只描述,不評價好壞。"""
    g = lambda k: _f(r.get(k))
    out = []
    if pd.notna(g("dso")):
        if g("dso") <= 20:
            out.append(f"幾乎收現金(收現 {g('dso'):.0f} 天),多半直接賣給消費者")
        elif g("dso") >= 60:
            out.append(f"客戶賒帳約 {g('dso'):.0f} 天,多半是賣給企業")
    if pd.notna(g("dio")):
        if g("dio") >= 120:
            out.append(f"存貨要放 {g('dio'):.0f} 天才賣掉,要壓很多貨")
        elif g("dio") <= 15:
            out.append("幾乎不壓存貨")
    if pd.notna(g("ccc")) and g("ccc") < 0:
        out.append("先收到錢才付給供應商(現金循環是負的)")
    if pd.notna(g("rou_a")) and g("rou_a") >= 15:
        out.append(f"據點或設備多半用租的(使用權資產占總資產 {g('rou_a'):.0f}%)")
    if pd.notna(g("ppe_a")) and g("ppe_a") >= 40:
        out.append(f"重資產(自有廠房設備占總資產 {g('ppe_a'):.0f}%)")
    if pd.notna(g("rd_r")):
        if g("rd_r") >= 5:
            out.append(f"靠研發(研發費用占營收 {g('rd_r'):.1f}%)")
        elif g("rd_r") < 0.5:
            out.append("幾乎沒有研發費用")
    if pd.notna(g("sell_r")) and g("sell_r") >= 15:
        out.append(f"靠通路和行銷(推銷費用占營收 {g('sell_r'):.1f}%)")
    if pd.notna(g("gm")) and pd.notna(g("at")):
        if g("gm") >= 40 and g("at") >= 1:
            out.append("毛利高、週轉也快,兩個同時成立的不多")
        elif g("gm") < 20 and g("at") >= 1:
            out.append("薄利多銷(毛利低、週轉快)")
        elif g("gm") >= 40 and g("at") < 0.5:
            out.append("毛利高但週轉慢")
    if pd.notna(g("ocf_ni")):
        if g("ocf_ni") >= 1:
            out.append(f"賺的錢有收進來(營業現金流是淨利的 {g('ocf_ni'):.1f} 倍)")
        elif g("ocf_ni") < 0.6:
            out.append(f"帳上獲利比收到的現金多(營業現金流只有淨利的 {g('ocf_ni'):.1f} 倍)")
    return out


def scale_note(r: dict) -> str:
    g = lambda k: _f(r.get(k))
    if pd.isna(g("rev_g")):
        return "季報不到 8 季,看不出擴張時費用怎麼走"
    if g("rev_g") < 3:
        return f"近四季營收比前四季 {g('rev_g'):+.1f}%,沒有明顯成長,看不出擴張時費用怎麼走"
    if pd.isna(g("inc_opex")):
        return f"近四季營收 {g('rev_g'):+.1f}%"
    a, p = g("inc_opex"), g("opex_r_p")
    if a < 0:
        return f"近四季營收 {g('rev_g'):+.1f}%,營業費用反而比前四季少(原本每 100 元營收花 {p:.0f} 元費用)"
    if a < p * 0.7:
        how = "多做的生意費用帶得少"
    elif a <= p * 1.05:
        how = "費用大致跟著營收等比例長"
    else:
        how = "費用長得比營收快"
    return f"近四季營收 {g('rev_g'):+.1f}%,每多 100 元營收多花 {a:.0f} 元營業費用(原本每 100 元花 {p:.0f} 元):{how}"


# ══════════════════════════════════════════════════════════════ 抓(只有排程/手動)
def _fm_get(code: str, tag: str) -> int:
    r = requests.get(FM_URL, params={"dataset": DS[tag], "data_id": code, "start_date": START[tag]}, timeout=40, verify=_VERIFY)
    time.sleep(PAUSE_FM)
    if r.status_code == 402:
        raise Limit("FinMind 限流(HTTP 402)")
    j = r.json()
    if j.get("status") != 200:
        if j.get("status") == 402 or "limit" in str(j.get("msg", "")).lower():
            raise Limit(f"FinMind 限流:{j.get('msg')}")
        return 0
    data = j.get("data", [])
    if data:
        _atomic(FUND / f"{code}_{DS[tag]}.json", lambda p: p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8"))
    return len(data)


def _num(x) -> float:
    try:
        return float(str(x).replace(",", "").strip())
    except ValueError:
        return np.nan


def _split_get(code: str, q: str) -> dict:
    """觀測站個別公司綜合損益表 → 今年累計、去年同期累計的推銷/管理/研發。回應正常但沒有報表 → 回只有 code、q 的空列(下次不再問);回應代碼不是 200 → 丟例外、不存。"""
    y, s = int(q[:4]) - 1911, (int(q[5:7]) + 2) // 3
    r = requests.post(MOPS_URL, json={"companyId": code, "dataType": "2", "year": str(y), "season": str(s), "subsidiaryCompanyId": ""},
                      headers=HDR, timeout=40, verify=_VERIFY)
    time.sleep(PAUSE_MOPS)
    if r.status_code != 200:
        raise Limit(f"觀測站回 HTTP {r.status_code}")
    try:
        j = r.json()
    except ValueError:
        raise Limit("觀測站回的不是資料(可能被擋)")
    out = {k: np.nan for k in SPLIT_COLS}
    out.update(code=code, q=q)
    rows = (j.get("result") or {}).get("reportList") or []
    if j.get("code") != 200:                                  # 暫時性錯誤:不存空列(存了這一季就永遠不再問),讓這一檔明天再試
        raise RuntimeError(f"觀測站回 code {j.get('code')} {str(j.get('message', ''))[:40]}")
    if not rows:
        return out
    key = {"營業收入合計": "rev", "收入合計": "rev", "營業成本合計": "cost", "推銷費用": "sell", "管理費用": "admin", "研究發展費用": "rd",
           "營業費用合計": "opex", "營業利益（損失）": "oi", "營業利益": "oi"}
    for row_ in rows:
        k = key.get(str(row_[0]).replace("　", "").strip())
        if not k or pd.notna(out[k]):
            continue
        v = row_[1::2]
        cur, prev = (v[2], v[3]) if len(v) >= 4 else (v[0], v[1]) if len(v) >= 2 else (np.nan, np.nan)
        out[k], out[f"p_{k}"] = _num(cur), _num(prev)
    return out


def _save_split(new: list[dict]) -> None:
    if not new:
        return
    old, add = split_all(), pd.DataFrame(new)[SPLIT_COLS]
    d = pd.concat([old, add], ignore_index=True) if len(old) else add
    d = d.drop_duplicates(["code", "q"], keep="last").sort_values(["code", "q"])
    _atomic(SPLIT, lambda p: d.to_csv(p, index=False, compression="gzip"))


def _save_table(rows: list[dict], replace_all: bool = False) -> int:
    new = pd.DataFrame(rows)
    old = pd.DataFrame() if replace_all else table()
    d = pd.concat([old, new], ignore_index=True) if len(old) else new
    if d.empty:
        return 0
    d = d.drop_duplicates("code", keep="last").sort_values("code")
    _atomic(TABLE, lambda p: d.to_csv(p, index=False, compression="gzip"))
    return len(d)


def _targets() -> pd.DataFrame:
    """全市場季報檔裡每一檔的最新一季和那一季營收;金融保險業不列。"""
    b = pd.read_csv(BULK / "fin_q_all.csv.gz", dtype={"code": str}).sort_values(["code", "季度"])
    b = b.groupby("code").tail(1)[["code", "季度", "營收(億)"]].rename(columns={"季度": "tq", "營收(億)": "rev"})
    sec = _sectors()
    b = b[b["code"].isin(sec.index) & ~b["code"].map(sec).fillna("").str.contains("金融")]
    return b.set_index("code")


def _order(tg: pd.DataFrame) -> list[str]:
    try:
        from fundamentals import tracked_codes
        first = [c for c in tracked_codes() if c in tg.index]
    except Exception:
        first = []
    rest = [c for c in tg.sort_values("rev", ascending=False).index if c not in set(first)]
    return first + rest


def needs(code: str, tq: str, sp_keys: set) -> dict:
    return {"bs": _latest(code, "bs") < tq, "cf": _latest(code, "cf") < tq, "split": (code, tq) not in sp_keys}


def fill(limit: int = 60, codes: list[str] | None = None, force: bool = False) -> dict:
    """補資料。看的是「這一檔最新一季本機有沒有」;同一檔一天只試一次(force 例外);任何一個來源限流就停那個來源。"""
    global _VERIFY
    _VERIFY = _verify()
    FUND.mkdir(parents=True, exist_ok=True)
    tg = _targets()
    today = f"{now_tw():%Y-%m-%d}"
    try:
        state = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}
    except Exception:
        state = {}
    sp = split_all()
    sp_keys = set(zip(sp["code"], sp["q"]))
    done, new_split, touched = 0, [], []
    stop = {"fm": "", "mops": ""}
    for code in (codes or _order(tg)):
        if code not in tg.index:
            continue
        tq = tg.at[code, "tq"]
        nd = needs(code, tq, sp_keys)
        if not any(nd.values()) or (state.get(code) == today and not force):
            continue
        if done >= limit or (stop["fm"] and stop["mops"]):
            break
        if not (((nd["bs"] or nd["cf"]) and not stop["fm"]) or (nd["split"] and not stop["mops"])):
            continue                                          # 這一檔要的來源這一輪已經被限流:不算試過,下個時段再來
        hit = False
        for tag in ("bs", "cf"):
            if nd[tag] and not stop["fm"]:
                try:
                    _fm_get(code, tag)
                    hit = True
                except Limit as e:
                    stop["fm"] = str(e)
                except Exception as e:
                    print(f"  {code} {tag} 失敗:{repr(e)[:80]}")
        if nd["split"] and not stop["mops"]:
            try:
                new_split.append(_split_get(code, tq))
                hit = True
            except Limit as e:
                stop["mops"] = str(e)
            except Exception as e:
                print(f"  {code} 費用細項失敗:{repr(e)[:80]}")
        if not ((nd["bs"] or nd["cf"]) and stop["fm"]) and not (nd["split"] and stop["mops"]):
            state[code] = today                               # 被限流擋掉(沒問到)的那一檔不記,免得今天後面的時段全部跳過它
        if hit:
            done += 1
            touched.append(code)
        if len(new_split) >= 25:                              # 中途被關掉也不白抓
            _save_split(new_split)
            new_split = []
            _atomic(STATE, lambda p: p.write_text(json.dumps(state), encoding="utf-8"))
    _save_split(new_split)
    _atomic(STATE, lambda p: p.write_text(json.dumps(state), encoding="utf-8"))
    sp = split_all()
    have = set(table()["code"]) if TABLE.exists() else set()
    todo = set(touched) | {c for c in tg.index if c not in have and _latest(c, "bs")}
    rows = [r for r in (compute(c, sp) for c in sorted(todo)) if r]
    n = _save_table(rows) if rows else len(have)
    left = sum(1 for c in tg.index if any(needs(c, tg.at[c, "tq"], set(zip(sp["code"], sp["q"]))).values()))
    return {"fetched": done, "table": n, "left": left, "universe": len(tg), "stop": {k: v for k, v in stop.items() if v}}


def build() -> int:
    """用本機已有的三表重算整張 TABLE(不發請求)。"""
    sp = split_all()
    codes = sorted({p.name.split("_")[0] for p in FUND.glob(f"*_{DS['bs']}.json")})
    sec = _sectors()
    rows = [r for r in (compute(c, sp) for c in codes if "金融" not in sec.get(c, "")) if r]
    return _save_table(rows, replace_all=True)


_VERIFY = True


def _show(code: str) -> None:
    r = row(code)
    if not r:
        print(f"{code}:TABLE 裡沒有這一檔")
        return
    print({k: v for k, v in r.items() if not (isinstance(v, float) and pd.isna(v))})
    if pd.isna(r.get("na")):
        for t in traits(r):
            print(" ・" + t)
        print(" ・" + scale_note(r))
        print("同產業:", peers(code))


if __name__ == "__main__":
    arg = sys.argv[1:]
    if arg[:1] == ["fill"]:
        print("財報指紋補資料:", fill(int(arg[1]) if len(arg) > 1 else 60))
    elif arg[:1] == ["one"] and len(arg) == 2:
        print(fill(1, codes=[arg[1]], force=True))
        _show(arg[1])
    elif arg[:1] == ["show"] and len(arg) == 2:
        _show(arg[1])
    elif arg[:1] == ["build"]:
        print("重算", build(), "檔 →", TABLE)
    else:
        print(__doc__)
