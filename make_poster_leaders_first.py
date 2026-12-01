# -*- coding: utf-8 -*-
"""觀點查證海報:Jeremy Grantham 說「大盤還在漲、前一年的領漲股先跌」是泡沫破掉前的訊號——台股這次有沒有亮(2026-11-26)
起因:使用者貼了一支影片(追日Gucci 頻道 2026-11-23〈AI 很有用,正是泡沫的條件〉,剪自 Bloomberg Odd Lots 對 Grantham 的訪談)。
影片內容是讀自動字幕後手抄的摘要(VIDEO);台股的數字每次執行都用本機日線重算(leaders_first.py)。
手動:python -X utf8 make_poster_leaders_first.py"""
import math

import pandas as pd

import leaders_first as L
import symbols
from poster import bignums, card, checks, row, save_poster, shell_flow, slink, ud
from twtime import now_tw

URL = "https://www.youtube.com/watch?v=pkkSsbSA_Hk"
# (時間, 內容)。● = 讀過影片字幕;片中引用的美股/日股數字是受訪者說的,沒有另外查
VIDEO = [
    ("0:18", "大泡沫背後都是十年一遇的大點子。鐵路真的改變了世界,當時的投資人還是賠光;Amazon 1999 年漲六、七倍,泡沫破掉時跌 92%,後來才拿下零售"),
    ("2:04", "泡沫要三個條件:景氣不錯、錢夠鬆、一個人人看得懂的好點子。他說這次全部符合"),
    ("3:06", "Citadel 創辦人 Ken Griffin(10/20):現在幾乎可以肯定有一些泡沫;重大技術轉型通常伴隨泡沫,泡沫後留下來的公司會領先幾十年"),
    ("3:48", "<b>他最在意的訊號,1925 年以來只亮過四次</b>:價格已經偏離長期趨勢 2 個標準差,而且大盤還在漲、前一年的飆股卻開始跌。"
             "1929 年大盤到 10 月高點還漲 35%,前一年的飆股整年在跌,崩盤前低價股指數已經跌近 40%;2021 年迷因股先掉頭,ARK 到年底離高點跌 35~40%,同一段時間 S&P 還在漲"),
    ("5:43", "輝達營收 2019 年 117 億美元 → 2025 年 1,300 億美元。他說這是 30 年來最大的一次運氣(做遊戲晶片,剛好適合 AI),是「起跑領先」,不是護城河"),
    ("7:18", "七家大公司搶同一個市場,比誰一年砸得多(2,000 億美元對 1,270 億)。這些公司過去是點子重、資本輕,往後變成資本重"),
    ("8:36", "另一段訪談(字幕沒有標是誰,從前後文看是 Ken Griffin 那一場 ?):2000 年電信業蓋了用不到的光纖,價格直線往下;GPU 一旦供過於求,價格也會這樣,現在的投資假設都要重算"),
    ("9:41", "日本:泡沫破掉後 35 年才回到高點。泡沫越大,之後跌得越久、越深"),
    ("10:53", "「太貴」只代表往後 20 年賺得比較少,不代表馬上崩。他 2022 年 1 月說美股是超級泡沫,後來空頭被 ChatGPT 和 AI 資本支出打斷,他說這種事他無法預測"),
    ("12:16", "跌深的時候不要猜底,先擬一個計畫,把錢分批放回市場;有計畫比沒計畫好"),
    ("13:06", "AI 的結果沒有共識,只能為很大範圍的結果做準備"),
]


def p1(x: float, d: int = 1) -> str:
    return f"{x * 100:+.{d}f}%".replace("-", "−")


def u(x) -> str:
    """漲跌上色(紅漲綠跌);沒有資料顯示 —。"""
    return "—" if x is None or pd.isna(x) else ud(round(x * 100, 1), f"{x * 100:+.1f}%")


def md(d) -> str:
    return f"{d.year}/{d.month}/{d.day}"


