# -*- coding: utf-8 -*-
"""事件海報:回到高點要多久 — 加權指數每一次跌下來,跌多深、花幾個交易日才再超過原來的高點(2026-11-26)
起因:使用者「跌越多、距離高點的交易日……以後需要花多久超過高點,依照歷史數據畫圖;橫軸交易日、縱軸 %」。
和「熊市走勢對照」(make_poster_bear_paths.py,畫到最低點為止)是一對:那張看跌下去的路,這張看爬回來要多久。
全部用 data/_twii_long.csv + benchmark_TWII.csv 重算(沿用 make_poster_2008 的 load / episodes),不發請求。
手動:python -X utf8 make_poster_recover.py"""
import math

import numpy as np
import pandas as pd

import make_poster_2008 as M
from make_poster_bear_paths import COL, NAME
from poster import bignums, card, checks, row, save_poster, shell_flow
from twtime import now_tw

XT = [(20, "1 個月"), (60, "3 個月"), (125, "半年"), (250, "1 年"), (500, "2 年"), (1250, "5 年"), (2500, "10 年"), (5000, "20 年")]
HALO = 'paint-order="stroke" stroke="#fff" stroke-width="3"'
# 圖上標籤的位置微調:(dx, dy, 對齊)
LAB_A = {"2015": (-9, 0, "end"), "2022": (9, 14, "start"), "2004": (0, -10, "middle"), "2002": (-9, 13, "end"), "1997": (9, 5, "start"),
         "2020": (12, 20, "end"), "2024": (0, 20, "middle"), "1999": (0, -10, "middle"), "2011": (9, -8, "start"), "2000": (-10, 5, "end")}
LAB_B = {"1999": (-6, 15, "end"), "2020": (0, 17, "middle"), "2015": (0, 17, "middle"), "2004": (-7, -6, "end"), "2024": (-7, 14, "end"),
         "2022": (8, 14, "start"), "2011": (8, -5, "start"), "2002": (-8, 14, "end"), "1997": (-8, 14, "end"), "2007": (-8, 14, "end"), "2000": (8, 14, "start")}


def pct(x: float, d: int = 1) -> str:
    return "—" if x is None or pd.isna(x) else f"{x:+.{d}f}%".replace("-", "−")


def yrs(n: int) -> str:
    """交易日換成白話(一年約 250 個交易日)。"""
    return f"{n / 21:.0f} 個月" if n < 230 else f"{n / 250:.1f} 年"


def small_drops(s: pd.Series, big_peaks: set, th: float = 0.10) -> list[dict]:
    """比一年內高點低 10% 以上、但沒有跌到 20% 的修正(同 M.episodes 的算法,門檻換成 th)。"""
    hi = s.rolling(250, min_periods=120).max()
    eps, armed = [], True
    for i in range(len(s)):
        if armed and s.iloc[i] / hi.iloc[i] - 1 <= -th:
            pk = s[:s.index[i]][s[:s.index[i]] >= hi.iloc[i] * 0.99999].index[-1]
            eps.append(dict(peak=pk, pkv=hi.iloc[i], trig=s.index[i], end=s.index[-1]))
            armed = False
        elif not armed and s.iloc[i] >= hi.iloc[i] * 0.99999:
            eps[-1]["end"] = s.index[i]
            armed = True
    out = []
    for e in eps:
        w = s[e["trig"]:e["end"]]
        e["low_d"], e["low"] = w.idxmin(), w.min()
        e["dd"] = (e["low"] / e["pkv"] - 1) * 100
        if e["peak"] not in big_peaks and e["dd"] > -20:
            out.append(e)
    return out


def enrich(s: pd.Series, e: dict, level: float | None = None) -> dict:
    """加上交易日數:i0 高點、il 最低點、ir 第一次收盤超過高點(還沒有=None);level=第一次跌到這個幅度(%)的那一天 ih。"""
    e = dict(e)
    e["i0"], e["il"] = s.index.get_loc(e["peak"]), s.index.get_loc(e["low_d"])
    rec = np.flatnonzero(s.values[e["il"]:] > e["pkv"])
    e["ir"] = int(e["il"] + rec[0]) if len(rec) else None
    e["tot"] = e["ir"] - e["i0"] if e["ir"] is not None else None
    if level is not None:
        hit = np.flatnonzero(s.values[e["i0"]:] <= e["pkv"] * (1 + level / 100))
        e["ih"] = int(e["i0"] + hit[0]) if len(hit) and (e["ir"] is None or e["i0"] + hit[0] < e["ir"]) else None
    return e


