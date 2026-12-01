# -*- coding: utf-8 -*-
"""
disposal_study.py — 處置股研究的資料層:事件表(上市+上櫃,含條款)+ 分點前 15 名
=================================================================
起因(2026-11-28):「我們是不是沒看主力如何玩」「怎麼做出好的期望值」。
10/16 的回測只有上市、只看股價;這裡補上櫃事件、進關條款、分點進出。

資料來源(都是公開頁面,沒有驗證碼):
  注意  證交所 announcement/notice、櫃買 bulletin/attention → data/_attention_days.csv(處置的前一步:
        連續 3 日第一款、連續 5 日/10 日 6 次/30 日 12 次第一~八款;用它重算,98.6% 的處置公告對得上)
  事件  證交所 announcement/punish、櫃買 bulletin/disposal(一年一次請求)
        → data/_disposal_events2.csv  code,name,market,ann,start,end,nth,cond,dt,cum
          nth:初犯 / 累犯(最近 30 個營業日內曾處置)/ 其他;cond:進關條款;dt:是否含當沖標準
  分點  富邦 DJ 區間買賣超前 15 名(同 branch_hist / turnover_radar),最遠約回到 2021-11
        → data/branch_disp/top15.csv  code,start,win,side,rank,br,buy,sell,net,pct
          win:pre20(進關前 20 日)/ h1(處置前半)/ h2(處置後半)/ post5(出關後 5 日)
        → data/branch_disp/done.csv   抓過的區間(空的也記,續抓時跳過)

用法(不帶參數只印這段說明,不會動任何東西):
  python -X utf8 disposal_study.py events            重建事件表
  python -X utf8 disposal_study.py attention [起年] [迄年]   注意股公告(不給年份=2021 到今年)
  python -X utf8 disposal_study.py recent            只補最近 45 天的處置+注意股公告(每日排程走 disposal_watch.py refresh)
  python -X utf8 disposal_study.py branch 上市        抓分點(可中斷續抓;每次查詢間隔 1.2 秒)
  python -X utf8 disposal_study.py branch 上櫃 2026-07-01   只抓這天以後進關的事件
雷點:只抓前 15 名,小分點看不到;富邦 DJ 是券商公開網頁不是資料服務,連續失敗 5 次就自己停。
"""
from __future__ import annotations

import csv
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

from twtime import now_tw

ROOT = Path(__file__).parent
EVENTS = ROOT / "data" / "_disposal_events2.csv"
ATT = ROOT / "data" / "_attention_days.csv"
BDIR = ROOT / "data" / "branch_disp"
TOP15 = BDIR / "top15.csv"
DONE = BDIR / "done.csv"
CA = ROOT / "_ca_bundle.pem"
DJ = "http://fubon-ebrokerdj.fbs.com.tw/z/zc/zco/zco.djhtm"
BRANCH_FROM = "2021-12-01"      # 更早的事件,進關前 20 日已超出富邦 DJ 的保留範圍
SUFFIX = {"上市": "TW", "上櫃": "TWO"}


# ── 事件表 ─────────────────────────────────────────────────────────
def _curl_json(url: str) -> dict:
    r = subprocess.run(["curl", "-s", "--cacert", str(CA), "-A", "Mozilla/5.0", "-w", "\n%{http_code}", url],
                       capture_output=True, timeout=120)
    body, _, code = r.stdout.decode("utf-8", errors="replace").rpartition("\n")
    if code.strip() != "200":
        raise RuntimeError(f"HTTP {code.strip()}:{url}(被擋就停,不繞過)")
    return json.loads(body)


def _roc(s: str) -> list[str]:
    return [f"{int(y) + 1911}-{m}-{d}" for y, m, d in re.findall(r"(\d{2,3})/(\d{2})/(\d{2})", str(s))]


def _nth(s: str) -> str:
    s = str(s)
    if "第一次" in s:
        return "初犯"
    if "第二次" in s or "再次" in s:
        return "累犯"
    return "其他"


def _cond(s: str) -> str:
    s = str(s).replace("三十", "30").replace("十二", "12").replace("十", "10").replace("三", "3").replace("五", "5").replace("六", "6")
    if "30" in s and "12" in s:
        return "30日12次"
    if "10" in s and "6" in s:
        return "10日6次"
    if "連續5" in s:
        return "連續5日"
    if "連續3" in s:
        return "連續3日"
    return "其他"


