# -*- coding: utf-8 -*-
"""事件海報:熊市走勢對照 — 這一次和 1997 年以來 11 次跌破 20% 的走勢疊在一起看(2026-11-25)
起因:使用者「熊市確定,那麼可以做圖跟當年比嗎(2008/2022…)」。11/18 的「金融海嘯對照」只有表,這張補圖。
走勢、同一天數的跌幅、之後又跌多少:每次重跑都用 data/_twii_long.csv + benchmark_TWII.csv 重算(沿用 make_poster_2008 的 load / episodes)。
夜盤:執行當下向期交所抓一次,抓不到就不寫。PCE 與事件說明是 11/25 查證後手抄:● 讀過原文或原始數據,? 轉述或記憶。
手動:python -X utf8 make_poster_bear_paths.py"""
import numpy as np
import pandas as pd
import requests

import make_poster_2008 as M
import ssl_trust
from poster import bignums, card, checks, row, save_poster, shell_flow
from twtime import now_tw

# 高點年份 → (圖上的短名, 表裡的事件名 ?)
NAME = {"1997": ("1998", "亞洲金融風暴"), "1999": ("1999", "兩國論"), "2000": ("2001", "科技泡沫"), "2002": ("2002", "空頭第二段"),
        "2004": ("2004", "319、中國降溫"), "2007": ("2008", "金融海嘯"), "2011": ("2011", "歐債"), "2015": ("2015", "全球股災"),
        "2020": ("2020", "疫情"), "2022": ("2022", "升息通膨"), "2024": ("2025", "對等關稅")}
COL = {"v": "#2f6db5", "b": "#8a94a3", "x": "#1c2733", "now": "#e07b00"}
TYPE = {"v": "V 型", "b": "打底", "x": "大空頭"}
DASH = ' stroke-dasharray="4 3"'
# 主圖線尾標籤的位置微調:(dx, dy, 對齊);沒列的放在點的右邊
LAB = {"1999": (0, -9, "middle"), "2020": (8, 13, "start"), "2015": (0, 17, "middle"), "2004": (8, -5, "start"),
       "2024": (0, -9, "middle"), "2022": (0, 17, "middle"), "2011": (8, -3, "start"), "2000": (-10, 15, "end")}


def night() -> dict | None:
    """期交所夜盤台指期(成交量最大的那個月份);抓不到回 None。"""
    try:
        r = requests.post("https://mis.taifex.com.tw/futures/api/getQuoteList",
                          headers={"User-Agent": "Mozilla/5.0", "Content-Type": "application/json"},
                          json={"MarketType": "1", "SymbolType": "F", "KindID": "1", "CID": "TXF", "ExpireMonth": "", "RowSize": "全部",
                                "PageNo": "", "SortColumn": "", "AscDesc": "A"}, timeout=20, verify=ssl_trust.build())
        if r.status_code != 200:
            return None
        q = pd.DataFrame(r.json()["RtData"]["QuoteList"])
        spot = float(q[q.SymbolID == "TXF-P"].CRefPrice.iloc[0])
        f = q[q.SymbolID.str.startswith("TXF") & (q.SymbolID != "TXF-P")].copy()
        for c in ("CLastPrice", "CTotalVolume"):
            f[c] = pd.to_numeric(f[c], errors="coerce")
        x = f.dropna(subset=["CLastPrice"]).sort_values("CTotalVolume", ascending=False).iloc[0]
        t = str(x.CTime).zfill(6)
        return dict(last=float(x.CLastPrice), spot=spot, hm=f"{t[:2]}:{t[2:4]}", cdate=str(x.CDate))
    except Exception:
        return None


def pct(x: float, d: int = 1) -> str:
    return "—" if pd.isna(x) else f"{x:+.{d}f}%".replace("-", "−")


