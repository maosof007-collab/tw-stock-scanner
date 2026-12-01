# -*- coding: utf-8 -*-
"""
disposal_watch.py — 處置雷達:今晚公告誰進關、誰差一次、處置中誰符合規則(排程算好,頁面只讀)
=================================================================
起因(2026-11-29):「那這樣我不就可以抓準備處置的動手,有辦法針對處置做處理嗎」。
回測結論(disposal_study 的事件+分點,2021-12 ~ 2026-11-27,扣來回成本 0.585%)寫在 STATS:
  規則① 第一次處置+漲進關+進關前 20 日前 15 名分點淨買 ≥ 3.3% → 處置首日開盤買、處置最後一天收盤賣
  規則② 再次處置,處置期間第一次收盤跌破首日低點 → 那天收盤買、出關日收盤賣(舊制有效;新制 44 筆平均 -0.14%,還不成立)
  搶在公告前(差一次就處置的隔天開盤買)是負的,所以「差一次」名單只拿來預告和先看分點,不是進場點。
這裡只列出規則的輸出,不是買賣建議。

資料:data/_disposal_events2.csv、data/_attention_days.csv(disposal_study.update_recent 每次補最近 45 天)
      分點=富邦 DJ 區間買賣超前 15 名,查過的區間存 data/branch_disp/watch_cache.json
輸出:data/_disposal_watch.json(頁面 /處置雷達 只讀這個檔)

用法(不帶參數只印這段說明):
  python -X utf8 disposal_watch.py refresh     抓公告+分點 → 重算 → 存檔(daily_task.bat 每個晚間時段跑)
  python -X utf8 disposal_watch.py build       不抓公告,用現有檔重算(分點快取沒有的才會查)
  python -X utf8 disposal_watch.py build 2026-09-10   回頭看那天收盤後的名單(不存檔)
  python -X utf8 disposal_watch.py show        印出現在的名單
注意次數從上一次處置公告日之後重新算:這樣重算 2021-03 以來 2,020 個「達標日」,有 2,018 個當天就公告處置。
雷點:處置公告約 18 點後才出,17:10 那一輪可能還沒有;「達標待公告」就是注意次數已經夠、但還沒抓到公告。
      明天的門檻價是用「六日累積漲跌 32%」估的(實際還要比大盤和類股,25% 也可能中),只當參考。
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import disposal_study as ds
from twtime import now_tw

ROOT = Path(__file__).parent
OUT = ROOT / "data" / "_disposal_watch.json"
BCACHE = ds.BDIR / "watch_cache.json"
NET_TH = 3.3                    # 規則①:進關前 20 日前 15 名分點淨買占成交量(%)
S18 = set(range(1, 9))          # 連續 5 日 / 10 日 6 次 / 30 日 12 次 只算第一~八款

# 回測數字(頁面顯示用;重跑研究後手動更新)。n=筆數、avg/med=平均/中位淨報酬%、win=勝率%、pf=賺賠比
STATS = {
    "asof": "2026-11-27",
    "r1_old": dict(n=173, avg=4.97, med=3.02, win=62, pf=1.56), "r1_new": dict(n=37, avg=4.23, med=2.74, win=59, pf=1.81),
    "r1_else_old": dict(n=367, avg=1.22, med=-0.27, win=48, pf=1.33), "r1_else_new": dict(n=78, avg=0.12, med=1.69, win=53, pf=0.92),
    "r2_old": dict(n=515, avg=5.39, med=4.72, win=64, pf=1.35), "r2_new": dict(n=44, avg=-0.14, med=-4.10, win=39, pf=1.55),
    "near_hit_u": 63, "near_hit_d": 53, "near_n": 2396,
    "near_buy5": dict(n=2178, avg=-1.06, med=-2.36, win=41, pf=1.15),
    "near_fade": dict(n=2178, avg=0.74, med=0.51, win=53, pf=1.28),
    "repro": 98.6,
}


def _cal() -> list[str]:
    d = pd.read_csv(ROOT / "data" / "benchmark_TWII.csv", usecols=["Date"])["Date"]
    return sorted(pd.to_datetime(d).dt.strftime("%Y-%m-%d"))


def _name(code: str) -> str:
    try:
        from symbols import resolve
        return resolve(code)[1] or code
    except Exception:                                   # noqa: BLE001
        return code


class _Branch:
    """進關前 20 日前 15 名分點淨買。查過的區間存檔,連續失敗 5 次就不再查。"""

    def __init__(self, fetch: bool):
        self.fetch, self.fails, self.new, self.failed = fetch, 0, 0, 0
        self.c = json.loads(BCACHE.read_text(encoding="utf-8")) if BCACHE.exists() else {}

    def get(self, code: str, a: str, b: str) -> dict | None:
        k = f"{code}|{a}|{b}"
        if k not in self.c:
            if not self.fetch or self.fails >= 5:
                return None
            import time
            try:
                rows = ds._top15(code, a, b)
                self.fails = 0
            except Exception as ex:                     # noqa: BLE001
                self.fails += 1
                self.failed += 1
                print(f"  分點失敗 {code} {a}~{b}:{ex}", flush=True)
                return None
            buy = sorted(((float(r[6] or 0), r[2]) for r in rows if r[0] == "buy"), reverse=True)
            sell = sorted(((float(r[6] or 0), r[2]) for r in rows if r[0] == "sell"), reverse=True)
            cb, cs = sum(x for x, _ in buy), sum(x for x, _ in sell)
            self.c[k] = dict(net=round(cb - cs, 2), cb=round(cb, 2), cs=round(cs, 2), n=len(rows),
                             top=[[n, p] for p, n in buy[:3]], a=a, b=b)
            self.new += 1
            time.sleep(1.2)
        return self.c[k]

    def save(self) -> None:
        if self.new:
            ds.BDIR.mkdir(exist_ok=True)
            _write(BCACHE, json.dumps(self.c, ensure_ascii=False))


def _write(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def _px(code: str, market: str, D: str, strict: bool = True) -> pd.DataFrame | None:
    """strict=False:最後一筆不是 D(當天沒成交、或檔案慢一天)也回傳,給「不能從名單消失」的處置股用。"""
    try:
        d = ds.prices(code, market)
    except Exception:                                   # noqa: BLE001
        return None
    d = d[d["Date"] <= D].reset_index(drop=True)
    return d if len(d) > 30 and (not strict or d["Date"].iloc[-1] == D) else None


def _pre20(d: pd.DataFrame, before: str) -> tuple[str, str] | None:
    x = d[d["Date"] < before]["Date"].values
    return (x[-20], x[-1]) if len(x) >= 20 else None


def _f(x) -> float | None:
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), 2)


def build(fetch_branch: bool = True, asof: str | None = None) -> dict:
    """asof=回頭看某一天收盤後的名單(只用那天以前的公告與股價,不存檔;核對規則用)。"""
    E, A, cal = ds.events(), ds.attention(), _cal()
    if asof:
        cal = [d for d in cal if d <= asof]
        E, A = E[E.ann <= asof], A[A.date <= asof]
    D, ci = cal[-1], {d: i for i, d in enumerate(cal)}
    nD = len(cal) - 1
    br = _Branch(fetch_branch)
    A = A[A.date.isin(ci)]
    att = {}                                            # code → {日序: (款次集合, 方向)}
    for r in A[A.date >= cal[-80]].itertuples():
        att.setdefault((r.code, r.market), {})[ci[r.date]] = ({int(x) for x in r.cl.split("|") if x}, r.dir)

    def direction(code: str, market: str, ann: str, d: pd.DataFrame) -> str:
        x = att.get((code, market), {}).get(ci.get(ann, -1))
        if x and x[1]:
            return x[1]
        c = d[d["Date"] <= ann]["Close"].values
        return "u" if len(c) > 6 and c[-1] >= c[-6] else "d"

    def base(e, d: pd.DataFrame) -> dict:
        c = d["Close"].values
        return dict(code=e.code, name=e.name, market=e.market, nth=e.nth, cond=e.cond, dt=int(e.dt), ann=e.ann, start=e.start,
                    end=e.end, dir=direction(e.code, e.market, e.ann, d), close=_f(c[-1]), chg=_f((c[-1] / c[-2] - 1) * 100),
                    new=e.start >= "2026-08-10")

    def branch(row: dict, d: pd.DataFrame, before: str) -> None:
        w = _pre20(d, before)
        b = br.get(row["code"], *w) if w else None
        row["net"] = b["net"] if b else None
        row["top"] = b["top"] if b else []
        row["bwin"] = list(w) if w else None
        row["r1"] = bool(b and row.get("nth") == "初犯" and row["dir"] == "u" and b["net"] >= NET_TH)

    soon, active, out, busy = {}, {}, {}, set()         # 一檔一列:處置期間又被處置的,留最新那一筆公告
    for e in E[(E.end >= cal[-12])].sort_values("start").itertuples():
        live = e.ann <= D <= e.end                      # 明天進關或處置中:當天沒有成交資料也不能從名單消失
        d = _px(e.code, e.market, D, strict=not live)
        if d is None:
            continue
        stale = d["Date"].iloc[-1] != D
        if e.ann <= D < e.start:                        # 已公告、下一個交易日進關
            row = base(e, d)
            if stale:
                row["stale"] = True
            if e.nth == "初犯":
                branch(row, d, e.start)
            soon[e.code] = row
            busy.add(e.code)
        elif e.start <= D <= e.end:                     # 處置中
            row = base(e, d)
            g = d[d["Date"] >= e.start].reset_index(drop=True)
            if stale or not len(g):
                row["stale"] = True
            if not len(g):                              # 進關後一筆成交都沒有:拿最後一筆當代替(頁面會標出來)
                g = d.iloc[-1:].reset_index(drop=True)
            row.update(day=len(g), left=int(np.busday_count(D, e.end)), d0o=_f(g["Open"].iloc[0]), d0l=_f(g["Low"].iloc[0]),
                       ret_d0o=_f((g["Close"].iloc[-1] / g["Open"].iloc[0] - 1) * 100))
            if e.nth == "初犯":
                branch(row, d, e.start)
            elif e.nth == "累犯":                        # 規則②:首日之後第一次收盤跌破首日低
                h = g.iloc[1:][g["Close"].iloc[1:] < g["Low"].iloc[0]]
                if len(h):
                    row.update(brk=h["Date"].iloc[0], brk_px=_f(h["Close"].iloc[0]),
                               ret_brk=_f((g["Close"].iloc[-1] / h["Close"].iloc[0] - 1) * 100))
            active[e.code] = row
            busy.add(e.code)
        elif e.end < D and nD - ci.get(e.end, -99) <= 5:  # 出關 5 個交易日內
            row = base(e, d)
            g = d[d["Date"] > e.end]
            pe = d[d["Date"] <= e.end]["Close"].iloc[-1]
            row.update(since=len(g), ret_out=_f((g["Close"].iloc[-1] / pe - 1) * 100))
            out[e.code] = row
    soon, active = list(soon.values()), list(active.values())
    out = [r for c, r in out.items() if c not in busy]

    ended, last_ann = {}, {}                            # code → 最近一次處置結束日(判斷算不算再次處置)、最近一次處置公告日
    for e in E[E.end <= D].itertuples():
        ended[e.code] = max(ended.get(e.code, ""), e.end)
    for e in E[E.ann <= D].itertuples():
        last_ann[e.code] = max(last_ann.get(e.code, -1), ci.get(e.ann, -1))

    near = []
    for (code, market), m in att.items():
        if code in busy:
            continue
        lo = last_ann.get(code, -1)                     # 注意次數從上一次處置公告之後重新算(這樣算,達標當天就公告的比例 2018/2020)
        is1 = lambda j: j > lo and j in m and 1 in m[j][0]         # noqa: E731
        is18 = lambda j: j > lo and j in m and bool(m[j][0] & S18)  # noqa: E731
        r1 = 0
        while is1(nD - r1) and m[nD - r1][1] == m[nD][1]:
            r1 += 1
        r18 = 0
        while is18(nD - r18):
            r18 += 1
        n9, n29 = sum(is18(nD - k) for k in range(9)), sum(is18(nD - k) for k in range(29))
        n10, n30 = n9 + is18(nD - 9), n29 + is18(nD - 29)
        met = [t for ok, t in ((r1 >= 3, "連續 3 日"), (r18 >= 5, "連續 5 日"), (n10 >= 6, "10 日 6 次"), (n30 >= 12, "30 日 12 次")) if ok]
        why = [t for ok, t in ((r1 == 2, "連續 3 日"), (r18 == 4, "連續 5 日"), (n9 >= 5, "10 日 6 次"), (n29 >= 11, "30 日 12 次")) if ok]
        if not met and not why:
            continue
        d = _px(code, market, D)
        if d is None:
            continue
        c = d["Close"].values
        dr = m[nD][1] if nD in m and m[nD][1] else ("u" if c[-1] >= c[-6] else "d")
        e_end = ended.get(code, "")
        rep = bool(e_end) and nD - ci.get(e_end, -99) <= 30
        row = dict(code=code, name=_name(code), market=market, dir=dr, met=bool(met), why=met or why, nth="累犯" if rep else "初犯",
                   close=_f(c[-1]), chg=_f((c[-1] / c[-2] - 1) * 100), g5=_f((c[-1] / c[-6] - 1) * 100),
                   thr=_f(c[-6] * (1.32 if dr == "u" else 0.68)), r1run=r1, n10=int(n9), n30=int(n29))
        row["need"] = _f((row["thr"] / c[-1] - 1) * 100)
        row["reach"] = bool(row["need"] <= 10) if dr == "u" else bool(row["need"] >= -10)
        if not rep and dr == "u" and ("連續 3 日" in row["why"]):
            branch(row, d, "9999-12-31")                 # 還沒公告:先用到今天為止的 20 日
        else:
            row.update(net=None, top=[], r1=False)
        near.append(row)
    br.save()

    key = lambda r: (-(r.get("net") if r.get("net") is not None else -99), r["code"])   # noqa: E731
    res = dict(asof=D, built=f"{now_tw():%Y-%m-%d %H:%M}", stats=STATS, net_th=NET_TH,
               soon=sorted(soon, key=key), active=sorted(active, key=lambda r: (r["end"], r["code"])),
               near=sorted(near, key=lambda r: (not r["met"], key(r))), out=sorted(out, key=lambda r: (r["since"], r["code"])),
               branch_fail=br.failed)
    if not asof:
        _write(OUT, json.dumps(res, ensure_ascii=False))
    return res


def refresh() -> dict:
    """排程入口:補公告 → 重算。公告抓不到(被擋、逾時)就用現有檔重算,不讓名單停在舊日期。"""
    try:
        print("公告新增(處置, 注意股):", ds.update_recent(), flush=True)
    except Exception as ex:                             # noqa: BLE001
        print("公告沒抓到,用現有檔重算:", ex, flush=True)
    return build()


def load() -> dict:
    return json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}


def _show(r: dict) -> None:
    print(f"資料日 {r['asof']}|算於 {r['built']}|明天進關 {len(r['soon'])}|處置中 {len(r['active'])}|差一次 {len(r['near'])}|剛出關 {len(r['out'])}")
    for k, t in (("soon", "明天進關"), ("near", "差一次"), ("active", "處置中"), ("out", "剛出關")):
        print(f"── {t}")
        for x in r[k]:
            print("  ", x["code"], x["name"], x["market"], x["nth"], x["dir"], x.get("cond") or "、".join(x.get("why", [])),
                  "淨買", x.get("net"), "規則①" if x.get("r1") else "", "跌破首日低 " + x["brk"] if x.get("brk") else "",
                  f"到 {x['end']}" if x.get("end") else "")


if __name__ == "__main__":
    arg = sys.argv[1:]
    if arg[:1] == ["refresh"]:
        _show(refresh())
    elif arg[:1] == ["build"]:
        _show(build(asof=arg[1] if len(arg) > 1 else None))
    elif arg[:1] == ["show"]:
        _show(load())
    else:
        print(__doc__)