def band_chart(ix: pd.Series, m: pd.DataFrame, pks: list) -> str:
    """加權指數(對數刻度)+每個月底訊號有沒有亮的色帶。"""
    W, H, Lm, R, T, B = 900, 300, 50, 16, 26, 26
    t0, t1 = m.t.iloc[0] - pd.Timedelta(days=31), ix.index[-1]
    s = ix[t0:]
    lo, hi = math.log(s.min() * 0.93), math.log(s.max() * 1.12)
    X = lambda d: Lm + (d - t0).days / (t1 - t0).days * (W - Lm - R)
    Y = lambda v: T + (hi - math.log(v)) / (hi - lo) * (H - T - B)
    g = [f'<svg class="ch" viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" font-family="Arial,sans-serif">']
    prev = t0
    for r in m.itertuples():
        if r.sig:
            col, op = ("#e07b00", ".42") if r.sig10 else ("#8a94a3", ".24")
            tip = f"{r.t.year}/{r.t.month} 月底:大盤半年 {p1(r.idx)},領漲股半年 {p1(r.lead_med)}"
            g.append(f'<rect x="{X(prev):.1f}" y="{T}" width="{max(X(r.t) - X(prev) - 0.6, 1):.1f}" height="{H - T - B}" fill="{col}" opacity="{op}"><title>{tip}</title></rect>')
        prev = r.t
    for v in (10000, 15000, 20000, 30000, 40000, 50000):
        if s.min() * 0.93 < v < s.max() * 1.12:
            g.append(f'<line x1="{Lm}" x2="{W - R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="#dfe6ef" stroke-width="1"/>'
                     f'<text x="{Lm - 6}" y="{Y(v) + 4:.1f}" font-size="11" fill="#567" text-anchor="end">{v:,}</text>')
    for y in range(t0.year + 1, t1.year + 1):
        d = pd.Timestamp(f"{y}-01-01")
        g.append(f'<line x1="{X(d):.1f}" x2="{X(d):.1f}" y1="{H - B}" y2="{H - B + 4}" stroke="#7b8794" stroke-width="1"/>'
                 f'<text x="{X(d) + 3:.1f}" y="{H - B + 16}" font-size="11" fill="#567">{y}</text>')
    wk = s.resample("W").last().dropna()
    pts = " ".join(f"{X(d):.1f},{Y(v):.1f}" for d, v in wk.items())
    g.append(f'<polyline points="{pts}" fill="none" stroke="#fff" stroke-width="4.5" stroke-linejoin="round" opacity=".85"/>'
             f'<polyline points="{pts}" fill="none" stroke="#1c2733" stroke-width="1.8" stroke-linejoin="round"><title>加權指數(週線)</title></polyline>')
    halo = 'paint-order="stroke" stroke="#fff" stroke-width="3"'
    for p in pks:
        if p < m.t.iloc[0]:
            continue
        x, y = X(p), Y(ix[:p].iloc[-1])
        anc = "end" if x > W - 90 else "middle"
        g.append(f'<path d="M{x - 5:.1f},{y - 15:.1f} L{x + 5:.1f},{y - 15:.1f} L{x:.1f},{y - 6:.1f} Z" fill="#b3261e"/>'
                 f'<text x="{x + (6 if anc == "end" else 0):.1f}" y="{y - 19:.1f}" font-size="11.5" font-weight="700" fill="#1c2733" text-anchor="{anc}" {halo}>高點 {p.year}/{p.month}</text>')
    g.append("</svg>")
    lg = ('<div class="lgd"><span><i style="background:#e07b00;height:10px;opacity:.6"></i>嚴格版亮:大盤半年漲 ≥10%,領漲股半年卻是跌的</span>'
          '<span><i style="background:#8a94a3;height:10px;opacity:.5"></i>寬鬆版亮:大盤半年有漲,領漲股半年是跌的</span>'
          '<span><i style="background:#1c2733"></i>加權指數(對數刻度)</span>'
          '<span><b style="color:#b3261e">▼</b> 後來跌破 20% 的那幾次高點</span></div>')
    return lg + "".join(g)