def main_chart(s: pd.Series, eps: list, n: int) -> str:
    """主視覺:高點=0%,橫軸是高點後第幾個交易日;以前的每一次畫到最低點為止,這一次畫到今天。"""
    W, H, L, R, T, B = 900, 440, 46, 20, 16, 34
    xmax, ymin = 420, -70
    X = lambda d: L + d / xmax * (W - L - R)
    Y = lambda v: T + (0 - v) / (0 - ymin) * (H - T - B)
    g = [f'<svg class="ch" viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" font-family="Arial,sans-serif">']
    for v in range(0, ymin - 1, -10):
        g.append(f'<line x1="{L}" x2="{W - R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="{"#7b8794" if v in (0, -20) else "#e4ebf4"}" '
                 f'stroke-width="1"{DASH if v == -20 else ""}/>'
                 f'<text x="{L - 6}" y="{Y(v) + 4:.1f}" font-size="11" fill="#567" text-anchor="end">{v}%</text>')
    g.append(f'<text x="{W - R}" y="{Y(-20) - 4:.1f}" font-size="11" fill="#567" text-anchor="end">−20% 熊市線</text>')
    for d, lab in ((0, "高點"), (63, "3 個月"), (126, "半年"), (189, "9 個月"), (250, "1 年"), (313, "1 年 3 個月"), (375, "1 年半")):
        g.append(f'<line x1="{X(d):.1f}" x2="{X(d):.1f}" y1="{T}" y2="{H - B}" stroke="#eef2f7" stroke-width="1"/>'
                 f'<text x="{X(d):.1f}" y="{H - B + 15}" font-size="11" fill="#567" text-anchor="middle">{lab}</text>')
    dots = []
    for e in eps[:-1]:
        y = str(e["peak"].year)
        k = M.KIND[y]
        seg = (s[e["peak"]:e["low_d"]] / e["pkv"] - 1) * 100
        pts = " ".join(f"{X(i):.1f},{Y(v):.1f}" for i, v in enumerate(seg.values))
        tip = f'{NAME[y][0]} {NAME[y][1]}:{len(seg) - 1} 個交易日跌 {-e["dd"]:.1f}%'
        g.append(f'<polyline points="{pts}" fill="none" stroke="{COL[k]}" stroke-width="{2.2 if k == "x" else 1.8}" '
                 f'stroke-linejoin="round" stroke-linecap="round" opacity="{.95 if k == "x" else .85}"><title>{tip}</title></polyline>')
        dots.append((y, X(len(seg) - 1), Y(seg.iloc[-1]), COL[k], f'{NAME[y][0]}', f'{e["dd"]:.1f}%'.replace("-", "−"), tip))
    cur = eps[-1]
    seg = (s[cur["peak"]:] / cur["pkv"] - 1) * 100
    pts = " ".join(f"{X(i):.1f},{Y(v):.1f}" for i, v in enumerate(seg.values))
    g.append(f'<polyline points="{pts}" fill="none" stroke="#fff" stroke-width="7" stroke-linejoin="round" stroke-linecap="round" opacity=".9"/>'
             f'<polyline points="{pts}" fill="none" stroke="{COL["now"]}" stroke-width="3.6" stroke-linejoin="round" stroke-linecap="round">'
             f'<title>這一次:第 {n} 個交易日,{seg.iloc[-1]:.1f}%</title></polyline>')
    for y, x, yy, c, nm, dd, tip in dots:
        dx, dy, anc = LAB.get(y, (8, 4, "start"))
        g.append(f'<circle cx="{x:.1f}" cy="{yy:.1f}" r="4" fill="{c}" stroke="#fff" stroke-width="2"><title>{tip}</title></circle>'
                 f'<text x="{x + dx:.1f}" y="{yy + dy:.1f}" font-size="12.5" font-weight="700" fill="#1c2733" text-anchor="{anc}" '
                 f'paint-order="stroke" stroke="#fff" stroke-width="3">{nm}<tspan font-size="11.5" font-weight="400" fill="#456"> {dd}</tspan></text>')
    cx, cy = X(n), Y(seg.iloc[-1])
    lx, ly = X(14), Y(-50)                             # 左下角是空的,標籤放這裡,拉一條線指到線尾
    halo = 'paint-order="stroke" stroke="#fff" stroke-width="3"'
    g.append(f'<line x1="{cx:.1f}" y1="{cy + 7:.1f}" x2="{lx + 40:.1f}" y2="{ly - 16:.1f}" stroke="{COL["now"]}" stroke-width="1.2"/>'
             f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="5.5" fill="{COL["now"]}" stroke="#fff" stroke-width="2"/>'
             f'<text x="{lx:.1f}" y="{ly:.1f}" font-size="15" font-weight="800" fill="#b35f00" {halo}>這一次:第 {n} 天 {pct(seg.iloc[-1])}</text>'
             f'<text x="{lx:.1f}" y="{ly + 16:.1f}" font-size="12" fill="#456" {halo}>最低收盤 {pct(seg.min())}(第 {int(seg.values.argmin())} 天)</text>')
    g.append("</svg>")
    cnt = {k: sum(M.KIND[str(e["peak"].year)] == k for e in eps[:-1]) for k in "vbx"}
    lg = (f'<div class="lgd"><span><i style="background:{COL["now"]}"></i>這一次(2026/10/6 起)</span>'
          f'<span><i style="background:{COL["x"]}"></i>大空頭 {cnt["x"]} 次(跌四成以上)</span>'
          f'<span><i style="background:{COL["b"]}"></i>打底 {cnt["b"]} 次(跌 24~32%,磨幾個月)</span>'
          f'<span><i style="background:{COL["v"]}"></i>V 型 {cnt["v"]} 次(破 20% 三天內見底)</span></div>')
    return lg + "".join(g)