def axes(W, H, L, R, T, B, xmin, xmax, ymin, xlabel) -> tuple:
    X = lambda d: L + (math.log10(max(d, xmin)) - math.log10(xmin)) / (math.log10(xmax) - math.log10(xmin)) * (W - L - R)
    Y = lambda v: T + (0 - v) / (0 - ymin) * (H - T - B)
    g = [f'<svg class="ch" viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" font-family="Arial,sans-serif">']
    for v in range(0, ymin - 1, -10):
        g.append(f'<line x1="{L}" x2="{W - R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="{"#7b8794" if v == 0 else "#e4ebf4"}" stroke-width="1"/>'
                 f'<text x="{L - 6}" y="{Y(v) + 4:.1f}" font-size="11" fill="#567" text-anchor="end">{"高點" if v == 0 else f"{v}%"}</text>')
    for d, lab in XT:
        g.append(f'<line x1="{X(d):.1f}" x2="{X(d):.1f}" y1="{T}" y2="{H - B}" stroke="#eef2f7" stroke-width="1"/>'
                 f'<text x="{X(d):.1f}" y="{H - B + 14}" font-size="11.5" font-weight="700" fill="#345" text-anchor="middle">{d:,}</text>'
                 f'<text x="{X(d):.1f}" y="{H - B + 27}" font-size="10.5" fill="#678" text-anchor="middle">{lab}</text>')
    g.append(f'<text x="{W - R}" y="{H - 3}" font-size="11" fill="#567" text-anchor="end">{xlabel}</text>')
    return X, Y, g


def scatter(big: list, small: list, cur: dict, n: int) -> str:
    """主圖:每一次跌多深(縱軸)× 從高點到再度超過高點花了幾個交易日(橫軸,對數刻度)。"""
    W, H, L, R, T, B = 900, 440, 46, 22, 14, 52
    X, Y, g = axes(W, H, L, R, T, B, 12, 6500, -70, "橫軸:從高點到收盤再度超過高點的交易日(對數刻度)")
    # 這一次最後會落在哪一區:至少已經跌這麼深、至少已經過了 n 天
    g.insert(1, f'<rect x="{X(n):.1f}" y="{Y(cur["dd"]):.1f}" width="{W - R - X(n):.1f}" height="{H - B - Y(cur["dd"]):.1f}" fill="{COL["now"]}" opacity=".10"/>')
    g.append(f'<line x1="{X(n):.1f}" x2="{W - R}" y1="{Y(cur["dd"]):.1f}" y2="{Y(cur["dd"]):.1f}" stroke="{COL["now"]}" stroke-width="2.4"/>'
             f'<line x1="{X(n):.1f}" x2="{X(n):.1f}" y1="{Y(cur["dd"]):.1f}" y2="{H - B}" stroke="{COL["now"]}" stroke-width="2.4"/>'
             f'<circle cx="{X(n):.1f}" cy="{Y(cur["dd"]):.1f}" r="5.5" fill="{COL["now"]}" stroke="#fff" stroke-width="2"/>'
             f'<text x="{X(n) + 10:.1f}" y="{H - B - 30:.1f}" font-size="14.5" font-weight="800" fill="#b35f00" {HALO}>這一次會落在橘色這一區</text>'
             f'<text x="{X(n) + 10:.1f}" y="{H - B - 13:.1f}" font-size="12" fill="#456" {HALO}>已經跌到 {pct(cur["dd"])}、已經過了 {n} 個交易日,終點只會更右、更下</text>')
    for e in small:
        g.append(f'<circle cx="{X(e["tot"]):.1f}" cy="{Y(e["dd"]):.1f}" r="3.6" fill="#b9c2ce" stroke="#fff" stroke-width="1.2">'
                 f'<title>{e["peak"].year}/{e["peak"].month} 高點:最深 {e["dd"]:.1f}%,{e["tot"]} 個交易日後超過高點</title></circle>')
    for e in big:
        y = str(e["peak"].year)
        x, yy = X(e["tot"]), Y(e["dd"])
        dx, dy, anc = LAB_A.get(y, (9, 5, "start"))
        tip = f'{NAME[y][0]} {NAME[y][1]}:最深 {e["dd"]:.1f}%,{e["tot"]:,} 個交易日後超過高點'
        g.append(f'<circle cx="{x:.1f}" cy="{yy:.1f}" r="6" fill="#1c2733" stroke="#fff" stroke-width="2"><title>{tip}</title></circle>'
                 f'<text x="{x + dx:.1f}" y="{yy + dy:.1f}" font-size="12.5" font-weight="700" fill="#1c2733" text-anchor="{anc}" {HALO}>{NAME[y][0]}'
                 f'<tspan font-size="11.5" font-weight="400" fill="#456"> {pct(e["dd"])} · {e["tot"]:,} 天</tspan></text>')
    g.append("</svg>")
    lg = ('<div class="lgd"><span><i style="background:#1c2733;width:10px;height:10px;border-radius:50%"></i>跌破 20% 的 11 次(標年份)</span>'
          f'<span><i style="background:#b9c2ce;width:8px;height:8px;border-radius:50%"></i>跌 10~20% 的修正 {len(small)} 次</span>'
          f'<span><i style="background:{COL["now"]}"></i>這一次(還沒結束)</span></div>')
    return lg + "".join(g)