def _ev_raw(d0: str, d1: str) -> list[tuple]:
    """d0、d1 = YYYYMMDD。回傳兩個市場的原始列。"""
    rows = []
    tw = _curl_json(f"https://www.twse.com.tw/announcement/punish?response=json&startDate={d0}&endDate={d1}")
    for r in tw.get("data", []):
        rows.append(("上市", r[2], r[3], r[1], r[6], r[7], r[5], r[4]))
    time.sleep(2)
    tp = _curl_json("https://www.tpex.org.tw/www/zh-tw/bulletin/disposal?"
                    f"startDate={d0[:4]}%2F{d0[4:6]}%2F{d0[6:]}&endDate={d1[:4]}%2F{d1[4:6]}%2F{d1[6:]}&response=json")
    for r in (tp.get("tables") or [{}])[0].get("data", []):
        rows.append(("上櫃", r[2], str(r[3]).split("(")[0], r[1], r[5], r[7], r[6], r[4]))
    time.sleep(2)
    return rows


def _ev_parse(rows: list[tuple]) -> pd.DataFrame:
    out = []
    for market, code, name, ann, period, measure, cond, cum in rows:
        code = str(code).strip()
        if not re.fullmatch(r"\d{4}", code) or not (ROOT / "data" / f"{code}.{SUFFIX[market]}.csv").exists():
            continue                                    # 權證、可轉債、沒有股價檔的不收
        p, a = _roc(period), _roc(ann)
        if len(p) < 2 or not a:
            continue
        out.append(dict(code=code, name=str(name).strip(), market=market, ann=a[0], start=p[0], end=p[1],
                        nth=_nth(measure), cond=_cond(cond), dt=int("沖銷" in str(cond)), cum=cum))
    cols = ["code", "name", "market", "ann", "start", "end", "nth", "cond", "dt", "cum"]
    return pd.DataFrame(out, columns=cols).drop_duplicates(["code", "start"])


def build_events(y0: int = 2021) -> pd.DataFrame:
    rows = []
    for y in range(y0, now_tw().year + 1):
        rows += _ev_raw(f"{y}0101", f"{y}1231")
        print(y, len(rows))
    df = _ev_parse(rows).sort_values(["start", "code"]).reset_index(drop=True)
    df.to_csv(EVENTS, index=False, encoding="utf-8-sig")
    return df


def events() -> pd.DataFrame:
    return pd.read_csv(EVENTS, dtype=str)


# ── 注意股(處置的前一步)────────────────────────────────────────────
_CN = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10,
       "十一": 11, "十二": 12, "十三": 13, "十四": 14}


def _clauses(s: str) -> list[int]:
    return sorted({_CN[x] for x in re.findall(r"第([一二三四五六七八九十]{1,2})款", str(s)) if x in _CN})


def _att_raw(d0: str, d1: str) -> list[tuple]:
    rows = []
    tw = _curl_json(f"https://www.twse.com.tw/announcement/notice?response=json&startDate={d0}&endDate={d1}")
    for r in tw.get("data", []):
        rows.append(("上市", r[1], r[5], r[4], r[3]))
    time.sleep(2)
    tp = _curl_json("https://www.tpex.org.tw/www/zh-tw/bulletin/attention?"
                    f"startDate={d0[:4]}%2F{d0[4:6]}%2F{d0[6:]}&endDate={d1[:4]}%2F{d1[4:6]}%2F{d1[6:]}&response=json")
    for r in (tp.get("tables") or [{}])[0].get("data", []):
        rows.append(("上櫃", r[1], r[5], r[4], r[3]))
    time.sleep(2)
    return rows


def _att_parse(rows: list[tuple]) -> pd.DataFrame:
    out = {}
    for market, code, d, txt, cnt in rows:
        code = str(code).strip()
        m = re.search(r"(\d{2,3})[./](\d{2})[./](\d{2})", str(d))
        if not re.fullmatch(r"\d{4}", code) or not m or not (ROOT / "data" / f"{code}.{SUFFIX[market]}.csv").exists():
            continue
        k = (code, market, f"{int(m[1]) + 1911}-{m[2]}-{m[3]}")
        cl, c0, dr = out.get(k, (set(), 0, ""))
        try:
            c0 = max(c0, int(cnt))
        except (TypeError, ValueError):
            pass
        if 1 in _clauses(txt):                          # 第一款才有方向:六日累積漲幅或跌幅
            dr = "u" if "漲幅" in str(txt) else "d" if "跌幅" in str(txt) else dr
        out[k] = (cl | set(_clauses(txt)), c0, dr)
    return pd.DataFrame([(c, mk, d, "|".join(map(str, sorted(cl))), n, dr) for (c, mk, d), (cl, n, dr) in out.items()],
                        columns=["code", "market", "date", "cl", "cnt", "dir"])