def zoom_chart(s: pd.Series, eps: list, n: int, span: int = 60) -> str:
    """前 60 個交易日放大:每一次都畫滿 60 天(看得到 V 型的反彈),年份標在線尾。"""
    W, H, L, R, T, B = 900, 300, 46, 50, 12, 30
    ymin = -32
    X = lambda d: L + d / span * (W - L - R)
    Y = lambda v: T + (0 - v) / (0 - ymin) * (H - T - B)
    g = [f'<svg class="ch" viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" font-family="Arial,sans-serif">']
    for v in range(0, ymin, -10):
        g.append(f'<line x1="{L}" x2="{W - R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="{"#7b8794" if v in (0, -20) else "#e4ebf4"}" '
                 f'stroke-width="1"{DASH if v == -20 else ""}/>'
                 f'<text x="{L - 5}" y="{Y(v) + 4:.1f}" font-size="11" fill="#567" text-anchor="end">{v}%</text>')
    for d in (0, 10, 20, 30, 40, 50, 60):
        g.append(f'<line x1="{X(d):.1f}" x2="{X(d):.1f}" y1="{T}" y2="{H - B}" stroke="#eef2f7" stroke-width="1"/>'
                 f'<text x="{X(d):.1f}" y="{H - B + 14}" font-size="11" fill="#567" text-anchor="middle">{"高點" if d == 0 else f"第 {d} 天"}</text>')
    ends = []
    for e in eps[:-1]:
        y = str(e["peak"].year)
        k = M.KIND[y]
        i0 = s.index.get_loc(e["peak"])
        seg = (s.iloc[i0:i0 + span + 1] / e["pkv"] - 1) * 100
        pts = " ".join(f"{X(i):.1f},{Y(max(v, ymin)):.1f}" for i, v in enumerate(seg.values))
        g.append(f'<polyline points="{pts}" fill="none" stroke="{COL[k]}" stroke-width="1.6" stroke-linejoin="round" opacity=".8">'
                 f'<title>{NAME[y][0]} {NAME[y][1]}:第 {n} 天 {seg.iloc[n]:.1f}%、第 {span} 天 {seg.iloc[-1]:.1f}%</title></polyline>')
        ends.append([Y(seg.iloc[-1]), NAME[y][0], COL[k]])
    cur = eps[-1]
    seg = (s[cur["peak"]:] / cur["pkv"] - 1) * 100
    pts = " ".join(f"{X(i):.1f},{Y(max(v, ymin)):.1f}" for i, v in enumerate(seg.values[:span + 1]))
    g.append(f'<polyline points="{pts}" fill="none" stroke="#fff" stroke-width="6.5" stroke-linejoin="round" stroke-linecap="round" opacity=".9"/>'
             f'<polyline points="{pts}" fill="none" stroke="{COL["now"]}" stroke-width="3.4" stroke-linejoin="round" stroke-linecap="round"/>'
             f'<circle cx="{X(min(n, span)):.1f}" cy="{Y(seg.iloc[-1]):.1f}" r="5" fill="{COL["now"]}" stroke="#fff" stroke-width="2"/>'
             f'<text x="{X(1.5):.1f}" y="{Y(-27):.1f}" font-size="13.5" font-weight="800" fill="#b35f00" '
             f'paint-order="stroke" stroke="#fff" stroke-width="3">橘線 = 這一次(第 {n} 天 {pct(seg.iloc[-1])})</text>')
    ends.sort()
    for i in range(1, len(ends)):                      # 線尾年份互相讓開
        ends[i].append(max(ends[i][0], (ends[i - 1][3] if len(ends[i - 1]) > 3 else ends[i - 1][0]) + 12))
    for z in ends:
        ly = z[3] if len(z) > 3 else z[0]
        g.append(f'<text x="{W - R + 5}" y="{ly + 4:.1f}" font-size="11.5" font-weight="700" fill="{z[2]}">{z[1]}</text>')
    g.append("</svg>")
    return "".join(g)


