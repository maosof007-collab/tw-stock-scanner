# -*- coding: utf-8 -*-
"""論點卡每月對答案:只更新數字、對「事前寫下的答案」,不改寫文字。

每檔寫過論點的股票,在自己的資料夾(report_store.stock_dir)放一張 論點卡.json(人寫,機器不改)。
這支每天由 run_daily 呼叫一次(純本機計算、不連網、不推播;沒有新資料時結果不變):
  1. 把最新的月營收/季報數字記進同資料夾的 每月數字.csv(一個資料月一列)
  2. 逐條對 checks → 對答案.json(過/沒過/中間/資料還沒到/待人工)
  3. 有任何一條「沒過」→ rewrite=True,頁面上標「論點要重寫」(重寫由人在對話裡做)

論點卡 checks 的寫法(一條一個 dict):
  {"id": "rev12", "due": "2027-01-10", "what": "12 月營收", "metric": "rev", "period": "2026-12",
   "ok": ">=15", "bad": "<14", "ok_text": "回到 15 億以上", "bad_text": "低於 14 億", "code": "2327"(選填,對別檔)}
  metric:rev 月營收(億)/rev_mom 月增%/rev_yoy 年增%  → period 寫 YYYY-MM
          gm 毛利率%/gm_qoq 毛利率季變動(百分點)/eps 單季 EPS/inv_days 存貨天數 → period 寫 YYYY-MM-DD(季底)
          manual 要人看的(法說說法、報價)→ 不會自動判定
"""
from __future__ import annotations

import csv
import json
import operator
import re
from pathlib import Path

import pandas as pd

import report_store as rs
from twtime import now_tw

DATA = Path(__file__).parent / "data"
OPS = {">=": operator.ge, "<=": operator.le, ">": operator.gt, "<": operator.lt}
STATUS_ORDER = ["沒過", "過", "中間", "資料還沒到", "待人工", "卡片寫錯"]
METRICS = ("rev", "rev_mom", "rev_yoy", "gm", "gm_qoq", "eps", "inv_days")


_CACHE: dict = {}


def _load(p: Path) -> pd.DataFrame:
    """全市場的檔一次排程只讀一次(每條檢查都重讀,卡片一多就拖慢每日排程);檔案更新了會重讀。"""
    key = (str(p), p.stat().st_mtime_ns)
    if key not in _CACHE:
        if len(_CACHE) > 4:
            _CACHE.clear()
        _CACHE[key] = pd.read_csv(p, dtype={"code": str})
    return _CACHE[key]


def _rev(code: str) -> pd.DataFrame:
    r = _load(DATA / "_rev_history.csv")
    r = r[r.code == code].sort_values("ym").reset_index(drop=True)
    r["億"] = r.rev / 1e5
    per = pd.PeriodIndex(r.ym.astype(str), freq="M")
    prev = pd.Series(per.asi8, index=r.index).diff() == 1         # 上一列剛好是上個月才算月增;中間缺月就留空
    r["mom"] = (r.rev.pct_change() * 100).where(prev)             # (缺 11 月時,12 月不可以拿 10 月來比)
    return r


def _fin(code: str) -> pd.DataFrame:
    f = _load(DATA / "bulk_fin" / "fin_q_all.csv.gz")
    f = f[f.code == code].sort_values("季度").reset_index(drop=True)
    f["q"] = f["季度"].astype(str).str[:10]
    f["gm_qoq"] = f["毛利率%"].diff()
    return f


def _inv_days(code: str, q: str, fin: pd.DataFrame) -> float | None:
    """存貨天數=季底存貨÷當季營業成本×91。兩邊資料都到了才算。"""
    p = DATA / "fundamentals" / f"{code}_TaiwanStockBalanceSheet.json"
    row = fin[fin.q == q]
    if not p.exists() or row.empty:
        return None
    j = json.loads(p.read_text(encoding="utf-8"))
    d = j["data"] if isinstance(j, dict) and "data" in j else j
    inv = [x["value"] for x in d if x.get("type") == "Inventories" and x.get("date") == q]
    cogs = float(row["營收(億)"].iloc[0] * (1 - row["毛利率%"].iloc[0] / 100)) * 1e8
    return float(inv[0]) / cogs * 91 if inv and cogs > 0 else None