def build_attention(y0: int = 2021, y1: int | None = None) -> pd.DataFrame:
    """注意股公告:一檔一天一列 → data/_attention_days.csv
    code,market,date,cl(款次,| 分隔),cnt(交易所寫的累計次數),dir(第一款的方向 u 漲/d 跌)
    y0~y1 以外的年份保留原檔內容。"""
    y1 = y1 or now_tw().year
    rows = []
    for y in range(y0, y1 + 1):
        rows += _att_raw(f"{y}0101", f"{y}1231")
        print(y, len(rows))
    df = _att_parse(rows)
    if ATT.exists():
        old = pd.read_csv(ATT, dtype=str).fillna("")
        df = pd.concat([old[~old.date.str[:4].astype(int).between(y0, y1)], df.astype(str)])
    df = df.sort_values(["date", "code"]).reset_index(drop=True)
    df.to_csv(ATT, index=False, encoding="utf-8-sig")
    return df


def update_recent(days: int = 45) -> tuple[int, int]:
    """每日排程用:只抓最近 days 天的處置與注意股公告(共 4 次請求),併進兩個檔;同一筆以新抓的為準,不刪舊列。
    回傳 (處置事件新增筆數, 注意股新增筆數)。"""
    from datetime import timedelta
    b = now_tw().date()
    d0, d1 = f"{b - timedelta(days=days):%Y%m%d}", f"{b:%Y%m%d}"
    ev, at = _ev_parse(_ev_raw(d0, d1)).astype(str), _att_parse(_att_raw(d0, d1)).astype(str)
    old_e, old_a = events(), pd.read_csv(ATT, dtype=str).fillna("")
    new_e = pd.concat([old_e, ev]).drop_duplicates(["code", "start"], keep="last").sort_values(["start", "code"])
    new_a = pd.concat([old_a, at]).drop_duplicates(["code", "market", "date"], keep="last").sort_values(["date", "code"])
    for df, path in ((new_e, EVENTS), (new_a, ATT)):         # 先寫暫存檔再換名:寫到一半出錯不會毀掉多年的歷史檔
        tmp = path.with_name(path.name + ".tmp")
        df.to_csv(tmp, index=False, encoding="utf-8-sig")
        os.replace(tmp, path)
    return len(new_e) - len(old_e), len(new_a) - len(old_a)


def attention() -> pd.DataFrame:
    return pd.read_csv(ATT, dtype={"code": str, "cl": str, "dir": str}).fillna({"cl": "", "dir": ""})


# ── 股價 ───────────────────────────────────────────────────────────
_PX: dict = {}


def prices(code: str, market: str) -> pd.DataFrame:
    k = (code, market)
    if k not in _PX:
        d = pd.read_csv(ROOT / "data" / f"{code}.{SUFFIX[market]}.csv")
        d["Date"] = pd.to_datetime(d["Date"]).dt.strftime("%Y-%m-%d")
        _PX[k] = d.dropna(subset=["Close"]).reset_index(drop=True)
    return _PX[k]


def span(d: pd.DataFrame, start: str, end: str) -> tuple[int, int]:
    """處置首日、末日在股價檔裡的列號。"""
    dates = d["Date"].values
    return int(np.searchsorted(dates, start)), int(np.searchsorted(dates, end, side="right") - 1)


def windows(d: pd.DataFrame, start: str, end: str) -> dict:
    """四段區間的 (起, 迄) 日期;資料還沒走到的段落不回傳。"""
    i0, i1 = span(d, start, end)
    n, dates = len(d), d["Date"].values
    if i0 >= n or i1 < i0 or i0 < 20:
        return {}
    mid = i0 + (i1 - i0) // 2
    w = {"pre20": (i0 - 20, i0 - 1), "h1": (i0, mid)}
    if end <= dates[-1] and mid + 1 <= i1:
        w["h2"] = (mid + 1, i1)
    if i1 + 5 < n and end <= dates[-1]:
        w["post5"] = (i1 + 1, i1 + 5)
    return {k: (dates[a], dates[b]) for k, (a, b) in w.items()}


