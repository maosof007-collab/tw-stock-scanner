# -*- coding: utf-8 -*-
"""事件海報:金融風暴預警 — 股市已經在跌,怎麼分辨「只是股市跌」還是「金融體系出事」(2026-11-27)
起因:使用者「現在真的開始有金融風暴的味道,有什麼可以預警」。
七顆燈的定義、公布落後、回測都在 crisis_watch.py;這裡只排版。加權指數沿用 make_poster_2008 的 load / episodes。
新聞那張卡(NEWS)是 2026-11-27 手抄的快照:●=讀過工商時報、MoneyDJ 的轉述(金融時報原文沒讀),?=沒有查到。
同一天下午加「七顆燈看不到的那一層」三張卡(SWAP / PX2 / TWLIFE / BURRY):個別公司 CDS、資料中心擔保品、壽險,
出自貝瑞 11/27 轉發的 Groundbreaker〈Mark to Swap〉;CDS 沒有免費的每日資料,是手抄快照,不進回測。
手動重跑:python -X utf8 crisis_watch.py fetch → python -X utf8 make_poster_crisis_watch.py"""
import json
from pathlib import Path

import pandas as pd

import cb_stress as cbs
import crisis_watch as cw
import make_poster_2008 as M
from make_poster_bear_paths import NAME
from poster import bignums, card, checks, row, save_poster, shell_flow, slink, ud
from twtime import now_tw

D = Path(__file__).parent / "data"
HALO = 'paint-order="stroke" stroke="#fff" stroke-width="3"'
RED, NAVY, BLUE, ORG, GREY = "#c0392b", "#44546a", "#2f6db5", "#e07b00", "#8a94a3"
LCOL = {"A": NAVY, "B": RED, "C": NAVY, "D": BLUE, "E": NAVY, "F": RED, "G": NAVY}
FMT = {"A": "{:+.2f}", "B": "{:+.2f}", "C": "{:+.2f}", "D": "{:.1f}", "E": "{:+.1f}", "F": "{:+.1f}%", "G": "{:.2f}"}
PX = [("信用市場", [("HYG", "高收益債 ETF"), ("BKLN", "槓桿貸款 ETF"), ("BIZD", "私募放款公司 ETF"), ("KRE", "區域銀行 ETF"), ("XLF", "金融股 ETF"), ("JPM", "摩根大通")]),
      ("私募信貸業者", [("OWL", "Blue Owl"), ("ARES", "Ares"), ("APO", "Apollo"), ("BX", "黑石"), ("KKR", "KKR")]),
      ("AI 算力與舉債", [("CRWV", "CoreWeave"), ("NBIS", "Nebius"), ("ORCL", "甲骨文"), ("SOXX", "半導體 ETF")]),
      ("對照", [("SPY", "標普 500 ETF")])]
NEWS = [
    ("wn", "●11/16 美國商務部公布限制「遠端租用先進 AI 算力」的新規定,11/19 生效;雲端業者要在 90 天內證明用戶不是受限制對象"),
    ("xx", "●11/26 金融時報(三名匿名人士):輝達要求戴爾、美超微等停止向馬來西亞、新加坡、泰國、印尼出貨伺服器,是不是暫時的還不清楚"),
    ("xx", "●同一篇:新加坡雲端業者 Aolani 原本要把算力租給字節跳動,部分銀行已停止撥付約 5 億美元的貸款"),
    ("wn", "●輝達 2025 年透過新加坡子公司認列營收 1,040 億美元(年增 72%),其中包含部分台灣與中國的生意,不能全當成東南亞需求"),
    ("wn", "?東南亞的伺服器訂單是暫停、轉單還是消失:沒有查到任何公司的正式說法"),
    ("wn", "?台灣哪幾家代工廠出貨到這四國、佔多少:兩篇報導都沒有點名,系統裡也沒有這個資料"),
]


# ── 2026-11-27 下午加:使用者「CDS 有想過嗎?大賣空主角已經提出觀點,我們看的角度不夠廣?」──
# 貝瑞 11/27 轉發 Groundbreaker〈Mark to Swap〉(11/20)。下面是手抄的快照:CDS 是 11/17~19 收盤,不會自己更新。
# (公司, 美股代號, 5 年 CDS bp, 評等機構給的, CDS 換算的);「—」=原文沒寫清楚。●=讀過原文(透過摘要工具,圖表是圖片沒讀到)
IG_LINE = 135                                       # 投資級與垃圾級的分界(原文 134.6bp)
SWAP = [("微軟", "MSFT", 48, "AAA", "A+"), ("Alphabet", "GOOGL", 85, "—", "—"), ("亞馬遜", "AMZN", 94, "AA", "—"),
        ("Meta", "META", 112, "AA-", "BBB-"), ("輝達", "NVDA", 129, "AA", "BBB-"), ("博通", "AVGO", 179, "投資級", "—"),
        ("SpaceX", "", 266, "投資級", "—"), ("甲骨文", "ORCL", 316, "BBB-", "B+"), ("軟銀", "", 450, "—", "—"),
        ("CoreWeave", "CRWV", 1145, "B+", "CCC-")]
PX2 = [("蓋資料中心的人", [("APLD", "Applied Digital"), ("GLXY", "Galaxy"), ("HUT", "Hut 8"), ("CORZ", "Core Scientific"), ("DLR", "Digital Realty")]),
       ("買貸款的美國壽險", [("MET", "大都會人壽"), ("PRU", "保德信"), ("LNC", "林肯國民"), ("CRBG", "Corebridge")])]