def main() -> str:
    s = M.load()
    eps = M.episodes(s)
    cur, past = eps[-1], eps[:-1]
    pkv, last, lastd = cur["pkv"], s.iloc[-1], s.index[-1]
    n = len(s[cur["peak"]:]) - 1
    now_p = (last / pkv - 1) * 100
    r = s.pct_change() * 100
    md = lambda d: f"{d.month}/{d.day}"

    # 每一次在「高點後第 n 天」的位置,和之後的事
    rows = []
    for e in past:
        y = str(e["peak"].year)
        i0, il, it = s.index.get_loc(e["peak"]), s.index.get_loc(e["low_d"]), s.index.get_loc(e["trig"])
        at = s.iloc[i0 + n]
        rows.append(dict(y=y, k=M.KIND[y], at=(at / e["pkv"] - 1) * 100, dd=e["dd"], more=(e["low"] / at - 1) * 100, td=il - (i0 + n),
                         tl=il - it, tot=il - i0, y1=(s.iloc[il + 250] / e["low"] - 1) * 100 if il + 250 < len(s) else np.nan))
    deeper = [x for x in rows if x["at"] <= now_p]
    order = {"x": 0, "b": 1, "v": 2}
    tb = (f'<table><tr><th>哪一次</th><th>類型</th><th>第 {n} 天</th><th>最後跌到</th><th>第 {n} 天之後<br>再跌</th>'
          '<th>再過幾個<br>交易日見底</th><th>見底後一年</th></tr>')
    for x in sorted(rows, key=lambda x: (order[x["k"]], x["y"])):
        done = x["td"] <= 0
        tb += (f'<tr{" class=yl" if x["k"] == "x" else ""}><td><b>{NAME[x["y"]][0]}</b> <small>{NAME[x["y"]][1]}</small></td><td>{TYPE[x["k"]]}</td>'
               f'<td class="n">{pct(x["at"])}</td><td class="n">{pct(x["dd"])}</td>'
               f'<td class="n">{"已過低點" if done else pct(x["more"])}</td><td class="n">{"—" if done else x["td"]}</td>'
               f'<td class="n"><span class="rd">{pct(x["y1"])}</span></td></tr>')
    tb += (f'<tr><td><b>這一次</b> <small>2026</small></td><td>?</td><td class="n"><b>{pct(now_p)}</b></td><td class="n">?</td>'
           '<td class="n">?</td><td class="n">?</td><td class="n">?</td></tr></table>')
    med_more = np.median([x["more"] for x in rows if x["td"] > 0])
    c_tab = card(f"同一個位置(高點後第 {n} 個交易日),以前的每一次後來怎樣", tb
                 + f'<div class="note">●收盤價。第 {n} 天的跌幅,這一次是 12 次裡<b>{"最深的" if not deeper else f"第 {len(deeper) + 1} 深的"}</b>'
                   f'(以前最深是 {NAME[min(rows, key=lambda x: x["at"])["y"]][0]} 的 {pct(min(x["at"] for x in rows))})。'
                   f'以前 11 次從第 {n} 天算起,到最低點再跌的中位數是 {pct(med_more)};但那幾次在第 {n} 天多半還沒跌多少,'
                   "不能直接套到這一次。類型是事後才分得出來的。事件名稱憑記憶 ?。</div>", "1997 年 7 月起,11 次+這一次")

    nt = night()
    after = s[cur["trig"]:].iloc[1:]                     # 跌破 20% 之後的每一天
    c_now = card("現在在哪裡", bignums([
        ("高點", f"{pkv:,.0f}", f'{md(cur["peak"])} 收盤'),
        ("現在", f"{last:,.0f}", f"{md(lastd)} · {pct(now_p)}"),
        ("最低收盤", f'{cur["low"]:,.0f}', f'{md(cur["low_d"])} · {pct(cur["dd"])}'),
        ("跌破 20% 花了", f'{cur["speed"]} 天', f'以前最快 {min(e["speed"] for e in past)} 天'),
        ("熊市線", f"{pkv * 0.8:,.0f}", "高點 −20%")]
        + ([("夜盤台指期", f'{nt["last"]:,.0f}', f'{nt["hm"]} · 離高點 {pct((nt["last"] / pkv - 1) * 100)}')] if nt else []))
        + checks([x for x in [
            ("xx", f'●夜盤比今天現貨收盤 {pct((nt["last"] / nt["spot"] - 1) * 100)},'
                   f'{"已低於" if nt["last"] < cur["low"] else "還高於"} {md(cur["low_d"])} 的收盤低點 {cur["low"]:,.0f}。'
                   "夜盤是期貨,和明天現貨開盤不會一樣") if nt else None,
            ("wn", f'●{md(cur["trig"])} 收盤跌破熊市線;之後 {len(after)} 個交易日裡,收盤站回熊市線以上的有 {int((after >= pkv * 0.8).sum())} 天'
                   f'(最近一次 {md(after[after >= pkv * 0.8].index[-1]) if (after >= pkv * 0.8).any() else "沒有"})'),
            ("ok", f"●一年前({md(s.index[-251])})指數 {s.iloc[-251]:,.0f},現在{'仍高' if last > s.iloc[-251] else '低'} {abs(last / s.iloc[-251] - 1) * 100:.0f}%"),
            ("wn", f'●{md(s.index[-2])} 漲 {r.iloc[-2]:.1f}%、{md(lastd)} 跌 {-r.iloc[-1]:.1f}%;最近 {n} 個交易日裡,單日漲跌超過 3% 的有 '
                   f'{int((r.iloc[-n:].abs() >= 3).sum())} 天(2008 全年 {int((r["2008"].abs() >= 3).sum())} 天)'),
            ("wn", "●系統大盤燈號 🔴:禁開新倉、只出不進"),
        ] if x]), f"●至 {md(lastd)} 收盤", extra_cls="grow")

    vs = [x for x in rows if x["k"] == "v"]
    bs = [x for x in rows if x["k"] == "b"]
    xs = [x for x in rows if x["k"] == "x"]
    cur_tl = s.index.get_loc(cur["low_d"]) - s.index.get_loc(cur["trig"])
    pt = lambda p: f"{pkv * (1 + p / 100):,.0f}"
    c_type = card("照歷史的樣子,現在可能是哪一型", checks([
        ("xx", f'<b>V 型已經不符合</b>:{len(vs)} 次 V 型的最低點都出現在跌破 20% 後 {max(x["tl"] for x in vs)} 個交易日內;'
               f'這一次跌破後第 {cur_tl} 個交易日({md(cur["low_d"])})又收了新低'),
        ("wn", f'<b>打底型</b>({"、".join(NAME[x["y"]][0] for x in bs)}):最後跌 {-max(x["dd"] for x in bs):.1f}%~{-min(x["dd"] for x in bs):.1f}%'
               f'(換算 {pt(max(x["dd"] for x in bs))}~{pt(min(x["dd"] for x in bs))} 點),從高點算 {min(x["tot"] for x in bs)}~{max(x["tot"] for x in bs)} 個交易日見底。'
               f'這一次最低 {pct(cur["dd"])},已經在這個範圍裡'),
        ("xx", f'<b>大空頭型</b>({"、".join(NAME[x["y"]][0] for x in xs)}):最後跌 {-max(x["dd"] for x in xs):.1f}%~{-min(x["dd"] for x in xs):.1f}%'
               f'(換算 {pt(max(x["dd"] for x in xs))}~{pt(min(x["dd"] for x in xs))} 點),從高點算 {min(x["tot"] for x in xs)}~{max(x["tot"] for x in xs)} 個交易日見底'),
        ("wn", f'<b>只看走勢分不出來</b>:第 {n} 天時,後來跌最深的 2001 那次才 {pct(next(x["at"] for x in rows if x["y"] == "2000"))}、'
               f'2008 那次 {pct(next(x["at"] for x in rows if x["y"] == "2007"))};跌得快不代表跌得深,也不代表跌得淺'),
    ]), "●由指數算出")

    g = lambda y: next(x for x in rows if x["y"] == y)
    c_cmp = card("跟 2008、2022、2000 比", checks([
        ("xx", f'<b>2008</b> ●:第 {n} 天 {pct(g("2007")["at"])},最後 {pct(g("2007")["dd"])}、{g("2007")["tot"]} 個交易日;中間有一段 74 天漲 25.5% 的反彈。'
               "那次是信用市場先出事。11/18 的海報寫「信用市場沒有反應」;<b>11/24 起甲骨文、CoreWeave 的 CDS 創歷史新高</b> ●(見甲骨文信用海報),"
               "這是那之後才出現的。美國公司債利差(FRED)今晚連線被中斷,沒有更新"),
        ("wn", f'<b>2022</b> ●:第 {n} 天才 {pct(g("2022")["at"])},花了 {g("2022")["tot"]} 個交易日慢慢跌到 {pct(g("2022")["dd"])}。'
               "那次是通膨+聯準會快速升息 ?。相同的地方:今晚美國核心 PCE 高於預期,市場定價 12 月再升息 ●"),
        ("wn", f'<b>2000–2001</b> ●:第 {n} 天 {pct(g("2000")["at"])},最後 {pct(g("2000")["dd"])}、{g("2000")["tot"]} 個交易日。'
               "那次是科技支出反轉、訂單和營收跟著掉 ?;起跌時信用指標是平靜的。要看的是台積電與 AI 伺服器廠的月營收年增率"),
        ("wn", f'<b>2020、2025(V 型)</b> ●:跌破 20% 後 {g("2024")["tl"]}~{g("2020")["tl"]} 個交易日就見底,見底後一年 {pct(g("2020")["y1"])}、{pct(g("2024")["y1"])}。'
               f'這一次跌破 20% 已經過了 {len(s[cur["trig"]:]) - 1} 個交易日,最低收盤是第 {cur_tl} 天'),
        ("ok", f'<b>不一樣的地方</b>:這一次 {cur["speed"]} 個交易日就跌破 20%,比以前任何一次都快;以前的大空頭是慢慢跌出來的'),
    ]))

    c_pce = card("今晚的美國 PCE(10 月)", bignums([
        ("核心 PCE 年增", "3.3%", "預期 3.2%、前值 3.1% ●"),
        ("整體 PCE 年增", "3.8%", "符合預期 ●"),
        ("核心月增", "0.3%", "符合預期 ●"),
    ]) + checks([
        ("wn", "●核心比預期高 0.1 個百分點,整體和月增都符合預期;核心年增連續往上(8 月 3.0 → 9 月 3.1 → 10 月 3.3),離聯準會目標 2% 越來越遠"),
        ("xx", "●聯準會 12/8–9 開會。公布前 CME FedWatch 顯示升息 1 碼機率約 96%、2 碼約 4%(Mitrade 11/25);公布後的機率我沒查到"),
        ("wn", "?美股期貨在數據公布前就已經跌 1.5%~2.5%(AI 股賣壓);數據公布後的反應我沒查到報導"),
        ("wn", "?同時公布的第三季 GDP 上修到年化 4.3%(只看到搜尋摘要,原文打不開)"),
    ]), "●=讀過原文")

    c_lim = card("讀這張圖要注意", checks([
        ("wn", "樣本只有 11 次(1997 年 7 月起)。1990 年 12,682 → 2,485 那一次不在資料裡"),
        ("wn", "圖上以前的線只畫到最低點;「最低點」是事後才知道的。這一次的線停在今天,不代表今天是低點"),
        ("wn", "用收盤價、交易日計算;「跌破 20%」是比一年內最高收盤低 20%"),
        ("wn", "類型(V 型/打底/大空頭)是知道結果以後貼的標籤,不是當下判斷得出來的"),
        ("wn", "這是歷史對照,不是預測,也不是買賣建議"),
    ]), extra_cls="risk")

    date = f"{now_tw():%Y%m%d}"
    html = shell_flow(
        title_html="<b>熊市走勢對照</b>:這一次和 2008、2022、2000 疊在一起看",
        subtitle=(f'高點後第 {n} 個交易日跌 {-now_p:.1f}%,是 1997 年以來 12 次裡同一天數{"最深的" if not deeper else "第 " + str(len(deeper) + 1) + " 深的"};'
                  f'{cur["speed"]} 個交易日跌破 20% 也是最快。V 型已經不符合,剩下打底型(再磨幾個月)和大空頭型(跌四成以上),只看走勢分不出來'),
        brand="熊市對照",
        blocks=[("wide", card("每一次從高點跌下來的路:高點 = 0%,畫到最低點為止", main_chart(s, eps, n), "●加權指數收盤價")),
                ("wide", card("前 60 個交易日放大:同樣的天數,以前沒有一次跌這麼多", zoom_chart(s, eps, n)
                              + '<div class="note">每條線都畫滿 60 天(看得到 V 型的反彈),年份標在線尾;顏色和上圖一樣。</div>', "●收盤價")),
                ("wide", row([c_tab, c_now], "21")),
                c_cmp, c_type, c_pce, c_lim],
        footer=(f"{date[:4]}/{date[4:6]}/{date[6:]} · 加權指數(yfinance ^TWII 長歷史+系統 benchmark,到 {md(lastd)} 收盤)、期交所夜盤、"
                "PCE 為 11/25 查證後手抄(●=讀過原文 ?=轉述或記憶) · 歷史對照,非預測、非投資建議"),
        kind="event")
    print("day", n, "now", round(now_p, 1), "night", nt)
    for x in rows:
        print(x["y"], {k: (round(v, 1) if isinstance(v, float) else v) for k, v in x.items() if k != "y"})
    return str(save_poster("熊市走勢對照", date, html))


if __name__ == "__main__":
    print("saved:", main())