# ── 分點前 15 名 ───────────────────────────────────────────────────
_SES = None


def _top15(code: str, e: str, f: str) -> list[tuple]:
    import requests
    from bs4 import BeautifulSoup

    import ssl_trust

    def fmt(x):
        y, m, dd = x.split("-")
        return f"{y}-{int(m)}-{int(dd)}"
    global _SES
    if _SES is None:                                    # 重用連線:每次重建 TLS 設定要 1~2 秒
        _SES = requests.Session()
        _SES.verify = str(ssl_trust.build())
        _SES.headers["User-Agent"] = "Mozilla/5.0"
    r = _SES.get(f"{DJ}?a={code}&e={fmt(e)}&f={fmt(f)}", timeout=60)
    if r.status_code != 200:
        raise RuntimeError(f"HTTP {r.status_code}")
    soup = BeautifulSoup(r.content.decode("big5", errors="replace"), "html.parser")
    for s in soup(["script", "style"]):
        s.decompose()
    tabs = soup.find_all("table")
    if not tabs:
        raise RuntimeError("頁面沒有表格")
    out, rk = [], 0
    for tr in max(tabs, key=lambda x: len(x.find_all("tr"))).find_all("tr"):
        c = [td.get_text(strip=True) for td in tr.find_all("td")]
        if len(c) >= 10 and c[0] and "券商" not in c[0]:
            rk += 1
            for side, o in (("buy", 0), ("sell", 5)):
                try:
                    v = [float(x.replace(",", "")) for x in c[o + 1:o + 4]]
                except ValueError:
                    continue
                if c[o]:
                    out.append((side, rk, c[o], v[0], v[1], v[2], c[o + 4].rstrip("%")))
    return out


def fetch_branch(market: str, since: str = BRANCH_FROM, pause: float = 1.2) -> None:
    BDIR.mkdir(exist_ok=True)
    ev = events()
    ev = ev[(ev.market == market) & (ev.start >= max(since, BRANCH_FROM))].sort_values("start", ascending=False)
    done = set()
    if DONE.exists():
        with open(DONE, encoding="utf-8-sig") as fh:
            done = {(r[0], r[1], r[2]) for r in csv.reader(fh)}
    todo = []
    for e in ev.itertuples():
        for w, (a, b) in windows(prices(e.code, e.market), e.start, e.end).items():
            if (e.code, e.start, w) not in done:
                todo.append((e.code, e.start, w, a, b))
    print(f"{market}:{len(ev)} 筆事件,待抓 {len(todo)} 段(已抓 {len(done)})", flush=True)
    new_top = not TOP15.exists()
    fails = 0
    with open(TOP15, "a", newline="", encoding="utf-8-sig") as ft, open(DONE, "a", newline="", encoding="utf-8-sig") as fd:
        wt, wd = csv.writer(ft), csv.writer(fd)
        if new_top:
            wt.writerow(["code", "start", "win", "side", "rank", "br", "buy", "sell", "net", "pct"])
        for k, (code, start, w, a, b) in enumerate(todo, 1):
            try:
                rows = _top15(code, a, b)
                fails = 0
            except Exception as ex:                     # noqa: BLE001
                fails += 1
                print(f"  失敗 {code} {w} {a}~{b}:{ex}", flush=True)
                if fails >= 5:
                    print("連續失敗 5 次,停。", flush=True)
                    return
                time.sleep(10)
                continue
            for r in rows:
                wt.writerow([code, start, w, *r])
            wd.writerow([code, start, w, a, b, len(rows)])
            if k % 50 == 0:
                ft.flush()
                fd.flush()
                print(f"  {k}/{len(todo)}", flush=True)
            time.sleep(pause)
    print("完成", flush=True)


if __name__ == "__main__":
    arg = sys.argv[1:]
    if arg[:1] == ["events"]:
        df = build_events()
        print(len(df), "筆 →", EVENTS)
        print(df.groupby(["market", "nth"]).size().unstack(fill_value=0))
    elif arg[:1] == ["recent"]:
        print("新增(處置, 注意股):", update_recent())
    elif arg[:1] == ["attention"]:
        df = build_attention(*(int(x) for x in arg[1:3]))
        print(len(df), "列 →", ATT)
    elif arg[:1] == ["branch"] and len(arg) in (2, 3) and arg[1] in SUFFIX:
        fetch_branch(arg[1], *(arg[2:3]))
    else:
        print(__doc__)