TWLIFE = [("2882", "國泰金"), ("2881", "富邦金"), ("2891", "中信金"), ("2883", "凱基金"), ("2887", "台新新光金")]   # 名稱對過 data/stock_list.csv;三商壽 2867 的股價檔只到 9/11,不放
ODM = [("2317", "鴻海"), ("2382", "廣達"), ("3231", "緯創"), ("6669", "緯穎"), ("2356", "英業達"), ("3706", "神達"), ("2376", "技嘉")]   # 名稱對過 data/stock_list.csv
# (環節, 已經看到的, 還沒看到的);2026-11-27 手抄,?=新聞彙整站轉述(路透、彭博原文沒讀)
DC_EVID = [
    ("① 銀行縮手",
     "?ING、法國興業、匯豐在賣 AI 資料中心貸款,多數和甲骨文的案子有關;新墨西哥州的案子成交價跌到 85 折上下,威斯康辛、德州的還在 9 折以上。"
     "?美國的銀行另外縮減亞洲資料中心買晶片的貸款(11/18,商務部新規之後)",
     "?打折反映的是工程風險重新定價,還沒有借款人違約;歐洲央行估資料中心只佔銀行企業放款約 1.2%"),
    ("② 資料中心變少",
     "?美國今年規劃的 16 GW 有近一半延後或取消,實際在蓋的約 5 GW;2027 年已宣布 21.5 GW,動工的只有 6.3 GW。"
     "?摩根士丹利:約 5 GW 從 2028 年延到 2029 年",
     "?延後的主因是電力、許可和地方反對,不全是錢;另一份統計是延後 8 GW、真正取消 0.8 GW。"
     "?大型雲端公司 2027 年資本支出的預估還在上修(各家估 1.2 ~ 1.7 兆美元),沒有查到任何一家下修"),
    ("③ 資金變少",
     "?大型雲端公司 2026~2027 年資本支出約吃掉營業現金流的 94%(PIMCO);高盛估 2027 年要發 4,200 億美元的債,約佔當年支出的 35%",
     "發債還發得出去,只是變貴(Meta、甲骨文新債利率見上表 ?);債市對它們關門的情況還沒出現"),
]
BURRY = [
    ("wn", "?10/2 自己的電子報:把 AI 基礎建設比做 1968 年的電腦租賃熱。租賃公司用 8 年折舊搶 IBM(4 年)的生意,IBM 推出新一代主機後租金崩跌,1970 年租賃股跌約 80%"),
    ("wn", "?他的折舊論點:AI 公司到 2028 年可能少提約 1,760 億美元折舊;新一代晶片一出,舊晶片的租金就掉"),
    ("xx", "?11/19 在 X:點名 CoreWeave、Nebius、輝達、半導體,說自己早就警告過"),
    ("ok", "?<b>11/25 電子報:「目前幾乎全部做多」</b>。賣掉剩下一半的那斯達克 100 賣權,只留 Palantir 和大都會人壽的賣權,現金約 25%;他說這是暫時的,還在找放空機會"),
    ("xx", "?11/27 在 X 轉發〈Mark to Swap〉,註明不是他寫的"),
    ("wn", "兩件事要一起看:他看空的是 AI 的融資結構;但跌了這一段之後,他自己把大部分空單收掉了"),
]


def f(k: str, x: float) -> str:
    return "—" if pd.isna(x) else FMT[k].format(x).replace("-", "−")


def pct(x: float, d: int = 1) -> str:
    return "—" if x is None or pd.isna(x) else f"{x:+.{d}f}%".replace("-", "−")


def md(d) -> str:
    return f"{d.year}/{d.month}/{d.day}"


def timeline(s: pd.Series, lit: pd.DataFrame, eps: list) -> str:
    """上:加權指數離一年內高點多少 %;下:七顆燈各自亮著的期間。橫軸是年份。"""
    W, H, L, R, T = 900, 372, 122, 14, 14
    P1, G0, RH = 150, 190, 21                      # 上圖高度、燈列起點、每列高度
    t0, t1 = s.index[0], s.index[-1]
    X = lambda d: L + (d - t0).days / (t1 - t0).days * (W - L - R)
    Y = lambda p: T + (-p) / 70 * P1
    g = [f'<svg class="ch" viewBox="0 0 {W} {H}" role="img" aria-label="加權指數離高點幅度與七顆預警燈亮燈期間">']
    for e in eps:                                   # 每一次跌破 20%:高點到最低點的底色
        y = str(e["peak"].year)
        deep = y in cw.DEEP
        cur = e is eps[-1]
        x0, x1 = X(e["peak"]), max(X(e["low_d"]), X(e["peak"]) + 2)
        g.append(f'<rect x="{x0:.1f}" y="{T}" width="{x1 - x0:.1f}" height="{G0 + RH * 7 - T}" fill="{ORG if cur else (RED if deep else GREY)}" opacity="{.16 if cur else (.10 if deep else .12)}">'
                 f'<title>{"這一次" if cur else NAME[y][0] + " " + NAME[y][1]}:{md(e["peak"])} → {md(e["low_d"])},最深 {e["dd"]:.1f}%</title></rect>')
    for p in (0, -20, -40, -60):
        g.append(f'<line x1="{L}" x2="{W - R}" y1="{Y(p):.1f}" y2="{Y(p):.1f}" stroke="#d9dee5" stroke-width="1"/>'
                 f'<text x="{L - 6}" y="{Y(p) + 4:.1f}" font-size="11" fill="#667" text-anchor="end">{p}%</text>')
    g.append(f'<text x="{L - 6}" y="{Y(-70) + 2:.1f}" font-size="10.5" fill="#667" text-anchor="end">離一年高點</text>')
    dd = (s / s.rolling(250, min_periods=1).max() - 1) * 100
    w = dd.iloc[::4]
    pts = " ".join(f"{X(d):.1f},{Y(max(v, -70)):.1f}" for d, v in w.items())
    g.append(f'<polygon points="{L},{Y(0):.1f} {pts} {W - R},{Y(0):.1f}" fill="#44546a" opacity=".22"/>'
             f'<polyline points="{pts}" fill="none" stroke="#44546a" stroke-width="1.3" stroke-linejoin="round"/>')
    for e in eps:
        y = str(e["peak"].year)
        cur = e is eps[-1]
        g.append(f'<text x="{X(e["low_d"]):.1f}" y="{Y(e["dd"]) + (30 if cur else 14):.1f}" font-size="11.5" font-weight="700" text-anchor="{"end" if cur else "middle"}" '
                 f'fill="{"#b35f00" if cur else ("#8e2a1f" if y in cw.DEEP else "#3a4755")}" {HALO}>{"這一次" if cur else y}</text>')
    for j, (k, name, *_r) in enumerate(cw.RULES):   # 七列燈
        y0 = G0 + j * RH
        g.append(f'<line x1="{L}" x2="{W - R}" y1="{y0 + RH - 2}" y2="{y0 + RH - 2}" stroke="#eef1f4" stroke-width="1"/>'
                 f'<text x="{L - 8}" y="{y0 + 13}" font-size="12" fill="#1c2733" text-anchor="end"><tspan font-weight="800" fill="{LCOL[k]}">{k}</tspan> {name}</text>')
        b = lit[k].values
        i = 0
        while i < len(b):
            if b[i]:
                j2 = i
                while j2 + 1 < len(b) and b[j2 + 1]:
                    j2 += 1
                x0, x1 = X(s.index[i]), X(s.index[j2])
                g.append(f'<rect x="{x0:.1f}" y="{y0 + 2}" width="{max(x1 - x0, 1.6):.1f}" height="13" rx="1.5" fill="{LCOL[k]}">'
                         f'<title>{k} {name}:{md(s.index[i])} ~ {md(s.index[j2])}({j2 - i + 1} 個交易日)</title></rect>')
                i = j2 + 1
            else:
                i += 1
    for yr in range(1998, t1.year + 1, 2):
        x = X(pd.Timestamp(f"{yr}-01-01"))
        g.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{G0 + RH * 7}" y2="{G0 + RH * 7 + 5}" stroke="#99a" stroke-width="1"/>'
                 f'<text x="{x:.1f}" y="{G0 + RH * 7 + 18}" font-size="11" fill="#556" text-anchor="middle">{yr}</text>')
    g.append(f'<text x="{W - R}" y="{H - 4}" font-size="11" fill="#667" text-anchor="end">橫軸:年份</text></svg>')
    lg = (f'<div class="lgd"><span><i style="background:{RED}"></i>B、F:亮了之後大盤明顯比平常差的兩顆</span>'
          f'<span><i style="background:{BLUE}"></i>D 恐慌:亮了之後反而比平常好</span><span><i style="background:{NAVY}"></i>其他四顆</span>'
          f'<span><i style="background:{RED};opacity:.3"></i>底色紅=最後跌四成以上的 4 次,灰=其他幾次,橘=這一次</span></div>')
    return lg + "".join(g)