def metric(code: str, name: str, period: str):
    """回傳 (數值 或 None, 單位)。資料還沒到回 None。"""
    if name not in METRICS:                                 # 打錯字不可以被當成「資料還沒到」一直等下去
        raise KeyError(f"沒有這個指標:{name!r}(可用:{'、'.join(METRICS)})")
    if name in ("rev", "rev_mom", "rev_yoy"):
        r = _rev(code)
        row = r[r.ym.astype(str) == period]
        if row.empty:
            return None, ""
        col, unit = {"rev": ("億", "億"), "rev_mom": ("mom", "%"), "rev_yoy": ("yoy", "%")}[name]
        v = row[col].iloc[0]
        return (None if v != v else float(v)), unit
    f = _fin(code)
    if name == "inv_days":
        return _inv_days(code, period, f), "天"
    row = f[f.q == period]
    if row.empty:
        return None, ""
    col, unit = {"gm": ("毛利率%", "%"), "gm_qoq": ("gm_qoq", "pp"), "eps": ("EPS", "元")}[name]
    v = row[col].iloc[0]
    return (None if v != v else float(v)), unit


def _hit(cond: str | None, v: float) -> bool:
    if not cond:
        return False
    m = re.match(r"\s*(>=|<=|>|<)\s*(-?[\d.]+)\s*$", cond)
    if not m:
        raise ValueError(f"條件看不懂:{cond!r}(要像 '>=15' 或 '<-10')")
    return OPS[m.group(1)](v, float(m.group(2)))


def judge(chk: dict, code: str) -> dict:
    out = {"id": chk["id"], "due": chk.get("due", ""), "what": chk.get("what", ""),
           "ok_text": chk.get("ok_text", ""), "bad_text": chk.get("bad_text", ""), "value": None, "unit": ""}
    if chk.get("metric", "manual") == "manual":
        out["status"] = chk.get("status", "待人工")          # 人看過之後可以直接在卡上寫 status:過/沒過
        out["note"] = chk.get("note", "")
        return out
    v, unit = metric(chk.get("code", code), chk["metric"], chk["period"])
    out["unit"] = unit
    if v is None:
        out["status"] = "資料還沒到"
        return out
    v = round(v, 2)                                         # 先四捨五入再判斷:畫面上的數字和結果才不會對不起來
    out["value"] = v
    out["status"] = "沒過" if _hit(chk.get("bad"), v) else ("過" if _hit(chk.get("ok"), v) else "中間")
    return out


def judge_safe(chk: dict, code: str) -> dict:
    """一條檢查寫錯(指標名打錯、條件看不懂)只標那一條「卡片寫錯」,其他條照對。"""
    try:
        return judge(chk, code)
    except Exception as e:
        return {"id": chk.get("id", "?"), "due": chk.get("due", ""), "what": chk.get("what", ""),
                "ok_text": chk.get("ok_text", ""), "bad_text": chk.get("bad_text", ""), "value": None, "unit": "",
                "status": "卡片寫錯", "note": f"{e!r}"[:200]}


def _num(v, nd: int):
    """沒有數字(NaN/None)記成空白,不寫 nan。"""
    return "" if v is None or v != v else round(float(v), nd)


def snapshot(code: str) -> dict:
    """這檔最新一個資料月的數字(記進 每月數字.csv 用)。"""
    r, f = _rev(code), _fin(code)
    if r.empty:
        raise LookupError(f"{code} 在月營收檔(_rev_history.csv)裡沒有資料")
    lr = r.iloc[-1]
    yr = r[r.ym.astype(str).str[:4] == str(lr.ym)[:4]]
    out = {"資料月": str(lr.ym), "月營收億": _num(lr["億"], 2), "月增%": _num(lr.mom, 1),
           "年增%": _num(lr.yoy, 1), "比今年最高月%": _num((lr.rev / yr.rev.max() - 1) * 100, 1),
           "最新季": "", "毛利率%": "", "毛利率季變動": "", "單季EPS": "", "存貨天數": ""}
    if not f.empty:                                         # 季報還沒進來的股票:月營收照記,季的欄位留空
        lq = f.iloc[-1]
        inv = _inv_days(code, lq.q, f)
        out.update({"最新季": lq.q, "毛利率%": _num(lq["毛利率%"], 2), "毛利率季變動": _num(lq.gm_qoq, 2),
                    "單季EPS": _num(lq.EPS, 2), "存貨天數": (round(inv) if inv is not None else "")})
    out["記錄日"] = f"{now_tw():%Y-%m-%d}"
    return out