def main() -> str:
    c, tv = L.panels()
    ix = L.index_close()
    lastd = ix.index[-1]
    if c.index[-1] != lastd:
        raise SystemExit(f"個股日線到 {c.index[-1].date()}、大盤到 {lastd.date()},不是同一天,先更新資料")
    cal = L.calendar(c, tv, ix)
    m = L.monthly(c, tv, ix)
    st, st10 = L.summarize(m, "sig"), L.summarize(m, "sig10")
    pks = L.peaks()
    cur, prv = cal[-1], cal[-2]                      # 2025 領漲股→2026;2024 領漲股→2025
    Y1, Y0 = cur["y"] + 1, cur["y"]
    now_vs_prv = float(ix.iloc[-1] / ix[:prv["pk"]].iloc[-1] - 1)
    real = [r for r in cal if r["sig"] and not r["short"]]

    # ── 主角:他說了什麼,台股驗出來怎樣 ──
    c_claim = card("Grantham 說了什麼,台股驗出來怎樣", checks([
        ("ok", "<b>說法</b>:泡沫破掉前,大盤還在漲,<b>前一年漲最多的那批股票卻先跌</b>(1929、2021 的美股)。他說這個訊號 1925 年以來只亮過四次 ●"),
        ("xx" if not cur["sig"] else "wn",
         f"<b>這一次的高點前({Y1} 年)沒有亮</b>:{Y0} 年領漲的 {cur['n']} 檔,從年初到 {md(cur['pk'])} 大盤最高那天,中位數 {p1(cur['lead_pk'])},"
         f"只有 {cur['lead_down']:.0%} 是跌的;同期大盤 {p1(cur['idx_pk'])}、全部個股中位數 {p1(cur['all_pk'])}。領漲股到高點當天都還在漲"),
        ("wn" if prv["sig"] else "ok",
         f"<b>亮的是前一年({Y0} 年)</b>:{prv['y']} 年領漲的 {prv['n']} 檔,在 {Y0} 年中位數 {p1(prv['lead_pk'])}、{prv['lead_down']:.0%} 下跌,"
         f"同一年大盤 {p1(prv['idx_pk'])}。但 {Y0} 年底的大盤到今天還{'高' if now_vs_prv > 0 else '低'} {abs(now_vs_prv) * 100:.0f}%——"
         f"訊號亮了以後,大盤又漲了 {p1(cur['idx_pk'])} 才見高點"),
        ("wn", f"<b>在台股它不是稀有訊號</b>:改成每個月底看一次(最後半年大盤漲、前一年領漲股跌),{len(m)} 個月裡亮了 {st['on']['n']} 個月"
               f"({st['on']['n'] / len(m):.0%})。亮了之後 12 個月,大盤中位數 {p1(st['on']['f12'])},和沒亮的 {p1(st['off']['f12'])} 差不多"),
        ("wn", f"<b>差別在中途跌多深</b>:亮了之後一年內曾經比當時低 20% 以上的月份占 {st['on']['bad']:.0%},沒亮的是 {st['off']['bad']:.0%}。"
               "樣本只有 2016 年以後、月份互相重疊,這個差距只能當參考"),
        ("ok", "他的原版還有一個前提:價格已經偏離長期趨勢 2 個標準差。這裡沒有算這個前提,所以台股版會亮得比較頻繁"),
    ]), "●=讀過影片字幕")
    c_nums = card("四個數字", bignums([
        (f"{Y0} 領漲股,{Y1} 年初到高點", p1(cur["lead_pk"]), f"大盤 {p1(cur['idx_pk'])};領漲股只有 {cur['lead_down']:.0%} 下跌"),
        (f"{prv['y']} 領漲股,{Y0} 全年", p1(prv["lead_pk"]), f"大盤 {p1(prv['idx_pk'])};領漲股 {prv['lead_down']:.0%} 下跌"),
        ("訊號亮的月份", f"{st['on']['n']} / {len(m)}", f"{m.t.iloc[0].year}/{m.t.iloc[0].month} 起每個月底看一次"),
        ("亮了以後一年內曾跌 ≥20%", f"{st['on']['bad']:.0%}", f"沒亮的月份 {st['off']['bad']:.0%}"),
    ]) + f'<div class="note">資料到 {md(lastd)} 收盤。領漲股 = 那段期間漲幅前 10% 的普通股(每日成交值中位數 ≥ 0.5 億)。</div>', extra_cls="grow")

    # ── 圖 ──
    c_chart = card("訊號什麼時候亮過:加權指數 × 每個月底的判定", band_chart(ix, m, pks)
                   + '<div class="note">每一條色帶是一個月:那個月底往回看半年,大盤是漲的、而「再往前一年的領漲股」這半年中位數是跌的。'
                     '橘色是大盤半年漲超過 10% 的月份。</div>', "●本機日線")

    # ── 年度表(照原話) ──
    tb = ('<table><tr><th>領漲的那一年</th><th>領漲股<br><small>檔數 · 當年漲幅中位數</small></th><th>隔年大盤<br>最高收盤日</th>'
          '<th>年初到那天<br>大盤</th><th>年初到那天<br>領漲股</th><th>領漲股<br>下跌比例</th><th>年初到那天<br>全部個股</th>'
          '<th>隔年全年<br>大盤</th><th>隔年全年<br>領漲股</th><th>訊號</th></tr>')
    for r in cal:
        tag = ('<b style="color:#b35f00">亮</b>' if r["sig"] and not r["short"] else
               '<small>只過 ' + str(r["days"]) + ' 天,不算</small>' if r["sig"] else "—")
        full = "至今" if r is cur else ""
        tb += (f'<tr><td><b>{r["y"]}</b> → {r["y"] + 1}</td><td class="n">{r["n"]} 檔 · {p1(r["form_med"], 0)}</td><td class="n">{md(r["pk"])}</td>'
               f'<td class="n">{u(r["idx_pk"])}</td><td class="n">{u(r["lead_pk"])}</td><td class="n">{r["lead_down"]:.0%}</td><td class="n">{u(r["all_pk"])}</td>'
               f'<td class="n">{u(r["idx_e"])}<small>{full}</small></td><td class="n">{u(r["lead_e"])}<small>{full}</small></td><td>{tag}</td></tr>')
    tb += "</table>"
    deep = lambda w: f"之後一年大盤最深 {p1(w)}" if w < -0.0005 else "之後沒有一天收得比那天低"
    after = "、".join(f'{r["y"] + 1} 年({deep(L.worst(ix, r["pk"]))})' for r in real)
    c_year = card("照他的原話算:前一年的領漲股,隔年大盤還在漲的時候是漲是跌", tb
                  + f'<div class="note">「訊號亮」= 年初到大盤當年最高收盤那天,大盤是漲的、領漲股中位數是跌的。{len(cal)} 年裡亮了 {len(real)} 次:{after}。'
                    f'「之後一年大盤最深」是從那一年大盤最高收盤日起算 252 個交易日內的最低收盤(不滿一年的算到 {md(lastd)})。'
                    f'領漲股的隔年全年報酬(中位數)贏過大盤的有 {sum(r["lead_e"] > r["idx_e"] for r in cal)} 年(共 {len(cal)} 年)。</div>', "●本機日線 2015 起")

    # ── 滾動版 ──
    def srow(k, a):
        return (f'<tr><td>{k}</td><td class="n">{a["n"]}</td><td class="n">{u(a["f6"])}</td><td class="n">{u(a["f12"])}</td>'
                f'<td class="n">{u(a["worst"])}</td><td class="n">{a["bad"]:.0%}</td></tr>')
    t2 = ('<table><tr><th>月底的狀態</th><th>月數</th><th>之後 6 個月<br>大盤</th><th>之後 12 個月<br>大盤</th><th>一年內<br>最深</th><th>一年內曾<br>跌 ≥20%</th></tr>'
          + srow("寬鬆版亮", st["on"]) + srow("寬鬆版沒亮", st["off"]) + srow("嚴格版亮", st10["on"]) + srow("全部月份", st["all"]) + "</table>")
    t3 = ('<table><tr><th>嚴格版亮的月底</th><th>大盤<br>半年</th><th>領漲股<br>半年</th><th>之後<br>6 個月</th><th>之後<br>12 個月</th><th>一年內<br>最深</th></tr>'
          + "".join(f'<tr><td>{r.t.year}/{r.t.month}</td><td class="n">{u(r.idx)}</td><td class="n">{u(r.lead_med)}</td><td class="n">{u(r.f6)}</td>'
                    f'<td class="n">{u(r.f12)}</td><td class="n">{u(r.worst)}</td></tr>' for r in m[m.sig10].itertuples()) + "</table>")
    c_roll = card("每個月底看一次:亮了之後大盤怎樣", t2 + t3
                  + '<div class="note">數字都是中位數。「一年內最深」= 之後 252 個交易日內的最低收盤比當時低多少;'
                    f'最近一年的月份只算到 {md(lastd)},「—」是還沒滿 6 或 12 個月。</div>')

    # ── 四次高點當天 ──
    t4 = '<table><tr><th>後來跌破 20% 的高點</th><th>最後半年<br>大盤</th><th>領漲股<br>中位數</th><th>領漲股<br>下跌比例</th><th>全部<br>個股</th></tr>'
    hit = []
    for p in pks:
        r = L.at(c, tv, ix, p)
        if r is None:
            continue
        on = r["idx"] > 0 and r["lead_med"] < 0
        hit.append(on)
        t4 += (f'<tr><td><b>{md(r["t"])}</b>{" 🔸" if on else ""}</td><td class="n">{u(r["idx"])}</td><td class="n">{u(r["lead_med"])}</td>'
               f'<td class="n">{r["lead_down"]:.0%}</td><td class="n">{u(r["all_med"])}</td></tr>')
    t4 += "</table>"
    c_peak = card("如果在高點當天看:四次裡亮幾次", t4
                  + f'<div class="note">🔸 = 高點當天訊號是亮的。{len(hit)} 次高點裡 {sum(hit)} 次。「領漲股」是高點前 18 個月到前 6 個月那一年漲最多的 10%。'
                    '2015 年以前沒有個股日線,更早的高點(2000、2007…)驗不到。</div>')

    # ── 影片 ──
    s2330 = c["2330"]
    pk = pd.Timestamp("2026-10-06")
    d1120 = pd.Timestamp("2026-11-20")
    chk = (f"片中兩個台股數字我用本機資料對過:到 11/20 加權從 10 月高點跌 {abs(ix[d1120] / ix[pk] - 1) * 100:.1f}%(片中 27.7%)、"
           f"台積電跌 {abs(s2330[d1120] / s2330[pk] - 1) * 100:.1f}%(片中 22.6%)")
    c_video = card("影片在講什麼(14 分鐘)", checks([("ok", f"<b>{t}</b> {x}") for t, x in VIDEO] + [("ok", chk)])
                   + f'<div class="note">追日Gucci-AI效率革命聯盟 2026/11/23〈AI 很有用,正是泡沫的條件〉,剪自 Bloomberg Odd Lots 2026/6 對 Jeremy Grantham 的訪談,'
                     f'加上 Ken Griffin 10/20 的片段與頻道主自己的看法。我讀的是自動產生的字幕,沒有看畫面。<br>{URL}</div>', "●字幕")

    # ── 這次的領漲股 ──
    rows = []
    for code in cur["leaders"]:
        rows.append((code, symbols.resolve(code)[1] or code, cur["form"][code], cur["r_pk"].get(code), cur["r_after"].get(code)))
    cell = lambda x: (f'<td><b>{slink(x[0], x[1])}</b> <small>{x[0]}</small></td><td class="n">{u(x[2])}</td>'
                      f'<td class="n">{u(x[3])}</td><td class="n">{u(x[4])}</td>')
    hd = f'<th>{Y0} 年領漲股</th><th>{Y0}<br>全年</th><th>{Y1} 年初<br>到 {cur["pk"].month}/{cur["pk"].day}</th><th>{cur["pk"].month}/{cur["pk"].day}<br>至今</th>'
    half = (len(rows) + 1) // 2
    t5 = f"<table><tr>{hd}{hd}</tr>"
    for i in range(half):
        t5 += "<tr>" + cell(rows[i]) + (cell(rows[i + half]) if i + half < len(rows) else "<td></td>" * 4) + "</tr>"
    t5 += "</table>"
    aft = cur["r_after"].dropna()
    idx_after = float(ix.iloc[-1] / ix[:cur["pk"]].iloc[-1] - 1)
    c_lead = card(f"這一次的領漲股是哪些:{Y0} 年漲最多的 {cur['n']} 檔(照 {Y0} 年漲幅排)", t5
                  + f'<div class="note">{Y1} 年初到高點:中位數 {p1(cur["lead_pk"])},{(cur["r_pk"] > 0).sum()} 檔上漲、{(cur["r_pk"] < 0).sum()} 檔下跌。'
                    f'高點至今({md(lastd)}):中位數 {p1(aft.median())},大盤 {p1(idx_after)};{(aft < idx_after).sum()} 檔跌得比大盤多。'
                    f'這是 {Y0} 年的漲幅排名,不是推薦名單。</div>', "●本機日線(還原價)")

    c_lim = card("讀這張要注意", checks([
        ("wn", "個股日線只有 2015 年起,能驗的高點只有 4 次(2020、2022、2024、2026),樣本很小"),
        ("wn", "資料裡只有現在還掛牌的股票。當年領漲、後來下市的沒算到,所以領漲股後來的跌幅會被低估"),
        ("wn", "「領漲股」的定義是我訂的(漲幅前 10%、成交值門檻 0.5 億);Grantham 用的是美股的低價股指數和當年的飆股,而且有「價格偏離 2 個標準差」的前提,這裡沒有重建"),
        ("wn", "每個月底算一次,相鄰月份用的資料大部分重疊,不是獨立樣本;亮的月份集中在少數幾段"),
        ("wn", "這是歷史統計,不是預測,也不是買賣建議"),
    ]), extra_cls="risk")

    date = f"{now_tw():%Y%m%d}"
    html = shell_flow(
        title_html="<b>領漲股先跌</b>:Grantham 說的泡沫破掉前訊號,台股這次有沒有亮",
        subtitle=(f"{Y1} 年高點前沒有亮:{Y0} 年領漲的 {cur['n']} 檔到 {cur['pk'].month}/{cur['pk'].day} 中位數還漲 {p1(cur['lead_pk'])}。"
                  f"亮的是前一年:{prv['y']} 年領漲股在 {Y0} 年跌 {abs(prv['lead_pk']) * 100:.1f}%、大盤漲 {prv['idx_pk'] * 100:.1f}%。"
                  f"每個月底看一次的話,{len(m)} 個月裡亮 {st['on']['n']} 個月;亮了之後大盤一年報酬沒有比較差,中途跌 20% 以上的比例是沒亮的兩倍左右"),
        brand="觀點查證",
        blocks=[("wide", row([c_claim, c_nums], "21")),
                ("wide", c_chart),
                ("wide", c_year),
                c_roll, c_video, c_peak, c_lim,
                ("wide", c_lead)],
        footer=(f"{date[:4]}/{date[4:6]}/{date[6:]} · 本機日線(2015 起,到 {md(lastd)} 收盤)、加權指數;影片內容為 11/26 讀字幕後的摘要"
                "(●=讀過字幕 ?=推測) · 歷史統計,非預測、非投資建議"),
        kind="view")
    print(f"{Y0}→{Y1}: 領漲 {cur['n']} 檔 到高點 {cur['lead_pk']:+.1%} 大盤 {cur['idx_pk']:+.1%} | {prv['y']}→{Y0}: {prv['lead_pk']:+.1%} / {prv['idx_pk']:+.1%}")
    print("月份", len(m), "寬鬆亮", st["on"]["n"], "嚴格亮", st10["on"]["n"], "| 一年內跌≥20%:", round(st["on"]["bad"], 3), "vs", round(st["off"]["bad"], 3))
    return str(save_poster("領漲股先跌", date, html))


if __name__ == "__main__":
    print("saved:", main())