def paths(s: pd.Series, big: list, cur: dict, n: int) -> str:
    """每一次從高點跌下去、再爬回高點的整條路;橫軸交易日(對數刻度),縱軸離高點 %。"""
    W, H, L, R, T, B = 900, 430, 46, 22, 16, 52
    X, Y, g = axes(W, H, L, R, T, B, 5, 6500, -70, "橫軸:高點後第幾個交易日(對數刻度,從第 5 天畫起)")
    labs = []
    for e in big:
        y = str(e["peak"].year)
        k = M.KIND[y]
        seg = (s.iloc[e["i0"]:e["ir"] + 1].values / e["pkv"] - 1) * 100
        pts, lastx = [], -9
        for i in range(5, len(seg)):
            x = X(i)
            if x - lastx >= 0.45 or i == len(seg) - 1:
                pts.append(f"{x:.1f},{Y(min(seg[i], 0)):.1f}")
                lastx = x
        tip = f'{NAME[y][0]} {NAME[y][1]}:第 {e["il"] - e["i0"]} 天最低 {e["dd"]:.1f}%,第 {e["tot"]:,} 天超過高點'
        g.append(f'<polyline points="{" ".join(pts)}" fill="none" stroke="{COL[k]}" stroke-width="{2.1 if k == "x" else 1.3}" stroke-linejoin="round" '
                 f'opacity="{.95 if k == "x" else .6}"><title>{tip}</title></polyline>'
                 f'<circle cx="{X(e["tot"]):.1f}" cy="{Y(0):.1f}" r="4" fill="#fff" stroke="{COL[k]}" stroke-width="2"><title>{tip}</title></circle>')
        labs.append((y, X(e["il"] - e["i0"]), Y(e["dd"]), COL[k], tip))
    seg = (s.iloc[cur["i0"]:].values / cur["pkv"] - 1) * 100
    pts = " ".join(f"{X(i):.1f},{Y(seg[i]):.1f}" for i in range(5, len(seg)))
    g.append(f'<polyline points="{pts}" fill="none" stroke="#fff" stroke-width="7" stroke-linejoin="round" stroke-linecap="round" opacity=".9"/>'
             f'<polyline points="{pts}" fill="none" stroke="{COL["now"]}" stroke-width="3.6" stroke-linejoin="round" stroke-linecap="round"/>'
             f'<circle cx="{X(n):.1f}" cy="{Y(seg[-1]):.1f}" r="5.5" fill="{COL["now"]}" stroke="#fff" stroke-width="2"/>')
    for y, x, yy, c, tip in labs:
        dx, dy, anc = LAB_B.get(y, (8, 14, "start"))
        g.append(f'<circle cx="{x:.1f}" cy="{yy:.1f}" r="3.6" fill="{c}" stroke="#fff" stroke-width="1.6"><title>{tip}</title></circle>'
                 f'<text x="{x + dx:.1f}" y="{yy + dy:.1f}" font-size="12" font-weight="700" fill="#1c2733" text-anchor="{anc}" {HALO}>{NAME[y][0]}</text>')
    g.append(f'<text x="{X(6):.1f}" y="{Y(-44):.1f}" font-size="14.5" font-weight="800" fill="#b35f00" {HALO}>橘線 = 這一次</text>'
             f'<text x="{X(6):.1f}" y="{Y(-44) + 17:.1f}" font-size="12" fill="#456" {HALO}>第 {n} 天 {pct(seg[-1])},最低 {pct(seg.min())}</text>')
    g.append("</svg>")
    lg = (f'<div class="lgd"><span><i style="background:{COL["now"]}"></i>這一次</span>'
          f'<span><i style="background:{COL["x"]}"></i>最後跌四成以上的 4 次</span>'
          f'<span><i style="background:{COL["b"]}"></i>打底的 3 次</span><span><i style="background:{COL["v"]}"></i>V 型的 4 次</span>'
          '<span>○ = 收盤超過原來高點的那一天;年份標在最低點</span></div>')
    return lg + "".join(g)