def _append_month(folder: Path, snap: dict) -> None:
    p = folder / "每月數字.csv"
    rows = []
    if p.exists():
        with p.open(encoding="utf-8-sig", newline="") as fh:
            rows = list(csv.DictReader(fh))
    key = snap["資料月"]                                     # 一個資料月一列:同一個月裡新的季報進來,就更新那一列
    keep = [x for x in rows if x.get("資料月") != key]
    same = [x for x in rows if x.get("資料月") == key]
    if same and all(str(same[0].get(k, "")) == str(v) for k, v in snap.items() if k != "記錄日"):
        return                                              # 數字沒變就不重寫(不製造每天的 git 變動)
    keep.append({k: str(v) for k, v in snap.items()})
    keep.sort(key=lambda x: x["資料月"])
    with p.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(snap))
        w.writeheader()
        w.writerows(keep)


def run_one(card_path: Path) -> dict:
    card = json.loads(card_path.read_text(encoding="utf-8"))
    code, folder = card["code"], card_path.parent
    snap, snap_err = {"資料月": "", "最新季": ""}, ""
    try:                                                    # 每月數字記不了,不能擋住對答案
        snap = snapshot(code)
        _append_month(folder, snap)
    except Exception as e:
        snap_err = f"{e!r}"[:200]
    res = [judge_safe(c, code) for c in card.get("checks", [])]
    ans_p = folder / "對答案.json"
    old = {}
    if ans_p.exists():
        try:
            old = {x["id"]: x["status"] for x in json.loads(ans_p.read_text(encoding="utf-8")).get("results", [])}
        except (ValueError, KeyError):
            old = {}
    changed = [x["id"] for x in res if x["status"] in ("過", "沒過") and old.get(x["id"]) != x["status"]]
    ans = {"code": code, "name": card.get("name", ""), "data_month": snap["資料月"], "data_quarter": snap["最新季"],
           "results": res, "rewrite": any(x["status"] == "沒過" for x in res), "changed": changed}
    if snap_err:
        ans["snapshot_error"] = snap_err
    body = json.dumps(ans, ensure_ascii=False, indent=1)
    prev = None
    if ans_p.exists():
        try:
            pj = json.loads(ans_p.read_text(encoding="utf-8"))
            pj.pop("checked", None)
            pj["changed"] = changed                          # 只比對內容,不比「這次有沒有新翻牌」
            prev = json.dumps(pj, ensure_ascii=False, indent=1)
        except ValueError:
            prev = None
    if prev != body:                                        # 結果有變才寫檔
        ans["checked"] = f"{now_tw():%Y-%m-%d}"
        ans_p.write_text(json.dumps(ans, ensure_ascii=False, indent=1), encoding="utf-8")
    return ans


def run(log=print) -> list[dict]:
    out = []
    for p in rs.cards():
        try:
            a = run_one(p)
            n = {s: sum(x["status"] == s for x in a["results"]) for s in STATUS_ORDER}
            log(f"  論點卡 {a['code']} {a['name']}:過 {n['過']}、沒過 {n['沒過']}、中間 {n['中間']}、"
                f"資料還沒到 {n['資料還沒到']}、待人工 {n['待人工']}"
                + (f"、卡片寫錯 {n['卡片寫錯']} ← 卡片要修" if n["卡片寫錯"] else "")
                + (f"、每月數字沒記到({a['snapshot_error']})" if a.get("snapshot_error") else "")
                + (" ← 論點要重寫" if a["rewrite"] else "")
                + (f"(這次新對出:{'、'.join(a['changed'])})" if a["changed"] else ""))
            out.append(a)
        except Exception as e:                              # 一張卡壞掉不能擋住其他卡
            log(f"  論點卡 {p.parent.name} 失敗:{e!r}")
    return out


def load_all() -> list[dict]:
    """給頁面用:每張卡 + 它的對答案結果 + 每月數字。只讀檔,不計算。"""
    out = []
    for p in rs.cards():
        try:
            card = json.loads(p.read_text(encoding="utf-8"))
            if not isinstance(card, dict) or not card.get("code"):
                raise ValueError("卡片缺 code 欄位")
            ap, mp = p.parent / "對答案.json", p.parent / "每月數字.csv"
            ans = json.loads(ap.read_text(encoding="utf-8")) if ap.exists() else None
            months = pd.read_csv(mp, dtype=str, encoding="utf-8-sig") if mp.exists() else pd.DataFrame()
            out.append({"card": card, "answers": ans, "months": months, "folder": p.parent})
        except Exception as e:
            out.append({"card": {"code": p.parent.name, "name": "", "thesis": f"讀取失敗:{e!r}", "checks": []},
                        "answers": None, "months": pd.DataFrame(), "folder": p.parent})
    return out


if __name__ == "__main__":
    import sys
    if sys.argv[1:]:
        print("這支不吃參數:直接跑就是對一次答案(只讀本機檔、只寫各個股資料夾裡的 每月數字.csv 和 對答案.json)。")
        sys.exit(2)
    run()