def main() -> str:
    s = M.load()
    v, lit = cw.table(s.index)
    eps = M.episodes(s)
    cur = eps[-1]
    lastd, last = s.index[-1], s.iloc[-1]
    n = len(s[cur["peak"]:]) - 1
    rows = cw.by_episode(s, v, lit, n)
    now, hist = rows[-1], rows[:-1]
    r07 = next(r for r in hist if r["y"] == "2007")
    r00 = next(r for r in hist if r["y"] == "2000")
    r97 = next(r for r in hist if r["y"] == "1997")
    on_now = [k for k in cw.KEYS if lit.loc[lastd, k]]
    gap = {k: v.loc[lastd, k] / cw.TH[k] for k in ("A", "D", "F", "G") if cw.TH[k]}     # 門檻是正數的幾顆:走到門檻的幾成
    near = max(gap, key=gap.get)
    nm = {r[0]: r[1] for r in cw.RULES}

    # ── 燈號板 ──
    t = ("<table><tr><th>燈</th><th>看什麼</th><th>亮燈門檻</th><th>高點那天</th><th>現在</th><th>狀態</th>"
         f"<th>2007 同一天</th><th>2000 同一天</th></tr>")
    for k, name, why, sid, th, _lag in cw.RULES:
        st = '<b style="color:#c0392b">亮</b>' if lit.loc[lastd, k] else "沒亮"
        cell = lambda r: f'<td class="n{" yl" if k in r["on"] else ""}">{f(k, r["vals"][k])}</td>'
        t += (f'<tr><td><b style="color:{LCOL[k]}">{k}</b> {name}</td><td>{why}</td><td class="n">{th}</td>'
              f'<td class="n">{f(k, v.loc[cur["peak"], k])}</td><td class="n"><b>{f(k, v.loc[lastd, k])}</b></td><td class="n">{st}</td>{cell(r07)}{cell(r00)}</tr>')
    t += "</table>"
    c_board = card(f"🚦 七顆燈:現在亮 {len(on_now)} 顆", t
                   + f'<div class="note">「同一天」= 那一次高點後第 {n} 個交易日(2007 是 {md(r07["dn"])}、2000 是 {md(r00["dn"])}),黃底=那天亮著。'
                     "每個數字都是當天已經公布的最新一筆(週資料晚約一週、銀行調查每季一次)。</div>",
                   f"●FRED 公開數據,到 {md(cw.fred('BAA10Y').index[-1])}")
    c_sum = card("📍 一句話", bignums([
        ("現在亮", f"{len(on_now)} / 7", "顆"),
        ("2007 同一天", f'{len(r07["on"])} 顆', "".join(r07["on"])),
        ("離門檻最近", nm[near], f'{f(near, v.loc[lastd, near])},門檻的 {gap[near] * 100:.0f}%'),
        (f"高點後第 {n} 天", pct(now["at_n"]), f'最深 {pct(cur["dd"])}')])
        + checks([
            ("ok", f'<b>七顆燈都沒亮</b>:它們看的是整個市場的平均。從平均看是「股市大跌」,還不是「金融體系出事」。2007 年同一天已經亮了 {len(r07["on"])} 顆'),
            ("xx", f'<b>但平均會騙人</b>:個別 AI 公司的 CDS 已經是垃圾級的價格({sum(1 for x in SWAP if x[2] > IG_LINE)} 家過線),七顆燈完全看不到。見下面「貝瑞轉發的報告」'),
            ("xx", f'<b>沒亮不等於沒事</b>:1997 那次同一天也是 0 顆,{r97["two_day"] - n} 個交易日後台幣急貶才亮,之後再跌 {-r97["two_more"]:.0f}%'),
            ("wn", f'2000 科技泡沫那次同一天只亮 1 顆,指數才跌 {-r00["at_n"]:.1f}%;這些燈對「訂單與營收反轉」那種空頭反應很慢'),
            ("wn", f'這一次第 {n} 天已經跌 {-now["at_n"]:.1f}%,是 12 次裡同一天第二深的(只比 1997 淺);跌得快,但燈沒跟上')]),
        "●由下面各表算出", "grow")

    # ── 歷次表 ──
    t2 = (f"<table><tr><th>高點</th><th>類型</th><th>最深</th><th>第 {n} 天跌幅</th><th>第 {n} 天亮</th><th>期間最多</th>"
          "<th>第一次同時亮兩顆</th><th>那時已跌</th><th>之後到最低再跌</th></tr>")
    for r in rows:
        k = M.KIND.get(r["y"], "")
        two = (f'<td class="n">第 {r["two_day"]} 天({"".join(r["two_on"])})</td><td class="n">{pct(r["two_dd"])}</td><td class="n">{pct(r["two_more"])}</td>'
               if r["two"] is not None else '<td class="n">沒有</td><td class="n">—</td><td class="n">—</td>')
        t2 += (f'<tr{" class=yl" if r["y"] in cw.DEEP else ""}><td class="n">{"這一次 " if r["cur"] else ""}{md(r["peak"])}</td>'
               f'<td>{"?" if r["cur"] else M.KNAME[k]}</td><td class="n">{r["dd"]:.1f}%{"(到目前)" if r["cur"] else ""}</td><td class="n">{pct(r["at_n"])}</td>'
               f'<td class="n">{len(r["on"])} 顆 {"".join(r["on"])}</td><td class="n">{r["max_cnt"]} 顆</td>{two}</tr>')
    t2 += "</table>"
    deep2 = [r for r in hist if r["y"] in cw.DEEP]
    shal = [r for r in hist if r["y"] not in cw.DEEP]
    never = [r for r in shal if r["two"] is None]
    c_eps = card("📚 歷次跌破 20%:燈什麼時候亮、亮了之後還跌多少", t2
                 + f'<div class="note">●黃底=最後跌四成以上的 4 次:<b>4 次都在高點後 {max(r["two_day"] for r in deep2)} 個交易日內同時亮了兩顆</b>,'
                   f'亮的時候離最低點還有 {-max(r["two_more"] for r in deep2):.0f}% ~ {-min(r["two_more"] for r in deep2):.0f}%。'
                   f'其他 {len(shal)} 次有 {len(shal) - len(never)} 次也亮過兩顆(之後再跌 {-max(r["two_more"] for r in shal if r["two"] is not None):.0f}% ~ '
                   f'{-min(r["two_more"] for r in shal if r["two"] is not None):.0f}%),{len(never)} 次從頭到尾沒有同時亮過兩顆,那 {len(never)} 次最深都不到三成。'
                   "「之後到最低再跌」從亮燈那天的收盤算到那一次的最低收盤。</div>", "1997 年起 11 次+這一次")

    # ── 每月回測 ──
    m = cw.monthly(s, lit)
    base = cw.summarize(m)[-1]
    pl = cw.per_light(m)
    t3 = "<table><tr><th>燈</th><th>亮的月份</th><th>之後一年內最深(中位數)</th><th>再跌 20% 以上</th><th>一年後(中位數)</th></tr>"
    for r in pl:
        hot = r["bad"] >= base["bad"] + 15
        t3 += (f'<tr{" class=yl" if hot else ""}><td><b style="color:{LCOL[r["k"]]}">{r["k"]}</b> {nm[r["k"]]}</td><td class="n">{r["n"]} 個月({r["share"]:.0f}%)</td>'
               f'<td class="n">{r["worst"]:.1f}%</td><td class="n">{r["bad"]:.0f}%</td><td class="n">{ud(r["f12"], pct(r["f12"]))}</td></tr>')
    t3 += (f'<tr><td>全部月份(對照)</td><td class="n">{base["n"]} 個月</td><td class="n">{base["worst"]:.1f}%</td><td class="n">{base["bad"]:.0f}%</td>'
           f'<td class="n">{ud(base["f12"], pct(base["f12"]))}</td></tr></table>')
    pb, pf, pd_ = (next(r for r in pl if r["k"] == k) for k in "BFD")
    c_stat = card("🧪 哪幾顆真的有預警力", t3 + checks([
        ("xx", f'<b>B 金融情勢轉緊、F 台幣急貶</b>:亮了之後一年內再跌 20% 以上的比例是 {pb["bad"]:.0f}% 和 {pf["bad"]:.0f}%,平常是 {base["bad"]:.0f}%'),
        ("ok", f'<b>D 恐慌(VIX ≥ 30)是反的</b>:亮了之後再跌 20% 以上只有 {pd_["bad"]:.0f}%、一年後中位數 {pct(pd_["f12"])}。它比較常出現在接近底部的時候'),
        ("wn", "其他四顆亮了之後和平常差不多,它們的用處是分辨「哪一型」,不是抓時間點")]),
        f"●每月最後一個交易日看一次,{md(m.t.iloc[0])} 起", "grow")
    t4 = "<table><tr><th>同時亮</th><th>月數</th><th>之後一年內最深(中位數)</th><th>再跌 20% 以上</th><th>一年後(中位數)</th><th>一年後上漲</th></tr>"
    for r in cw.summarize(m):
        t4 += (f'<tr><td>{r["name"]}</td><td class="n">{r["n"]}</td><td class="n">{r["worst"]:.1f}%</td><td class="n">{r["bad"]:.0f}%</td>'
               f'<td class="n">{ud(r["f12"], pct(r["f12"]))}</td><td class="n">{r["up"]:.0f}%</td></tr>')
    t4 += "</table>"
    cs = {r["name"]: r for r in cw.summarize(m)}
    c_cnt = card("🔢 亮越多顆不是越危險", t4
                 + f'<div class="note">●同時亮 2 顆的月份最差(一年內最深中位數 {cs["2 顆"]["worst"]:.1f}%);<b>亮到 3 顆以上反而接近平常</b>'
                   f'(一年後中位數 {pct(cs["3 顆以上"]["f12"])}),因為燈全亮的時候多半已經跌很深、接近底部(2009、2020)。'
                   "所以這組燈是「剛開始亮」的時候有用,全亮之後就不是預警了。月份彼此重疊,不是獨立樣本。</div>", "同一批月份", "grow")

    # ── 四次大空頭的亮燈順序 ──
    t5 = "<table><tr><th>燈</th>" + "".join(f"<th>{NAME[r['y']][0]} {NAME[r['y']][1]}</th>" for r in deep2) + "</tr>"
    early = {r["y"]: 0 for r in deep2}
    for k in cw.KEYS:
        t5 += f'<tr><td><b style="color:{LCOL[k]}">{k}</b> {nm[k]}</td>'
        for r in deep2:
            i0 = s.index.get_loc(r["peak"])
            w = lit[k].iloc[max(i0 - 120, 0):s.index.get_loc(r["low_d"]) + 1]
            if not w.any():
                t5 += '<td class="n">沒亮</td>'
            elif w.iloc[0]:
                early[r["y"]] += 1
                t5 += '<td class="n yl">之前就亮著</td>'
            else:
                d = s.index.get_loc(w.index[w][0]) - i0
                early[r["y"]] += d < 0
                t5 += (f'<td class="n yl">高點前 {-d} 天</td>' if d < 0 else f'<td class="n">第 {d} 天</td>')
        t5 += "</tr>"
    t5 += "</table>"
    c_seq = card("⏱ 四次大空頭,每顆燈第一次亮在哪一天", t5
                 + '<div class="note">●從台股高點前 120 個交易日看到最低點;黃底=台股還沒見高點就亮了。'
                   f'2008 那次有 {early["2007"]} 顆在台股見高點之前就亮過(2007 年 8 月次貸風暴第一波);'
                   f'2000 那次高點之前亮的有 {early["2000"]} 顆、1997 那次 {early["1997"]} 顆,都是起跌之後才亮。'
                   "2002 那次是 2000 年空頭的第二段,多數燈從前一段就一直亮著。</div>", "交易日")

    # ── 這一次的震央 ──
    px = cw.px()
    pk_us = px[:cur["peak"]].iloc[-1]
    t6 = "<table><tr><th>類別</th><th>標的</th><th>台股高點以來</th><th>離一年高點</th></tr>"
    for grp, items in PX:
        for i, (tk, cn) in enumerate(items):
            a, b = (px[tk].iloc[-1] / pk_us[tk] - 1) * 100, (px[tk].iloc[-1] / px[tk].tail(252).max() - 1) * 100
            t6 += (f'<tr>{f"<td rowspan={len(items)}><b>{grp}</b></td>" if i == 0 else ""}<td>{cn} <span style="color:#889">{tk}</span></td>'
                   f'<td class="n">{ud(a, pct(a))}</td><td class="n">{ud(b, pct(b))}</td></tr>')
    t6 += "</table>"
    hy, ig, g10 = cw.fred("BAMLH0A0HYM2"), cw.fred("BAMLC0A0CM"), cw.fred("DGS10")
    sp = (cw.fred("SOFR") - cw.fred("IORB").reindex(cw.fred("SOFR").index, method="ffill")).dropna()
    at = lambda x, d: x[:d].iloc[-1]
    bbb, ccc = cw.fred("BAMLC0A4CBBB"), cw.fred("BAMLH0A3HYC")
    c_px = card("🎯 這一次壓力在哪裡:AI 算力股,信用「指數」還沒動", t6 + checks([
        ("xx", f'<b>指數最底層已經在動</b>:CCC 級利差 {at(ccc, cur["peak"]):.2f} → <b>{ccc.iloc[-1]:.2f}</b>,近三年範圍 {ccc.min():.2f} ~ {ccc.max():.2f}'
               f'{",現在就是最高" if ccc.iloc[-1] >= ccc.max() else ""};BBB 級 {at(bbb, cur["peak"]):.2f} → {bbb.iloc[-1]:.2f}(範圍 {bbb.min():.2f} ~ {bbb.max():.2f})'),
        ("ok", f'高收益債利差 {at(hy, cur["peak"]):.2f} → <b>{hy.iloc[-1]:.2f}</b>(近三年範圍 {hy.min():.2f} ~ {hy.max():.2f});投資級 {at(ig, cur["peak"]):.2f} → {ig.iloc[-1]:.2f}'),
        ("ok", f'隔夜資金利率比聯準會給銀行的利率高 {sp.iloc[-1] * 100:.0f} 個基點(近一年最高 {sp.tail(250).max() * 100:.0f});美國 10 年期公債殖利率 {at(g10, cur["peak"]):.2f}% → {g10.iloc[-1]:.2f}%'),
        ("wn", "高收益債、槓桿貸款、區域銀行幾乎沒動,私募信貸業者的股價甚至比台股高點那天高;跌的是租算力的公司和甲骨文")]),
        f"●Yahoo Finance 還原價,到 {md(px.index[-1])};利差 FRED", "grow")
    c_news = card("📰 你貼的那則:錢先斷", checks(NEWS)
                  + '<div class="note">這是「融資先縮手」的第一個實例,金額 5 億美元,規模還小。要看的是會不會擴大:'
                    "上面那張表的私募放款公司 ETF、槓桿貸款 ETF 和高收益債利差,是這類貸款出事時會先動的地方。</div>",
                  "●工商時報、MoneyDJ 轉述金融時報(11/26)")

    # ── 七顆燈看不到的那一層:個別公司 CDS → 資料中心擔保品 → 銀行、私募信貸、壽險 ──
    chg = lambda tk: (px[tk].iloc[-1] / pk_us[tk] - 1) * 100
    t7 = ("<table><tr><th>公司</th><th>5 年 CDS(基點)</th><th>評等機構給的</th><th>CDS 換算的</th>"
          f"<th>過投資級線({IG_LINE})</th><th>股價:台股高點以來</th></tr>")
    for cn, tk, bp, ag, im in SWAP:
        over = bp > IG_LINE
        t7 += (f'<tr{" class=yl" if over else ""}><td>{cn}{f" <span style=color:#889>{tk}</span>" if tk else ""}</td><td class="n"><b>{bp:,}</b></td>'
               f'<td class="n">{ag}</td><td class="n">{im}</td><td class="n">{"<b style=color:#c0392b>過線</b>" if over else f"還差 {IG_LINE - bp}"}</td>'
               f'<td class="n">{ud(chg(tk), pct(chg(tk))) if tk else "沒上市或不在表內"}</td></tr>')
    t7 += "</table>"
    n_over = sum(1 for x in SWAP if x[2] > IG_LINE)
    c_swap = card(f"🧾 貝瑞今天轉發的報告:{n_over} 家 AI 公司的 CDS 已經是垃圾級的價格", t7 + checks([
        ("xx", "●有評等的幾家,CDS 換算的評等比評等機構給的<b>低 4 ~ 7 級,平均 5.3 級</b>。報告拿 2007 年的華爾街券商來比:2 月差 4.6 級、7 月底 6.5 級"),
        ("xx", "●甲骨文:一年前 76 基點(換算 5 年內違約機率約 6%)→ 316(約 23%);CoreWeave 1,145(約 61%)。評等機構 14 個月只調降甲骨文一級"),
        ("wn", "●今年以來:博通 +315%、輝達 +214%、甲骨文 +114%、Meta +104%;<b>投資級 CDS 指數只 +22%</b>。所以看指數的燈不會亮"),
        ("ok", "●作者自己的但書:銀行和債券持有人買 CDS 避險,會把價格推得比真正的違約風險高;如果 CDS 回落、AI 公司估值撐住,這個論點就是「太早,或是錯的」")]),
        "●Groundbreaker〈Mark to Swap〉11/20;CDS 是 11/17~19 收盤的快照,不會自動更新")
    lf = []
    for code, cn in TWLIFE:
        c = pd.read_csv(D / f"{code}.TW.csv", parse_dates=["Date"]).set_index("Date").Close.dropna()[:lastd]
        lf.append((code, cn, (c.iloc[-1] / c[:cur["peak"]].iloc[-1] - 1) * 100))
    t8 = "<table><tr><th>這一層</th><th>標的</th><th>台股高點以來</th><th>離一年高點</th></tr>"
    for grp, items in PX2:
        for i, (tk, cn) in enumerate(items):
            b = (px[tk].iloc[-1] / px[tk].tail(252).max() - 1) * 100
            t8 += (f'<tr>{f"<td rowspan={len(items)}><b>{grp}</b></td>" if i == 0 else ""}<td>{cn} <span style="color:#889">{tk}</span></td>'
                   f'<td class="n">{ud(chg(tk), pct(chg(tk)))}</td><td class="n">{ud(b, pct(b))}</td></tr>')
    for i, (code, cn, a) in enumerate(lf):
        c = pd.read_csv(D / f"{code}.TW.csv", parse_dates=["Date"]).set_index("Date").Close.dropna()[:lastd]
        b = (c.iloc[-1] / c.tail(252).max() - 1) * 100
        t8 += (f'<tr>{f"<td rowspan={len(lf)}><b>台灣壽險金控</b></td>" if i == 0 else ""}<td>{slink(code, cn)} <span style="color:#889">{code}</span></td>'
               f'<td class="n">{ud(a, pct(a))}</td><td class="n">{ud(b, pct(b))}</td></tr>')
    t8 += f'<tr><td><b>對照</b></td><td>加權指數</td><td class="n">{ud(now["at_n"], pct(now["at_n"]))}</td><td class="n">—</td></tr></table>'
    g10m = g10.tail(63)
    c_chain = card("⛓ 傳導鏈:租戶信用 → 資料中心值多少 → 貸款 → 銀行、私募信貸、壽險", checks([
        ("xx", "●報告算了 25 個資料中心園區(成本約 2,070 億美元):租戶的 CDS 變寬,<b>擔保品價值約少 16%、業主自己出的錢約少 40%</b>;甲骨文那一組少 72%,CoreWeave 那一組少 91%"),
        ("xx", "●CoreWeave 的 6 個園區有 4 個,照現在的 CDS 算已經不值貸款金額。貸款成數的中位數從 72%(2025 年第四季)升到 88%(2026 年第三季,摩根士丹利)"),
        ("wn", "●銀行 2 月在兜售 560 億美元和甲骨文租約綁在一起的建設貸款;匯豐有一筆以約 85 折賣出。買這些貸款的是私募信貸基金和保險公司"),
        ("wn", f'●報告的壓力情境是美國 10 年期公債殖利率 5.00%(那時擔保品少 24%)。這個情境發生過了:{md(g10m.idxmax())} 到 {g10m.max():.2f}%,現在 {g10.iloc[-1]:.2f}%')])
        + t8 + '<div class="note">蓋資料中心的公司股價跌得和 CoreWeave 一樣深;美國壽險股幾乎沒動(貝瑞留著大都會人壽的賣權 ?)。'
               "?台灣壽險持有多少這幾家公司的美元債:沒有查,系統裡也沒有這個資料,這裡只列股價。</div>",
        f"●Groundbreaker 11/20;股價 Yahoo Finance 到 {md(px.index[-1])}、台股到 {md(lastd)}", "grow")
    c_burry = card("🎬 大賣空主角(貝瑞)最近說了什麼", checks(BURRY),
                   "?都是媒體轉述(Yahoo、24/7 Wall St、KuCoin、Benzinga),他的電子報和貼文原文沒讀")
    t9 = "<table><tr><th>角度</th><th>七顆燈為什麼看不到</th><th>現在</th><th>系統有沒有每天的資料</th></tr>"
    for a, why, now_, has in [
        ("個別公司 CDS", "A 燈看的是全體 Baa 級公司債的平均", f"●{n_over} 家過投資級線;甲骨文 316、CoreWeave 1,145", "<b>沒有</b>(付費資料),只有報告的快照"),
        ("指數的最底層", "高收益債指數被比較好的 BB 級稀釋", f'●CCC 級利差 {at(ccc, cur["peak"]):.2f} → {ccc.iloc[-1]:.2f}(近三年最高是 {ccc.max():.2f})', "有(FRED,今天加進來)"),
        ("資料中心值多少", "沒有公開報價", "●報告估擔保品 −16%、業主權益 −40%", "沒有;只能看開發商股價"),
        ("銀行賣不賣得掉貸款", "只有新聞", "●匯豐約 85 折賣出;?ING 5 億美元沒有收到能接受的出價", "沒有"),
        ("私募信貸、壽險的帳", "不公布每日淨值", f'●美國四家壽險股 {pct(min(chg(t) for t, _ in PX2[1][1]))} ~ {pct(max(chg(t) for t, _ in PX2[1][1]))},還沒反應', "只有股價"),
        ("美國長天期利率", "不是信用燈", f"●10 年期 {g10m.max():.2f}%({md(g10m.idxmax())})→ {g10.iloc[-1]:.2f}%", "有"),
        ("新債要付多少利息", "發行條件不是每天的數據", "?Meta 30 年 7.5%、甲骨文 20 年 8.65%(轉述的推文,沒查證)", "沒有"),
        ("折舊年限、算力租金", "是會計和現貨租金,不是市場價格", "?貝瑞:晶片實際壽命比帳上短", "沒有"),
        ("AI 相關債務總量", "—", "?聯準會 11/13 金融穩定報告:超過 6,800 億美元,約是 2023 年的 5 倍(轉述,原文沒讀)", "沒有(半年一次)"),
        ("地緣與油價(荷莫茲、烏俄)", "—", "沒有查", "沒有"),
        ("台灣壽險的美元債部位", "除了台幣,沒有台灣本土的燈", "沒有查", "只有股價"),
    ]:
        t9 += f'<tr><td><b>{a}</b></td><td>{why}</td><td>{now_}</td><td>{has}</td></tr>'
    t9 += "</table>"
    c_wide = card("🔭 我們看的角度夠不夠廣:七顆燈看不到的 11 件事", t9
                  + '<div class="note">七顆燈是照 2008 年那一型設計的:銀行和整個債市一起出事,所以看指數就夠。'
                    "這一次的借錢方集中在少數幾家 AI 公司和它們的資料中心,問題先出現在個別公司,指數要等擴散之後才會動。"
                    "<b>個別公司 CDS 沒有免費的每日資料,所以它不能做成第八顆燈,也沒辦法回測</b>;這張表只能靠手動更新。</div>",
                  "●=讀過原文或原始數據 ?=轉述")

    # ── 使用者 11/27:「銀行看起來已經覺得不對,AI 資料中心看起來會變少,資金變少」→ 三段各有多少證據、台灣代工廠營收動了沒 ──
    t10 = "<table><tr><th>環節</th><th>已經看到的</th><th>還沒看到的</th></tr>"
    for a, yes, no in DC_EVID:
        t10 += f"<tr><td><b>{a}</b></td><td>{yes}</td><td>{no}</td></tr>"
    t10 += "</table>"
    c_dc = card("🏦 銀行縮手 → 資料中心變少 → 訂單變少:三段各有多少證據", t10
                + '<div class="note">前兩段有實例,第三段還只是推論。報告自己的試算:同樣 100 億美元自有資金,照現在的 CDS 能蓋的容量,'
                  "微軟的案子少 12%、甲骨文的少 41%、CoreWeave 的少 63% ●。所以先少的是<b>靠借錢蓋的那一塊</b>(租算力的公司、甲骨文),"
                  "自己有現金的大公司還沒有下修。</div>", "?=新聞彙整站的轉述,原始報導沒讀;●=讀過原文")
    rv = pd.read_csv(D / "_rev_history.csv", dtype={"code": str})
    t11 = "<table><tr><th>公司</th><th>最新月營收</th><th>年增</th><th>近三個月比前三個月</th><th>股價:台股高點以來</th></tr>"
    odm = []
    for code, cn in ODM:
        r = rv[rv.code == code].sort_values("ym")
        q = (r.rev.tail(3).sum() / r.rev.iloc[-6:-3].sum() - 1) * 100
        c = pd.read_csv(D / f"{code}.TW.csv", parse_dates=["Date"]).set_index("Date").Close.dropna()[:lastd]
        a = (c.iloc[-1] / c[:cur["peak"]].iloc[-1] - 1) * 100
        odm.append((cn, r.yoy.iloc[-1], q, a))
        t11 += (f'<tr><td>{slink(code, cn)} <span style="color:#889">{code}</span></td><td class="n">{r.ym.iloc[-1].replace("-", "/")}</td>'
                f'<td class="n">{ud(r.yoy.iloc[-1], pct(r.yoy.iloc[-1], 0))}</td><td class="n">{ud(q, pct(q, 0))}</td><td class="n">{ud(a, pct(a))}</td></tr>')
    t11 += f'<tr><td>對照:加權指數</td><td class="n">—</td><td class="n">—</td><td class="n">—</td><td class="n">{ud(now["at_n"], pct(now["at_n"]))}</td></tr></table>'
    n_up = sum(1 for x in odm if x[1] > 0)
    c_odm = card("🖥 台灣伺服器代工廠:營收動了沒", t11 + checks([
        ("ok" if n_up == len(odm) else "wn", f'{len(odm)} 家裡有 {n_up} 家最新月營收還在年增;<b>營收是出貨之後才認列,資金縮手到營收下滑會隔好幾個月</b>'),
        ("wn", "?廣達 11 月法說:期中選舉後沒有看到客戶調整訂單,明年 AI 伺服器營收估年增高雙位數"),
        ("wn", "?戴爾上季 AI 伺服器新增訂單超過 600 億美元創新高;同一天(11/25)鴻海、廣達、仁寶盤中一度跌停"),
        ("xx", "股價已經先跌了,營收和公司說法還沒變。兩邊對不起來的時候,下一個能對答案的是 12/10 前公布的 11 月營收")]),
        "●月營收、股價是系統資料;?=媒體轉述", "grow")

    # ── 使用者 11/28:「可轉債歷史波動觀察,是否追上 2008 金融海嘯?」「有沒有可能出現歷史低點、很好的入場點?」──
    cbR = cbs.daily()
    cbe = cbs.episodes(s, cbR)
    cbn, cbl = cbe[-1], cbR.iloc[-1]
    cbd = lambda d: f"{d[:4]}/{int(d[5:7])}/{int(d[8:])}"
    t12 = ("<table><tr><th>大盤低點</th><th>大盤跌幅</th><th>跌破 100 元</th><th>跌破 90 元</th><th>跌破 80 元</th><th>價格中位數</th>"
           "<th>可轉債 20 日波動最高</th><th>大盤之後 60 日</th><th>大盤之後一年</th></tr>")
    for e in cbe:
        b0, b1 = ("<b>", "</b>") if e["cur"] else ("", "")
        fw = lambda x: "—" if pd.isna(x) else ud(x, pct(x))
        t12 += (f'<tr><td>{b0}{cbd(e["low"])}{"(到目前最低)" if e["cur"] else ""}{b1}</td><td class="n">{ud(e["tw_dd"], pct(e["tw_dd"]))}</td>'
                f'<td class="n">{b0}{e["lt100"]:.1f}%{b1}</td><td class="n">{b0}{e["lt90"]:.1f}%{b1}</td><td class="n">{e["lt80"]:.1f}%</td>'
                f'<td class="n">{e["median"]:.1f}</td><td class="n">{b0}{e["vol_max"]:.1f}%{b1}</td><td class="n">{fw(e["f60"])}</td><td class="n">{fw(e["f250"])}</td></tr>')
    t12 += "</table>"
    e08, e11, e20 = cbe[0], cbe[1], next(e for e in cbe if e["y"] == "2020")
    x45 = cbs.first_cross(s, cbR, 45)
    normal90 = [e["lt90_max"] for e in cbe[1:-1]]
    c_cb = card("📉 可轉債:波動已經超過 2008,恐慌程度還沒有", t12 + checks([
        ("xx", f'<b>波動是七次裡最高</b>:全部可轉債等權的 20 日波動 {cbn["vol_max"]:.1f}%({cbd(cbn["vol_max_d"])}),2007~08 年最高是 {e08["vol_max"]:.1f}%'
               f'({cbd(e08["vol_max_d"])}),2020 年 {e20["vol_max"]:.1f}%。這次可轉債原本價位高(7 月中位數 {cbR[cbR.seg == cbR.seg.max()]["median"].iloc[0]:.0f} 元),跟著股票跌回面額附近'),
        ("wn", f'跌破面額的比例 {cbn["lt100"]:.1f}%,只比 2008 年({e08["lt100"]:.1f}%)低,和 2011 年({e11["lt100"]:.1f}%)差不多;最新({md(lastd)})是 {cbl["lt100"]:.1f}%'),
        ("ok", f'<b>跌破 90 元的只有 {cbn["lt90"]:.1f}%</b>(最新 {cbl["lt90"]:.1f}%),和 2020 年({e20["lt90"]:.1f}%)同一級;2008 年是 {e08["lt90"]:.1f}%。跌破 90 才是市場開始擔心還不出錢,這一層還沒出現'),
        ("xx", f'同樣的讀數在 2008 年是半路:跌破面額比例第一次超過 45% 是 {cbd(x45["d"])}(大盤 {x45["tw"]:,.0f}),<b>之後大盤還再跌 {-x45["more"]:.0f}% 才到底</b>;那天跌破 90 元的已經有 {x45["lt90"]:.1f}%'),
        ("wn", f'所以分水嶺是跌破 90 元的比例:2011~2022 五次空頭最高只到 {min(normal90):.1f}%~{max(normal90):.1f}%,2008 年一路升到 {e08["lt90_max"]:.1f}%。現在 {cbl["lt90"]:.1f}%,在一般空頭的上緣'),
        ("wn", "六次低點之後大盤都是漲的,但「低點」是事後才知道的;每次跌破面額比例的高點和大盤低點幾乎同時出現,它是同步指標,不會提前告訴你")]),
        f"●櫃買中心每日可轉債行情表(參考價),{len(cbR)} 個交易日;2015 年 6 月前漲跌幅限制是 7%,之後 10%,波動不能直接比大小", "grow")

    # ── 台灣這邊 ──
    mm = pd.read_csv(D / "_market_margin.csv").iloc[-1]
    fi = pd.read_csv(D / "_taifex_fi.csv", encoding="utf-8-sig").iloc[-1]
    lq = pd.read_csv(D / "_liquidity_days.csv").tail(10)
    twd = pd.read_csv(D / "us" / "TWD.csv", parse_dates=["Date"]).set_index("Date").Close.dropna()
    risk = json.loads((D / "_market_risk.json").read_text(encoding="utf-8"))
    c_tw = card("🇹🇼 台灣這邊(系統自己的數字)", checks([
        ("xx", f'系統大盤燈號 {risk["lamp"]}({risk["score"]} 分):{risk["rule"]}'),
        *[("xx" if "前哨" in x else "wn", "燈號理由:" + x) for x in risk["reasons"] if "前哨" in x or "美股" in x],
        ("xx", f'全市場融資維持率 <b>{mm["ratio"]:.1f}%</b>({mm["date"][5:].replace("-", "/")},系統推估);130% 以下開始被追繳'),
        ("xx", f'外資台指期淨空單 <b>{-fi["淨未平倉口數"]:,.0f} 口</b>({fi["date"][5:].replace("-", "/")})'),
        ("wn", f'無量跌停鎖死:近 10 個交易日最多一天 {int(lq["lock"].max())} 檔({lq.loc[lq["lock"].idxmax(), "date"][5:].replace("-", "/")}),最新 {int(lq["lock"].iloc[-1])} 檔'),
        ("wn", f'美元兌台幣 {at(twd, cur["peak"]):.2f} → <b>{twd.iloc[-1]:.2f}</b>({md(twd.index[-1])});F 燈要三個月貶 5% 才亮,現在 {f("F", v.loc[lastd, "F"])}'),
        ("ok", "台灣的銀行放款、存款(央行月報)在「銀行停水」那張海報;融資斷頭名單在 /斷頭雷達")]),
        "●系統快取")
    c_tech = card("🕳 這些燈抓不到的:科技泡沫型", checks([
        ("xx", f'2000 年那次,高點後第 {n} 天只亮 A 一顆;同時亮兩顆是第 {r00["two_day"]} 天,那時才跌 {-r00["two_dd"]:.0f}%,後面還有 {-r00["two_more"]:.0f}%'),
        ("wn", "那一型的起點是訂單與營收反轉,不是銀行出事。信用燈亮的時候,是企業獲利已經變差之後"),
        ("wn", "要看那一型:/總經 頁的「🏭 半導體庫存循環燈」(IC 設計營收、存貨)和每月 10 日前公布的月營收"),
        ("wn", "這一次的借錢方有一大塊是私募信貸,<b>沒有每天公布的利差可以看</b>;只能看私募放款公司 ETF 和業者股價,這是這組燈的盲點")]))
    c_lim = card("⚠️ 這張海報的限制", checks([
        ("wn", "七顆燈的門檻是我看過歷史之後才定的,回測數字會比實際好看;樣本只有 11 次跌破 20%"),
        ("wn", "除了台幣那一顆,其他六顆都是美國的數據。台灣本土的金融壓力(銀行、壽險、票券)這裡沒有對應的燈"),
        ("wn", "FRED 的高收益債利差只給近三年,所以沒有放進回測,只列現值"),
        ("wn", "新聞那張卡讀的是兩家媒體的轉述,金融時報原文沒讀;消息來源是匿名人士"),
        ("wn", "個別公司 CDS 那張表是 11/17~19 的手抄快照,出自一份研究報告,不是資料商的原始報價;報告的圖表是圖片,我只讀到文字"),
        ("wn", "那份報告的擔保品估值用了作者自己的假設(違約回收四成、建物回收五成、一筆交易校準的溢價),數字是估算,不是成交價"),
        ("wn", "可轉債只抓了 2007/7~2009/1、歷次大盤低點前後各幾個月和今年 7 月以後,中間的年份是空的;當天沒成交的可轉債漲跌算 0,波動會偏低"),
        ("wn", "還沒接排程:數字是執行當下抓的,要更新得手動重跑"),
        ("wn", "這是歷史對照,不是預測,也不是買賣建議")]), extra_cls="risk")

    date = f"{now_tw():%Y%m%d}"
    html = shell_flow(
        title_html="<b>金融風暴預警</b>:七顆燈,現在亮幾顆",
        subtitle=(f'高點後第 {n} 個交易日、最深 {pct(cur["dd"])},七顆信用與資金面的燈現在亮 {len(on_now)} 顆(2007 年同一天亮 {len(r07["on"])} 顆)。'
                  f'歷史上最後跌四成以上的 4 次,都在高點後 {max(r["two_day"] for r in deep2)} 個交易日內同時亮了兩顆;真正有預警力的只有「金融情勢轉緊」和「台幣急貶」。'
                  f'但七顆燈看的是市場平均:個別 AI 公司的 CDS 已有 {n_over} 家是垃圾級的價格,這一層燈看不到'),
        brand="熊市對照",
        blocks=[("wide", row([c_board, c_sum], "21")),
                ("wide", card("燈什麼時候亮過:1997 年到現在", timeline(s, lit, eps)
                              + '<div class="note">上半:加權指數比一年內最高收盤低多少。下半:每顆燈亮著的期間。滑鼠移到色塊上看日期。</div>', "●加權指數收盤價+FRED")),
                ("wide", row([c_swap + c_burry, c_chain])), ("wide", row([c_dc, c_odm])), ("wide", c_cb), ("wide", c_wide),
                ("wide", c_eps), c_stat, c_cnt, c_seq, c_px, c_news, c_tw, c_tech, c_lim],
        footer=(f"{date[:4]}/{date[4:6]}/{date[6:]} · 加權指數到 {lastd.month}/{lastd.day} 收盤 {last:,.0f};美國數據 FRED(BAA10Y、NFCI、STLFSI4、VIXCLS、DRTSCILM、DEXTAUS、SAHMREALTIME 等)、"
                "Yahoo Finance;●=原始數據或讀過報導 ?=沒查到 · 歷史對照,非預測、非投資建議"),
        kind="event")
    p = save_poster("金融風暴預警", date, html)
    print("day", n, "now lit", on_now, "2007 same day", r07["on"], "2000", r00["on"], "near", near, round(gap[near], 2))
    return str(p)


if __name__ == "__main__":
    print(main())