def main() -> str:
    s = M.load()
    eps = M.episodes(s)
    lastd, last = s.index[-1], s.iloc[-1]
    md = lambda d: f"{d.year}/{d.month}/{d.day}"
    cur = enrich(s, eps[-1])
    n = len(s) - 1 - cur["i0"]
    lvl = cur["dd"]                                           # 這一次目前最深的幅度
    big = [enrich(s, e, lvl) for e in eps[:-1]]
    small = [enrich(s, e) for e in small_drops(s, {e["peak"] for e in eps})]
    small = [e for e in small if e["tot"] is not None]
    if any(e["tot"] is None for e in big):
        raise SystemExit("以前的某一次還沒回到高點,episodes 的結果和預期不同,先檢查資料")
    now_p = (last / cur["pkv"] - 1) * 100
    comp = sorted([e for e in big if e["dd"] <= lvl], key=lambda e: e["tot"])       # 至少跌到這一次目前深度的
    tots = [e["tot"] for e in comp]
    rest = [e["ir"] - e["ih"] for e in comp]                                            # 第一次跌到這個深度那天起,再過幾天超過高點
    med = lambda a: int(np.median(a))

    # ── 表 ──
    tb = ('<table><tr><th>哪一次</th><th>高點</th><th>最深<br>跌到</th><th>高點到<br>最低點</th><th>最低點到<br>超過高點</th>'
          '<th>合計<br><small>交易日</small></th><th>約</th><th>超過高點<br>那一天</th></tr>')
    for e in sorted(big, key=lambda e: e["dd"]):
        y = str(e["peak"].year)
        tb += (f'<tr{" class=yl" if e["dd"] <= lvl else ""}><td><b>{NAME[y][0]}</b> <small>{NAME[y][1]}</small></td>'
               f'<td class="n">{md(e["peak"])}<br><small>{e["pkv"]:,.0f}</small></td><td class="n"><b>{pct(e["dd"])}</b></td>'
               f'<td class="n">{e["il"] - e["i0"]}</td><td class="n">{e["ir"] - e["il"]:,}</td><td class="n"><b>{e["tot"]:,}</b></td>'
               f'<td class="n">{yrs(e["tot"])}</td><td class="n">{md(s.index[e["ir"]])}</td></tr>')
    tb += (f'<tr><td><b>這一次</b> <small>2026</small></td><td class="n">{md(cur["peak"])}<br><small>{cur["pkv"]:,.0f}</small></td>'
           f'<td class="n"><b>{pct(lvl)}</b><br><small>到目前</small></td><td class="n">{cur["il"] - cur["i0"]}<br><small>到目前</small></td>'
           f'<td class="n">?</td><td class="n">已過 {n}</td><td class="n">?</td><td class="n">?</td></tr></table>')
    c_tab = card("每一次:跌多深、花多久才再超過高點(照跌幅排)", tb
                 + f'<div class="note">●收盤價、交易日。黃底 = 最深跌幅不小於這一次目前的 {pct(lvl)}(共 {len(comp)} 次)。'
                   "「超過高點」= 收盤第一次高於那一次的高點收盤。事件名稱憑記憶 ?。</div>", "1997 年 7 月起")

    t_from = (f'<table><tr><th>哪一次</th><th>第幾天<br>跌到 {pct(lvl)}</th><th>那天之後<br>再跌</th><th>那天起再過幾天<br>超過高點</th></tr>'
              + "".join(f'<tr><td><b>{NAME[str(e["peak"].year)][0]}</b></td><td class="n">{e["ih"] - e["i0"]}</td>'
                        f'<td class="n">{"當天就是最低" if e["ih"] == e["il"] else pct((e["low"] / s.iloc[e["ih"]] - 1) * 100)}</td><td class="n"><b>{e["ir"] - e["ih"]:,}</b> <small>{yrs(e["ir"] - e["ih"])}</small></td></tr>'
                        for e in sorted(comp, key=lambda e: e["ir"] - e["ih"])) + "</table>")
    c_now = card("這一次現在的位置", bignums([
        ("高點", f'{cur["pkv"]:,.0f}', f'{cur["peak"].month}/{cur["peak"].day} 收盤'),
        ("現在", f"{last:,.0f}", f"{lastd.month}/{lastd.day} · {pct(now_p)}"),
        ("目前最深", pct(lvl), f'{cur["low_d"].month}/{cur["low_d"].day} 收 {cur["low"]:,.0f}'),
        ("回到高點要漲", pct((cur["pkv"] / last - 1) * 100), f'從最低收盤算是 {pct((cur["pkv"] / cur["low"] - 1) * 100)}'),
    ]) + checks([
        ("wn", f'以前至少跌到 {pct(lvl)} 的有 <b>{len(comp)} 次</b>,從高點算到再超過高點:最快 {tots[0]:,} 個交易日({yrs(tots[0])})、'
               f'最慢 {tots[-1]:,}({yrs(tots[-1])})、中位數 <b>{med(tots):,}({yrs(med(tots))})</b>'),
        ("ok", f'這 {len(comp)} 次裡,{sum(t <= 250 for t in tots)} 次在一年內回到高點、{sum(250 < t <= 750 for t in tots)} 次花 1~3 年、{sum(t > 750 for t in tots)} 次超過 3 年'),
        ("wn", f'換一個算法:從「第一次跌到 {pct(lvl)} 那天」起算(這一次是第 {cur["il"] - cur["i0"]} 天),再過幾個交易日超過高點——'
               f'最快 {min(rest):,}、最慢 {max(rest):,}、中位數 <b>{med(rest):,}({yrs(med(rest))})</b>'),
    ]) + t_from, f"●至 {lastd.month}/{lastd.day} 收盤", extra_cls="grow")

    # ── 跌越深越久 ──
    def bucket(name, es):
        t = sorted(e["tot"] for e in es)
        return (f'<tr><td>{name}</td><td class="n">{len(t)}</td><td class="n">{t[0]:,}</td><td class="n"><b>{med(t):,}</b><br><small>{yrs(med(t))}</small></td>'
                f'<td class="n">{t[-1]:,}<br><small>{yrs(t[-1])}</small></td></tr>') if t else ""
    allp = big + small
    t2 = ('<table><tr><th>最深跌到</th><th>次數</th><th>最快</th><th>中位數</th><th>最慢</th></tr>'
          + bucket("10~20%(修正)", [e for e in allp if -20 < e["dd"] <= -10])
          + bucket("20~30%", [e for e in allp if -30 < e["dd"] <= -20])
          + bucket("30~50%", [e for e in allp if -50 < e["dd"] <= -30])
          + bucket("50% 以上", [e for e in allp if e["dd"] <= -50]) + "</table>")
    d30 = [e for e in big if -30 < e["dd"] <= -20]
    g = lambda y: next(e for e in big if str(e["peak"].year) == y)
    c_deep = card("跌越深,回到高點越久嗎", t2 + checks([
        ("ok", "方向是對的:跌 10~20% 的修正多半幾個月就回去,跌一半以上的兩次花了 7 年和 17 年"),
        ("wn", f'但同樣跌 20~30% 的 {len(d30)} 次,最快 {min(e["tot"] for e in d30)} 個交易日、最慢 {max(e["tot"] for e in d30)},差了 '
               f'{max(e["tot"] for e in d30) / min(e["tot"] for e in d30):.0f} 倍。<b>跌幅相近,花的時間可以差很多</b>'),
        ("wn", f'差別在跌完之後:V 型({g("2020")["peak"].year}、{NAME["2024"][0]})低點後 {g("2020")["ir"] - g("2020")["il"]}~{g("2024")["ir"] - g("2024")["il"]} 個交易日就回到高點;'
               f'2011、2015 低點後又磨了 {g("2011")["ir"] - g("2011")["il"]}、{g("2015")["ir"] - g("2015")["il"]} 個交易日'),
    ]) + '<div class="note">單位:從高點到收盤再超過高點的交易日。</div>', "●由指數算出", extra_cls="grow")

    # ── 要漲多少才回得去 ──
    deep2 = sorted(e["dd"] for e in big)[:2]                   # 歷史上最深的兩次
    lv = [-20, lvl, -40, -50, deep2[1], deep2[0]]
    t3 = '<table><tr><th>從高點跌</th><th>加權指數</th><th>要漲多少<br>才回到高點</th><th>歷史上</th></tr>'
    for v in lv:
        who = "這一次目前最深" if v == lvl else next((f"{NAME[str(e['peak'].year)][0]} 那一次" for e in big if e["dd"] == v), "")
        t3 += (f'<tr><td class="n">{pct(v)}</td><td class="n">{cur["pkv"] * (1 + v / 100):,.0f}</td>'
               f'<td class="n"><span class="rd">{pct((1 / (1 + v / 100) - 1) * 100)}</span></td><td><small>{who}</small></td></tr>')
    t3 += "</table>"
    c_math = card("跌越多,要漲回去的幅度放大得越快", t3
                  + '<div class="note">純算術:跌 50% 要漲 100% 才回得去。「加權指數」欄是把跌幅套到這一次的高點換算的位置,不是預測。</div>')

    c_lim = card("讀這張圖要注意", checks([
        ("wn", "跌破 20% 的樣本只有 11 次(1997 年 7 月起)。1990 年 12,682 → 2,485 那一次不在資料裡;那個高點到 2020 年才被超過 ?"),
        ("wn", "2002、2004、2008、2011、2015 這幾次的「高點」都低於 2000 年的 10,202;它們回到自己的高點時,指數還在 2000 年高點之下"),
        ("wn", "加權指數不含股息。把股息算進去的報酬指數會比較早回到高點,這裡沒有算"),
        ("wn", "橫軸是對數刻度:右邊一格代表的天數比左邊多很多,2001 那一次的 " + f'{g("2000")["tot"]:,} 天是 2020 那一次的 {g("2000")["tot"] / g("2020")["tot"]:.0f} 倍'),
        ("wn", "這一次最後跌多深現在不知道;圖上的橘色區域只是「已經發生的部分」劃出來的範圍。歷史對照,不是預測,也不是買賣建議"),
    ]), extra_cls="risk")

    date = f"{now_tw():%Y%m%d}"
    html = shell_flow(
        title_html="<b>回到高點要多久</b>:跌多深 × 花幾個交易日才再超過高點",
        subtitle=(f'這一次目前最深 {pct(lvl)}。1997 年以來至少跌到這個深度的有 {len(comp)} 次,從高點到再超過高點最快 {tots[0]:,} 個交易日、'
                  f'最慢 {tots[-1]:,}、中位數 {med(tots):,}(約 {yrs(med(tots))})。跌越深大致越久,但跌幅相近的幾次,時間可以差好幾倍'),
        brand="熊市對照",
        blocks=[("wide", card("跌多深 × 多久回到高點:每一點是一次下跌", scatter(big, small, cur, n)
                              + '<div class="note">縱軸:那一次最深跌到離高點多少 %。越往右下 = 跌越深、花越久。灰點是沒跌到 20% 的修正。</div>', "●加權指數收盤價")),
                ("wide", card("整條路:從高點跌下去,再爬回高點", paths(s, big, cur, n)
                              + '<div class="note">每條線從高點(0%)畫到收盤再超過高點為止。只畫到最低點的版本在「熊市走勢對照」那張海報。</div>', "●收盤價")),
                ("wide", row([c_tab, c_now], "21")),
                c_deep, c_math, c_lim],
        footer=(f"{date[:4]}/{date[4:6]}/{date[6:]} · 加權指數(yfinance ^TWII 長歷史+系統 benchmark,到 {lastd.month}/{lastd.day} 收盤);"
                "●=由收盤價算出 ?=憑記憶 · 歷史對照,非預測、非投資建議"),
        kind="event")
    print("day", n, "now", round(now_p, 1), "deepest", round(lvl, 1), "| 至少跌到這個深度的", len(comp), "次:", tots, "中位數", med(tots), "| 從跌到那天起:", sorted(rest))
    for e in sorted(big, key=lambda e: e["dd"]):
        print(e["peak"].date(), round(e["dd"], 1), "到低點", e["il"] - e["i0"], "低點到高點", e["ir"] - e["il"], "合計", e["tot"], s.index[e["ir"]].date())
    print("10~20% 的修正", len(small), "次:", sorted(e["tot"] for e in small))
    return str(save_poster("回到高點要多久", date, html))


if __name__ == "__main__":
    print("saved:", main())
