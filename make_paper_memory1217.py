# -*- coding: utf-8 -*-
"""財經報:記憶體專刊 2026/12/17 —— 現貨先跌了,合約還在漲。

景氣循環專刊②。版式與寫法同 make_paper_passive1217.py:
物理(為什麼這樣定價)→ 供給與各方說法 → 全鏈體檢 → 會計 → 股價反映什麼 → 事前寫下要對的答案。
全鏈體檢表、存貨表、南亞科情境表由本機資料即時算,其餘敘述是查證後手寫。
只讀本機檔案,不連網、不推播。
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

import make_paper_passive1217 as P
from make_paper_passive1217 import _sg, _cls, CAT_CLS

ROOT = Path(__file__).parent
DATA = ROOT / "data"
DATE = "20261217"

# 站別、代號(名稱一律讀 stock_list.csv;角色是照各公司主要產品歸的)
CHAIN = [("①原廠", "2408", "DRAM,DDR4/DDR3 為主"), ("①原廠", "2344", "利基 DRAM+NOR+SLC NAND"),
         ("①原廠", "2337", "NOR+SLC NAND"), ("①原廠", "6770", "記憶體/邏輯代工"),
         ("②設計", "3006", "利基 DRAM 設計"), ("②設計", "5351", "利基 DRAM 設計"),
         ("②設計", "6531", "利基記憶體設計"),
         ("③控制 IC", "8299", "NAND 控制 IC+模組"),
         ("④模組", "3260", "模組"), ("④模組", "4967", "模組"), ("④模組", "2451", "模組"),
         ("④模組", "8271", "模組"), ("④模組", "4973", "模組"), ("④模組", "5289", "工控模組"),
         ("④模組", "8088", "模組"),
         ("⑤封測", "6239", "記憶體封測"), ("⑤封測", "8110", "記憶體封測"), ("⑤封測", "8131", "記憶體封測")]
MODULE = ["8299", "3260", "4967", "2451", "8271", "4973"]      # 存貨表(有資產負債表的)


def _fund(code: str, kind: str):
    p = DATA / "fundamentals" / f"{code}_TaiwanStock{kind}.json"
    if not p.exists():
        return None
    j = json.loads(p.read_text(encoding="utf-8"))
    d = j["data"] if isinstance(j, dict) and "data" in j else j
    return pd.DataFrame(d).pivot_table(index="date", columns="type", values="value", aggfunc="first").sort_index()


def extra_rows(df: pd.DataFrame) -> pd.DataFrame:
    """每檔補上:毛利率季變動、營收月增、存貨(億/天數/占淨值/每股)、現金與借款每股。"""
    rev = pd.read_csv(DATA / "_rev_history.csv", dtype={"code": str})
    fin = pd.read_csv(DATA / "bulk_fin" / "fin_q_all.csv.gz", dtype={"code": str})
    out = []
    for c in df.代號:
        f = fin[fin.code == c].sort_values("季度")
        gm = f["毛利率%"]
        r = rev[rev.code == c].sort_values("ym")
        d = dict(代號=c, GM季差=float(gm.iloc[-1] - gm.iloc[-2]), GM上季差=float(gm.iloc[-2] - gm.iloc[-3]),
                 GM上季=float(gm.iloc[-2]), GM兩季前=float(gm.iloc[-3]),
                 月增=float(r.rev.iloc[-1] / r.rev.iloc[-2] - 1) * 100, EPS季=float(f.EPS.iloc[-1]))
        bs = _fund(c, "BalanceSheet")
        if bs is not None and "Inventories" in bs.columns:
            qd = str(f["季度"].iloc[-1])[:10]
            if qd in bs.index:
                b = bs.loc[qd]
                cogs = lambda k: float(f["營收(億)"].iloc[k] * (1 - f["毛利率%"].iloc[k] / 100)) * 1e8
                sh = float(b["OrdinaryShare"]) / 10
                eq = float(b.get("EquityAttributableToOwnersOfParent", b.get("Equity")))
                debt = sum(float(b[k]) for k in ("ShorttermBorrowings", "LongtermBorrowings", "BondsPayable",
                                                 "CurrentPortionOfLongtermBorrowings")
                           if k in b.index and b[k] == b[k])
                inv = float(b["Inventories"])
                qy = str(f["季度"].iloc[-5])[:10]
                inv_ly = float(bs.loc[qy, "Inventories"]) if qy in bs.index else np.nan
                d.update(存貨=inv / 1e8, 存貨去年=inv_ly / 1e8, 天=inv / cogs(-1) * 91,
                         天去年=(inv_ly / cogs(-5) * 91 if inv_ly == inv_ly else np.nan),
                         存貨淨值=inv / eq * 100, 存貨每股=inv / sh, 現金每股=float(b["CashAndCashEquivalents"]) / sh,
                         借款每股=debt / sh, 每股淨值=eq / sh, 股數=sh / 1e8)
        out.append(d)
    return df.merge(pd.DataFrame(out), on="代號", how="left")


def table_html(df: pd.DataFrame) -> str:
    h = ("<table><tr><th>站|公司</th><th>收盤</th><th>距今年高點</th><th>11 月營收年增(月增)</th>"
         "<th>比今年最高月</th><th>Q3 毛利率(比上季)</th><th>存貨天數(去年)</th>"
         "<th>存貨÷淨值</th><th>本益比*</th><th>營收分類</th></tr>")
    for r in df.itertuples():
        ma = "▲" if r.上MA20 else "▽"
        days = "—" if r.天 != r.天 else f"{r.天:.0f}({r.天去年:.0f})"
        ie = "—" if r.存貨淨值 != r.存貨淨值 else f"{r.存貨淨值:.0f}%"
        h += (f"<tr><td>{r.站}|<b>{r.名稱} {r.代號}</b><br><span style='color:#8d8272;font-size:13px'>{r.角色}</span></td>"
              f"<td class='num'>{r.收:,.1f} {ma}</td>"
              f"<td class='num hl'>{_sg(r.距高)}</td>"
              f"<td class='num{_cls(r.月增, 0.5, -0.5)}'>{_sg(r.yoy)}({_sg(r.月增)})</td>"
              f"<td class='num{_cls(r.距峰, -0.5, -10)}'>{'創高' if r.距峰 > -0.5 else _sg(r.距峰) + '(' + r.峰月 + ' 月)'}</td>"
              f"<td class='num{_cls(r.GM季差, 0.5, -0.5)}'>{r.GM:.1f}%({_sg(r.GM季差, 1, '')})</td>"
              f"<td class='num{_cls(1 - r.天 / r.天去年, 0.2, -0.2) if r.天 == r.天 else ''}'>{days}</td>"
              f"<td class='num{' hl' if r.存貨淨值 == r.存貨淨值 and r.存貨淨值 >= 90 else ''}'>{ie}</td>"
              f"<td class='num'>{_sg(r.PE, 1, '', plus=False)}</td>"
              f"<td class='{CAT_CLS[r.分類]}'>{r.分類}</td></tr>")
    return h + "</table>"


def nanya_scen(q, shares: float, px: float):
    """南亞科:出貨量、成本、費用都不變,只動價格。回傳 [(價格變動, 毛利率, 季EPS, 年化EPS, 本益比)]。"""
    rev = float(q["營收(億)"])
    cogs = rev * (1 - q["毛利率%"] / 100)
    opex = rev * (q["毛利率%"] - q["營益率%"]) / 100
    k = q["淨利率%"] / q["營益率%"]                       # 營業利益 → 稅後淨利
    rows = []
    for x in (0, -20, -35, -50, -65, -72):
        r2 = rev * (1 + x / 100)
        eps = (r2 - cogs - opex) * k / shares
        rows.append((x, (1 - cogs / r2) * 100, eps, eps * 4, px / (eps * 4)))
    return rows, rev, cogs


def build() -> Path:
    from newspaper import shell, save_issue

    df = extra_rows(P.build_rows(CHAIN))
    n = len(df)
    g = lambda code: df[df.代號 == code].iloc[0]
    nan_, win, mxi, phi, ada, tgp, trs = (g(c) for c in ("2408", "2344", "2337", "8299", "3260", "4967", "2451"))
    cnt = lambda k: int((df.分類 == k).sum())
    n_hi, n_near, n_back, n_neg = cnt("營收創今年新高"), cnt("離高峰 10% 內"), cnt("已回落"), cnt("年減")
    n20, n60 = int(df.上MA20.sum()), int(df.上MA60.sum())
    n_newlow = int(df.低日.isin(["12/15", "12/16"]).sum())
    names = lambda m: "、".join(df[m].名稱)
    dmin, dmax = df.距高.max(), df.距高.min()
    mod = df[df.站 == "④模組"]
    limit_up = names(df.今日 >= 9.5)
    gm_dn = names(df.GM季差 < -0.5)
    inv_big = df[df.存貨淨值 >= 90]
    pe_lo, pe_hi = df[df.站.isin(["①原廠", "③控制 IC", "④模組"]) & (df.PE < 10)].PE.agg(["min", "max"])

    # 南亞科:月營收、情境、這一輪漲幅
    rev = pd.read_csv(DATA / "_rev_history.csv", dtype={"code": str})
    r = rev[(rev.code == "2408") & (rev.ym >= "2026-06")].sort_values("ym")
    mom = [(str(a)[-2:], b / 1e5, (b / pb - 1) * 100) for a, b, pb in zip(r.ym[1:], r.rev[1:], r.rev[:-1])]
    mom_html = "".join(f"<td class='num'>{int(m)} 月<br>{v:,.0f} 億<br><b>{_sg(c)}</b></td>" for m, v, c in mom)
    fin = pd.read_csv(DATA / "bulk_fin" / "fin_q_all.csv.gz", dtype={"code": str})
    fq = fin[fin.code == "2408"].sort_values("季度")
    q3 = fq.iloc[-1]
    px = nan_.收
    scen, rev_q, cogs_q = nanya_scen(q3, nan_.股數, px)
    eps_q = scen[0][2]
    lab = {0: "維持第三季", -20: "跌 20%", -35: "跌 35%", -50: "跌 50%(腰斬)", -65: "跌 65%",
           -72: "跌 72%(毛利率回到上一輪高峰 49%)"}
    scen_html = "".join(
        f"<tr><td>{lab[x]}</td><td class='num'>{gm:.0f}%</td><td class='num'>{e:.1f} 元</td>"
        f"<td class='num'>{ey:.0f} 元</td><td class='num'>{pe:.1f} 倍</td></tr>" for x, gm, e, ey, pe in scen)
    dep_lo, dep_hi = 3466 / 8, 3466 / 5                         # 新廠折舊:我的假設,5–8 年攤
    r50 = rev_q * 0.5
    gm50_lo, gm50_hi = (1 - (cogs_q + dep_hi / 4) / r50) * 100, (1 - (cogs_q + dep_lo / 4) / r50) * 100
    cf = _fund("2408", "CashFlowsStatement")
    dep9 = float(cf["Depreciation"].iloc[-1]) / 1e8          # 現金流量表是年初累計,最新一筆=前三季
    capex9 = abs(float(cf["PropertyAndPlantAndEquipment"].iloc[-1])) / 1e8
    d = P._price("2408")
    lo25 = float(d.loc["2025-01-01":"2026-08-28", "low"].min())
    hi26 = float(d.loc["2026-01-01":, "high"].max())
    gm_low = float(fq[fq["季度"].astype(str).str.startswith("2025-06")]["毛利率%"].iloc[0])
    q3ly = float(fq["營收(億)"].iloc[-5])
    t_lo, t_hi = df.今日.min(), df.今日.max()

    inv_html = ""
    for c in MODULE:
        m = g(c)
        inv_html += (f"<tr><td><b>{m.名稱}</b></td><td class='num'>{m.存貨:,.0f}</td><td class='num'>{m.存貨去年:,.0f}</td>"
                     f"<td class='num{' hl' if m.存貨淨值 >= 90 else ''}'>{m.存貨淨值:.0f}%</td>"
                     f"<td class='num'>{m.天:.0f} 天</td><td class='num'>{m.借款每股:.0f} 元</td>"
                     f"<td class='num hl'>{m.存貨每股 * 0.1:.1f} 元</td><td class='num'>{m.EPS季:.1f} 元</td></tr>")

    T = (f"<b>記憶體</b> {n} 檔距今年高點 <span class='num'>{_sg(dmin)}〜{_sg(dmax)}</span>"
         f"·站上月線 <b>{n20}</b> 檔、站上季線 <b>{n60}</b> 檔"
         f"|11 月營收:創今年新高 <span class='up'>{n_hi}</span> 檔·已回落 {n_back} 檔"
         "|NAND 512Gb 晶圓現貨自 3/9 高點 −56.5%,比合約價低 58.8%"
         f"|南亞科第三季毛利率 {nan_.GM:.1f}%·本益比 {nan_.PE:.1f} 倍"
         f"|12/17 華邦電 <span class='up'>{_sg(win.今日, 1)}</span>·創見 <span class='up'>{_sg(trs.今日, 1)}</span>"
         f"·南亞科 <span class='up'>{_sg(nan_.今日, 1)}</span>(大盤 +3.8%)")

    A1 = f"""<div class="sect" id="0"><div class="slabel"><span class="tag">A1</span><h2>頭版</h2>
<span class="src">資料到 {nan_.資料日}|月營收到 11 月、季報到第三季</span></div>
<div class="head1">現貨先跌了 合約還在漲</div>
<div class="deck">記憶體族群今年 5 到 9 月陸續見頂,到現在 {n} 檔離高點 {_sg(dmin)}〜{_sg(dmax)},站上季線的只有 {n60} 檔。奇怪的是本益比:原廠、控制 IC、模組這三站多數只有 {pe_lo:.0f}–{pe_hi:.0f} 倍。這期只回答一題:<b>本益比四倍,市場在賭獲利會掉多少?</b>答案要分三層看——賣合約價的原廠,毛利率還在升,但每季升得更少;賣現貨價的模組廠,毛利率已經掉了,手上的存貨比公司淨值還大;封測賺的是量,不在這場價格戰裡。</div>
<div class="byline">本報整理|寫法:先講記憶體為什麼這樣定價,再講誰說了什麼,再看全鏈數字,最後回到財報和股價。景氣循環專刊第二期(第一期:被動元件)。</div>
<div class="cols2"><div>
<p class="dropcap">先講一個數字。南亞科收盤 {px:,.1f} 元,第三季一季就賺 {eps_q:.1f} 元,乘四是 {eps_q * 4:.0f} 元,<span class="hl">本益比 {px / (eps_q * 4):.1f} 倍</span>。一檔股票的本益比只有三倍,意思只有一個:市場不相信這個獲利撐得住。所以該問的不是「便不便宜」,是「獲利會掉多少、多快」。</p>
<p>記憶體的價格分三段走:<b>現貨價先動,合約價晚一到兩季跟上,財報再晚一季</b>。現在兩種記憶體走到不同的位置。<b>NAND(快閃)已經走到第二段</b>:512Gb 晶圓現貨價從 3/9 高點 23.13 美元跌到 10.07 美元(−56.5%),12/7 那一週單週跌 20%;現貨比合約價(24.45 美元)低了 58.8%。TrendForce 說 11 月 NAND 晶圓合約價第一次全產品線下跌,2027 年第一季合約估跌 0–5%。<b>DRAM 還在第一段的尾巴</b>:DDR4 現貨仍比合約高(每 GB 42 對 28 美元),合約還有得追;但 16Gb DDR4 現貨已經從約 93 美元回到 72 美元,TrendForce 估 2027 年合約漲幅逐季縮小、下半年可能持平。</p>
<p>本機的數字對得上這個順序。{n} 檔裡,11 月營收創今年新高的有 <b>{n_hi}</b> 檔({names(df.分類 == "營收創今年新高")}),多數是原廠和封測;已經比今年最高月少一成以上的有 <b>{n_back}</b> 檔({names(df.分類 == "已回落")}),模組廠幾乎全在這裡。南亞科 11 月營收 {mom[-1][1]:,.0f} 億還在創高,但月增只有 {_sg(mom[-1][2], 1)};7 月換新合約那個月是 {_sg(mom[0][2])}。</p>
<p>所以這期的判定是:<b>問題不是「循環結束了沒」,是「走到哪一段」</b>。NAND 這邊現貨、合約都轉頭了;DRAM 這邊合約還在漲,只是買方不追了。新產能要 2028 年才真的開出來(A3),所以 2027 年比較像「漲不動」,不像 2022 年那種崩跌——但股價看的是 2028 年,而且已經有人在算了。</p>
</div><div class="sidebar"><h3>三十秒看懂本期</h3>
<div class="kv"><div class="k">發生什麼</div><div class="v">{n} 檔距今年高點 {_sg(dmin)}〜{_sg(dmax)};{n60} 檔站上季線;{n_newlow} 檔 12/15–16 才創高點以來新低</div></div>
<div class="kv"><div class="k">價格走到哪</div><div class="v">NAND:現貨、合約都轉跌。DRAM:合約還漲,漲幅縮小,現貨開始鬆</div></div>
<div class="kv"><div class="k">原廠</div><div class="v">南亞科毛利率 {nan_.GM兩季前:.0f}% → {nan_.GM上季:.0f}% → {nan_.GM:.0f}%,每季多升的幅度減半</div></div>
<div class="kv"><div class="k">模組廠</div><div class="v">威剛毛利率 {ada.GM兩季前:.0f}% → {ada.GM上季:.0f}% → {ada.GM:.0f}%;存貨是淨值的 {ada.存貨淨值:.0f}%</div></div>
<div class="kv"><div class="k">新產能</div><div class="v">南亞科新廠、三星 P5 的主要產出都在 2028 年以後;高盛已估 2028 年通用 DRAM 價可能跌 20%</div></div>
<div class="kv"><div class="k">下一個答案</div><div class="v">1/10 前的 12 月營收:南亞科出貨量持平,月增率幾乎就是合約價漲幅</div></div>
</div></div></div>"""

    A2 = f"""<div class="sect" id="1"><div class="slabel"><span class="tag">A2</span><h2>記憶體為什麼這樣定價</h2>
<span class="src">來源與查證狀態列在 A8 最下面</span></div>
<div class="head1" style="font-size:28px">缺 2% 營收變七倍 反過來也一樣快</div>
<div class="card"><h4>① 標準品,兩邊都沒有彈性</h4>
同一個規格的記憶體,誰做的都能換著用,所以價格不是看平均成本,是看<b>最後一批貨有沒有人搶</b>。供給這邊,蓋一座廠要兩三年,今年想多做也做不出來;需求這邊,一台伺服器該插幾條就是幾條,貴了也不能少插。兩邊都硬,所以只要缺一點點,價格就能翻好幾倍。<br>
這一輪的數字:TrendForce 7 月估 2026 年 DRAM 的供需缺口只有 <b>1–2%</b>。就這 1–2%,讓南亞科的毛利率從 2025 年第二季的 −{abs(gm_low):.0f}%(賣一顆賠一顆)變成 2026 年第三季的 {nan_.GM:.0f}%,單季營收一年變成 {rev_q / q3ly:.1f} 倍({q3ly:,.0f} 億 → {rev_q:,.0f} 億),股價從 2025 年低點到今年高點漲了約 {hi26 / lo25:.0f} 倍。<b>反過來也一樣快。</b>高盛估 DRAM 缺貨率從 2027 年的 5.1% 縮到 2028 年的 1.2%,光是「沒那麼缺」,它就估通用 DRAM 價格可能跌 20%。</div>
<div class="card"><h4>② 這次缺貨的來源:HBM 一個位元吃三倍晶圓</h4>
AI 伺服器用的 HBM(高頻寬記憶體)和一般 DRAM 是<b>同一批晶圓廠</b>做的。三星的說法:HBM 每個位元耗掉的晶圓面積大約是一般 DRAM 的 3 倍;HBM 占全球 DRAM 晶圓產能現在約 20%,2027 年接近 30%。三大廠把產線挪去做 HBM 和 DDR5,舊規格的 DDR4 就沒人做了。<br>
台廠吃到的就是這一塊。美銀整理的數字:南亞科每 GB 平均賣 <b>22.42 美元</b>,比全球平均 15.76 美元貴 42%,三星、SK 海力士大約 17 美元。<b>舊規格賣得比新規格貴</b>,這在正常年份不會發生。它成立的前提是「大廠不回頭做、也沒有別人補上」——A3 會講到誰可能補上。</div>
<div class="card"><h4>③ DRAM 和 NAND 現在是兩條路</h4>
<table><tr><th></th><th>DRAM</th><th>NAND(快閃)</th></tr>
<tr><td>2027 供給</td><td>被 HBM 排擠;新廠多在 2027 下半年才投片,產出在 2028</td><td>位元供給估年增 25–30%;資本支出年增約 27%</td></tr>
<tr><td>2027 需求</td><td>中國雲端業者砍了長約以外的量,但北美雲端業者接走</td><td>中國雲端業者砍企業級 SSD 訂單,砍的量比北美加的多</td></tr>
<tr><td>合約價</td><td>2026 第四季估 +10–15%;之後漲幅逐季縮小,2027 下半年可能持平</td><td>2026 第四季漲幅下修到 +8–13%;2027 第一季 −0〜5%,第二季起全面下行</td></tr>
<tr><td>現貨對合約</td><td>現貨還比合約高(DDR4 每 GB 42 對 28 美元)</td><td class="hl">現貨比合約低 58.8%</td></tr>
<tr><td>2027 產值(TrendForce 11/25 下修後)</td><td>年增 69%</td><td>年增 29%</td></tr>
<tr><td>台股誰比較相關</td><td>南亞科、華邦電、晶豪科、鈺創</td><td>群聯、旺宏;模組廠兩邊都賣</td></tr></table>
現貨比合約低這麼多,代表合約價還要往下追;現貨比合約高,代表合約還有得漲。<b>同樣叫記憶體,兩邊現在差一整段。</b>最下面那一列的歸類是我照各公司主要產品分的,不是公司公布的營收占比。</div></div>"""

    A3 = f"""<div class="sect" id="2"><div class="slabel"><span class="tag">A3</span><h2>新產能什麼時候到|誰說了什麼</h2>
<span class="src">TrendForce、美銀、Omdia、南亞科法說、今周刊</span></div>
<div class="head1" style="font-size:28px">新產能 2028 才到 但 2028 已經有人在算</div>
<table><tr><th>誰</th><th>說了什麼</th><th>日期</th></tr>
<tr><td><b>TrendForce</b></td><td>NAND:11 月晶圓合約價首次全產品線下跌;12/7 當週 512Gb 現貨單週跌 20.46%、三週累計約 32%,短期內不太可能止穩;2027 第一季合約 −0〜5%。DRAM:合約漲幅逐季收斂,下半年可能持平;買方在做年底盤點,沒有補貨動力</td><td>11/19、11/25、12/9</td></tr>
<tr><td><b>美銀</b>(鉅亨號轉述)</td><td>NAND 現貨自 3/9 高點跌 56.5%;未來三到四季部分現貨可能再跌四到五成。但仍看好原廠:企業級 SSD 占 NAND 需求一半以上,2027 上半年企業級合約可能還漲。<b>售價跌 20%,出貨量要多 25% 才能維持營收</b></td><td>12/13</td></tr>
<tr><td><b>Omdia、高盛</b></td><td>2027 年全球 DRAM 設備投資 1,531 億美元;三星 535 億(年增 57%)、SK 海力士 400 億、美光 350 億。三星月投片 75 萬片 → 2027 年底 85 萬片;P5 廠 2028–2029 年分階段啟用。高盛:缺貨率 5.1% → 1.2%(2028),通用 DRAM 價可能跌 20%;Omdia:2028 年 DRAM 均價 −8.4%</td><td>12/15</td></tr>
<tr><td><b>南亞科</b></td><td>第三季均價季增六成以上、出貨量季減中個位數;低價長約 6 月到期,7 月起改新約;第四季價格「仍有上漲空間」。位元出貨到 2027 下半年新廠產出前大致持平。資本支出 2026 年上限 697 億、2026–2029 年不超過 3,466 億;新廠 2027 第一季裝機、下半年投片、2028 年月產 3 萬片。<b>法說隔天股價跌逾 7%</b></td><td>10/12</td></tr>
<tr><td><b>長鑫</b>(賽亞調研、KB 證券)</td><td>DRAM 月產能 14 萬片(2024 年初)→ 29 萬片(2026 年初)→ 2026 年底 30–35 萬片 → 2028 年規劃 50 萬片;最快 2027 年總產能超過美光。南亞科也會往 DDR5 走,未來產品線會和長鑫重疊</td><td>9/29、10/25</td></tr>
<tr><td><b>模組廠、買方</b></td><td>Yole 黃茂原:第二季末起陸續有人拋貨,中國模組廠最頻繁;2027 年「不可能像今年持續大漲」。旺宏盧志遠:年底前大家都會調整庫存。創見束崇萬:第三季毛利率會是未來的常態。瑞祺洪德富(買方):DDR4 年底可能小修,DDR5 仍緩升。宏碁陳俊聖(10 月):DDR4 和一般 DDR5 供給相當充裕,DDR4 已經降價</td><td>10/8、12/5</td></tr></table>
<div class="card"><h4>把六個說法疊起來</h4>
① <b>真正的新產能在 2028 年</b>:南亞科新廠 2028 年月產 3 萬片、三星 P5 是 2028–2029 年、美光新廠據報導是 2027 和 2028 年量產、華邦電高雄新廠 2030 年才有主要產出。2027 年三星投片只多 13%,還要先分給 HBM。所以 2027 年的 DRAM 比較不像「供給太多」的跌,像「買方不追」的漲不動。<br>
② <b>但循環的種子已經種下去了</b>:2027 年 1,531 億美元的設備投資,是在毛利率七、八成的時候決定的。本機查核也看得到:南亞科前三季資本支出 {capex9:,.0f} 億,是折舊的 <b>{capex9 / dep9:.1f} 倍</b>;華邦電 240 億,1.8 倍。(第一期被動元件那三家都還不到 1 倍。)高盛、Omdia 算的 2028 年跌價,就是這些產能開出來的那一年。<br>
③ <b>NAND 沒有緩衝</b>:供給年增 25–30%、最大的增量客戶(中國雲端業者)在砍單、現貨比合約低六成。美銀看好的是原廠的企業級產品,不是賣現貨的那一段。<br>
④ <b>買方和賣方講的不一樣</b>:宏碁 10 月說 DDR4 供給充裕、已經降價;南亞科同月說吃緊、還會漲。兩邊可能講的是不同市場(電腦用的現貨、對大客戶的合約),但這個落差本身就是該盯的:<b>循環反轉通常是買方先講</b>。<br>
⑤ <b>南亞科的溢價靠的是沒人做 DDR4</b>:長鑫 2028 年規劃 50 萬片,新產能主攻 DDR5 和 HBM,短期和南亞科錯開;但它現在的月產能大約是南亞科新廠的十倍,它往哪個規格放,決定那個規格的價格。</div></div>"""

    A4 = f"""<div class="sect" id="3"><div class="slabel"><span class="tag">A4</span><h2>全鏈體檢|五站 {n} 檔({nan_.資料日} 收盤)</h2>
<span class="src">▲站上月線 ▽月線下</span></div>
<div class="head1" style="font-size:28px">原廠營收還在創高 模組廠已經回頭</div>
{table_html(df)}
<p style="color:#8d8272;font-size:14px">*本益比=收盤÷(2026 前三季 EPS+第四季用第三季代)。存貨天數=存貨÷當季營業成本×91,括號是去年同季;比去年多兩成以上標紅、少兩成以上標綠。營收分類規則:11 月是今年最高=創高;比最高月少 10% 以內/以上;年增率為負=年減。「—」=本機沒有這檔的資產負債表。南亞科本機季報 EPS(25.90)和公司公布(25.4)略有出入,表內用本機數字。品安單月營收只有 1–7 億、起伏很大,月增 +302% 不代表趨勢。</p>
<p>讀法:①<b>這張表要一站一站看</b>。原廠四檔 11 月營收都還在年增 100% 以上;模組七檔裡有 {int((mod.分類 == "已回落").sum())} 檔已經比今年最高月少一成以上,{tgp.名稱}比 3 月高峰少了 {abs(tgp.距峰):.0f}%。②<b>毛利率第三季比第二季倒退的</b>是{gm_dn}——除了群聯,全是模組廠;原廠和設計公司都還在升。③<b>存貨÷淨值超過九成的</b>有{names(df.存貨淨值 >= 90)}。這幾家手上的貨比股東權益還多或差不多,價格每動一成,淨值就動一成上下(A5)。原廠正好相反:南亞科存貨只有淨值的 {nan_.存貨淨值:.0f}%,存貨天數從去年 {nan_.天去年:.0f} 天降到 {nan_.天:.0f} 天——貨是被搶走的。④<b>本益比</b>:賣記憶體的三站大多 2–5 倍,封測 10–15 倍。封測沒有跟著漲價賺到暴利(力成毛利率 {g('6239').GM:.0f}%),所以市場也沒有把它當成會崩的獲利來打折。⑤12/17 整個族群漲 {t_lo:.0f}–{t_hi:.0f}%,同一天大盤漲 3.8%,只有接近漲停的{limit_up}算明顯強過大盤;當天的原因我沒查到可靠報導,不亂歸因。</p></div>"""

    A5 = f"""<div class="sect" id="4"><div class="slabel"><span class="tag">A5</span><h2>回到會計的世界</h2>
<span class="src">本機財報(到 2026 第三季)</span></div>
<div class="head1" style="font-size:28px">模組廠看存貨 原廠看價格和新廠折舊</div>
<div class="card"><h4>① 模組廠:今年的毛利是低價庫存給的,現在庫存換成高價的了</h4>
模組廠的生意是買顆粒、組成成品賣。價格上漲時,手上便宜買的貨照新價格賣,毛利率就衝高:威剛 2025 年第三季 22.8%,2026 年第一季 {ada.GM兩季前:.1f}%。便宜的貨賣完之後,新貨是用漲過的價格買的,毛利率就回頭:威剛第二季 {ada.GM上季:.1f}%、第三季 {ada.GM:.1f}%;創見 {trs.GM上季:.0f}% → {trs.GM:.1f}%,董事長說這是未來的常態。<br>
問題在於這一年大家都在囤貨:
<table><tr><th></th><th>存貨(億)</th><th>去年同季</th><th>存貨÷淨值</th><th>存貨天數</th><th>借款每股</th><th>存貨每跌 10%=每股</th><th>Q3 單季 EPS</th></tr>{inv_html}</table>
威剛的存貨一年變成 {ada.存貨 / ada.存貨去年:.1f} 倍,群聯 {phi.存貨 / phi.存貨去年:.1f} 倍,而且是借錢囤的(威剛借款每股 {ada.借款每股:.0f} 元,比現金 {ada.現金每股:.0f} 元多)。存貨要用「成本和市價取低的」入帳,市價跌破成本就要認跌價損失。<b>右邊數來第二欄是純算術</b>:手上的貨如果要打九折,每股少多少。群聯是 {phi.存貨每股 * 0.1:.0f} 元,超過它第三季三分之一的獲利。<br>
<span style="color:#8d8272">要打多少折我不知道,這張表不是預測。模組廠的貨不全賣現貨價(工控、企業級走合約),NAND 現貨比合約低六成不等於存貨要打六折。能確定的只有方向:這些公司的獲利對價格的敏感度,比原廠大,而且已經開始往下。答案在 2–3 月公布的第四季財報(存貨跌價損失那一行)。</span></div>
<div class="card"><h4>② 南亞科:營收月增率就是合約價</h4>
公司說到 2027 下半年新廠產出之前,位元出貨量大致持平。量不變,營收的變化就幾乎全是價格:
<table><tr>{mom_html}</tr></table>
7 月那一跳是舊的低價長約到期、換新約。之後每個月只多 1–3%。<b>這是全市場最即時的 DDR4 合約價指標,每月 10 日前公布</b>;它轉成負的那個月,就是南亞科的合約價開始跌的月份。毛利率也是同一個樣子:{nan_.GM兩季前:.0f}% → {nan_.GM上季:.0f}% → {nan_.GM:.0f}%,第二季多升 {nan_.GM上季差:.1f} 個百分點,第三季多升 {nan_.GM季差:.1f} 個。</div>
<div class="card"><h4>③ 南亞科:價格要跌多少,獲利才會難看</h4>
<p style="color:#8d8272;font-size:14px">以第三季為基礎(營收 {rev_q:,.0f} 億、營業成本 {cogs_q:,.0f} 億、股本 {nan_.股數:.1f} 億股),假設出貨量、成本、費用都不變,只動價格。這是算術,不是預測。</p>
<table><tr><th>平均售價</th><th>毛利率</th><th>單季 EPS</th><th>年化 EPS</th><th>{px:,.1f} 元的本益比</th></tr>{scen_html}</table>
成本只占售價的 {100 - nan_.GM:.0f}%,所以<b>價格腰斬,毛利率還有七成</b>;要跌 72%,毛利率才回到上一輪(2021 年)高峰的 49%。拿 {px:,.1f} 元對這張表:價格不跌是 {scen[0][4]:.0f} 倍,腰斬是 {scen[3][4]:.0f} 倍,跌 65% 是 {scen[4][4]:.0f} 倍。帳上現金每股 {nan_.現金每股:.0f} 元、借款每股 {nan_.借款每股:.0f} 元,每股淨值 {nan_.每股淨值:.0f} 元,股價是淨值的 {px / nan_.每股淨值:.1f} 倍。</div>
<div class="card"><h4>④ 但成本不會不變:新廠折舊</h4>
2026–2029 年資本支出上限 3,466 億。現在一年折舊大約 {dep9 / 3 * 4:.0f} 億(前三季 {dep9:.0f} 億)。3,466 億如果分 5–8 年攤(這是我的假設,公司沒講),<b>每年多 {dep_lo:,.0f}–{dep_hi:,.0f} 億折舊</b>,等於每季成本從 {cogs_q:,.0f} 億變成 {cogs_q + dep_lo / 4:,.0f}–{cogs_q + dep_hi / 4:,.0f} 億。把它放進上表「價格腰斬」那一列,毛利率就不是 71%,是 {gm50_lo:.0f}–{gm50_hi:.0f}%(新廠的產出也會增加營收,這裡沒算,所以是偏保守的算法)。<br>
重點是時間:<b>折舊從 2028 年開始大量出現,那也是三星、美光、長鑫新產能到位、高盛估價格轉跌的同一年。</b>這是記憶體循環每一輪的結構:在毛利率最高的時候決定蓋廠,廠蓋好的時候價格已經回頭。南亞科這次的不同是帳上有 2,900 億現金、不用借錢蓋。</div></div>"""

    A6 = f"""<div class="sect" id="5"><div class="slabel"><span class="tag">A6</span><h2>股價現在在反映什麼</h2>
<span class="src">上一輪時間表=本機日線與季報</span></div>
<div class="head1" style="font-size:28px">上一輪:股價見頂後 公司又賺了五季</div>
<table><tr><th>南亞科</th><th>上一輪(2021–2022)</th><th>這一輪(2026)</th></tr>
<tr><td>股價高點</td><td>2021/4/9</td><td>{nan_.高日}</td></tr>
<tr><td>月營收高峰</td><td>2021 年 8 月(晚 4 個月)</td><td>11 月還在創高(已晚 3 個月)</td></tr>
<tr><td>單季 EPS 高峰</td><td>2021 第三季 2.44 元</td><td>第三季 {eps_q:.1f} 元,第四季還沒公布</td></tr>
<tr><td>毛利率高峰</td><td>2021 第四季 49.4%,之後三季都在 44% 以上</td><td>第三季 {nan_.GM:.1f}%</td></tr>
<tr><td>毛利率明顯下滑</td><td>2022 第三季 32.6%(股價高點後約一年半)</td><td>—</td></tr>
<tr><td>轉虧</td><td>2022 第四季</td><td>—</td></tr>
<tr><td>股價低點</td><td>2022/9/27,從高點 −53%</td><td>目前 {_sg(nan_.距高)}(低點 {nan_.低日})</td></tr></table>
<div class="card"><h4>三句話讀這張表</h4>
① <b>股價比獲利早很多</b>。上一輪股價 2021 年 4 月見頂,公司從那一季起連續五季每季賺 2 元以上,股價照樣一路跌了 53%。「獲利還在高檔」擋不住股價跌;反過來,股價跌也不代表獲利馬上掉。<br>
② <b>股價低點也比獲利低點早</b>。上一輪股價 2022 年 9 月見底,那時毛利率才剛開始掉(32.6%),公司後面還虧了一年以上。市場買的是「再壞也就這樣」,不是等財報轉好。<br>
③ <b>這一輪的跌幅已經接近前兩輪整段的跌幅</b>(2018 年 −56%、2021–2022 年 −53%,這次 {_sg(nan_.距高)}),但獲利還沒開始掉。可以讀成兩種:市場這次反應得比較早;或者這次的獲利離正常水準太遠(毛利率 86% 對上一輪高峰 49%),要回去的路更長。<b>兩種讀法現在的資料都不能排除</b>,A7 的數字就是用來分辨的。</div>
<div class="card"><h4>族群的位置</h4>
原廠:南亞科 {nan_.PE:.1f} 倍、華邦電 {win.PE:.1f} 倍、旺宏 {mxi.PE:.1f} 倍,市場付的是「獲利會掉一半以上」的價錢。模組和控制 IC:群聯 {phi.PE:.1f} 倍、威剛 {ada.PE:.1f} 倍、十銓 {tgp.PE:.1f} 倍,比原廠更低——因為它們的毛利率已經在掉,而且有存貨要處理。<b>本益比越低的那一站,是市場認為獲利掉得越快的那一站</b>,這個排序和 A4 的營收、毛利率方向是一致的。{g('6531').名稱} {g('6531').PE:.0f} 倍是例外,它的營收主要不是跟著記憶體報價走,不適合放在一起比。</div></div>"""

    A7 = f"""<div class="sect" id="6"><div class="slabel"><span class="tag">A7</span><h2>事前寫下來|接下來要對的答案</h2></div>
<div class="head1" style="font-size:28px">六個數字 每一個都有日期</div>
<table><tr><th>什麼時候</th><th>看什麼</th><th>哪種結果代表還沒反轉</th><th>哪種結果代表要改判斷</th></tr>
<tr><td>12 月底–1 月初</td><td>TrendForce 2027 第一季合約價</td><td>一般型 DRAM 仍是季增;NAND 落在估的 −0〜5%</td><td>DRAM 持平或轉跌(比它估的「下半年持平」早兩季);NAND 跌幅超過 5%</td></tr>
<tr><td>1/10 前</td><td>12 月營收</td><td>南亞科月增仍是正的(10、11 月是 {_sg(mom[-2][2], 1)}、{_sg(mom[-1][2], 1)})</td><td>南亞科月減;群聯、威剛月減超過一成(11 月是 {_sg(phi.月增)}、{_sg(ada.月增)})</td></tr>
<tr><td>1 月中(日期看公告)</td><td>南亞科第四季法說</td><td>毛利率不低於 {nan_.GM:.1f}%;均價仍季增</td><td>毛利率季減;公司開始講客戶庫存或延後拉貨;2027 年資本支出再上修</td></tr>
<tr><td>2–3 月</td><td>模組廠第四季財報</td><td>毛利率止穩;存貨下降、沒有大額跌價損失</td><td>認列存貨跌價損失;威剛毛利率跌回 2025 年第三季的 22.8% 以下</td></tr>
<tr><td>3 月</td><td>存貨天數</td><td>群聯低於 {phi.天:.0f} 天、威剛低於 {ada.天:.0f} 天(有在消化)</td><td>天數再升(賣不掉);南亞科從 {nan_.天:.0f} 天回升(貨不再被搶)</td></tr>
<tr><td>2027 上半年</td><td>長鑫的產品配置、HBM 議價</td><td>長鑫新產能照說法放 DDR5 和 HBM;HBM 價格持穩</td><td>長鑫放量做 DDR4;HBM 降價(產線會回頭做一般 DRAM)</td></tr></table>
<div class="card"><h4>反方劇本</h4>
① <b>我講得太悲觀</b>:業界傳三大廠 2027 年 DRAM 和 HBM 產能已經全部分配完(公司沒有證實)。如果合約價 2027 年全年都不跌,南亞科一年賺 100 元上下,3–4 倍本益比就是錯的。TrendForce 的基本情境也只是「漲幅縮小」,不是跌。<br>
② <b>NAND 的跌傳到 DRAM</b>:模組廠缺現金時會連 DRAM 一起拋;DDR4 現貨如果跌破合約價,買方就有籌碼要求降合約價。16Gb DDR4 現貨已經從 93 美元回到 72 美元。<br>
③ <b>AI 資本支出放慢</b>:HBM 需求少了,三大廠的產線會回頭做一般 DRAM,排擠效應反過來。這是 A2 那個「3 倍晶圓」的反面。<br>
④ <b>溢價消失</b>:南亞科每 GB 比大廠貴四成,只要有人回頭供應 DDR4,這四成先不見,不需要等整體價格下跌。<br>
⑤ <b>大盤</b>:族群跌幅裡有一部分是 10 月以來大盤的系統性下跌;大盤再探底時,基本面好壞擋不住。</div></div>"""

    qa = [
        ("南亞科本益比只有三、四倍,代表什麼?", f"代表市場不相信現在的獲利撐得住。第三季單季賺 {eps_q:.1f} 元、年化約 {eps_q * 4:.0f} 元;該問的是獲利會掉多少、多快,不是便不便宜。"),
        ("記憶體價格的三段順序?", "現貨價先動,合約價晚一到兩季,財報再晚一季。"),
        ("NAND 和 DRAM 現在各走到哪一段?", "NAND:現貨自 3/9 高點跌 56.5%、比合約低 58.8%,11 月合約價首次全面下跌。DRAM:合約還在漲但漲幅縮小,現貨仍高於合約,16Gb DDR4 現貨從 93 回到 72 美元。"),
        ("為什麼只缺 1–2%,價格可以翻好幾倍?", "標準品、兩邊都沒彈性:蓋廠要兩三年,伺服器該插幾條就是幾條。價格由最後一批貨有沒有人搶決定。"),
        ("HBM 為什麼會讓 DDR4 缺貨?", "HBM 和一般 DRAM 用同一批晶圓廠,每位元耗用約 3 倍晶圓面積;占 DRAM 晶圓產能約 20% → 2027 年近 30%。大廠把產線挪走,舊規格沒人做。"),
        ("南亞科每 GB 賣得比三星貴,靠的是什麼?", "22.42 美元對全球平均 15.76 美元。靠的是大廠不回頭做 DDR4、也沒有別人補上。"),
        ("真正的新產能哪一年到?", "2028 年:南亞科新廠月產 3 萬片、三星 P5 2028–2029 年、美光新廠 2027–2028 年。高盛估 2028 年通用 DRAM 價可能跌 20%。"),
        ("模組廠今年的高毛利從哪來、為什麼回頭?", f"低價庫存照新價格賣。便宜貨賣完、新貨成本墊高,毛利率就回落:威剛 {ada.GM兩季前:.0f}% → {ada.GM:.0f}%。"),
        ("模組廠財報最該看哪個數字?", f"存貨對淨值的比例和第四季有沒有認跌價損失。威剛存貨是淨值的 {ada.存貨淨值:.0f}%,群聯 {phi.存貨淨值:.0f}%。"),
        ("南亞科的月營收為什麼可以當合約價指標?", f"公司說出貨量到 2027 下半年前大致持平,所以營收變化幾乎全是價格。11 月月增 {_sg(mom[-1][2], 1)},7 月換約時是 {_sg(mom[0][2])}。"),
        ("南亞科價格腰斬,毛利率剩多少?", f"成本只占售價 {100 - nan_.GM:.0f}%,腰斬後毛利率約 71%;要跌 72% 才回到 2021 年高峰的 49%。但新廠折舊(每年多 {dep_lo:,.0f}–{dep_hi:,.0f} 億,我的假設)會把這個數字往下拉。"),
        ("上一輪股價高點到獲利明顯下滑隔多久?", "2021/4 股價見頂,從那一季起連續五季每季仍賺 2 元以上,2022 第三季毛利率才明顯下滑;股價 2022/9 就見底,比轉虧還早。"),
    ]
    a = "style=\"color:#b8ad9c\""
    QA = ('<div class="sect" id="7"><div class="slabel"><span class="tag">A8</span>'
          '<h2>讀者測驗|十二題</h2></div>'
          + "".join(f"<details><summary>第{i + 1}題:{q}</summary><p>✅ {x}</p></details>"
                    for i, (q, x) in enumerate(qa))
          + f"""<div class="card"><h4>來源與查證狀態</h4>
✓=開過原文(查證代理逐頁讀);?=只有搜尋摘要或轉述<br>
✓ <a {a} href="https://technews.tw/2026/12/05/memory-prices-supply-chain-profits-turning-point/">模組廠獲利轉折、各家毛利率與說法(今周刊,科技新報轉載 12/5)</a><br>
✓ <a {a} href="https://hao.cnyes.com/post/282614">NAND 現貨單週跌 20.46%、TrendForce 12/9 報告(鉅亨號 12/11)</a> · ✓ <a {a} href="https://hao.cnyes.com/post/282874">512Gb 現貨跌 56.5%、美銀觀點與各項報價(鉅亨號 12/13)</a>:這兩篇是轉述研究報告,我沒看到報告原件<br>
✓ <a {a} href="https://iconnect007.com/article/152528/chinese-csp-demand-cuts-slow-memory-revenue-growth-outlook-for-2027/152525/aep">TrendForce:中國雲端業者砍單、2027 產值下修(11/25)</a> · ✓ <a {a} href="https://www.kitguru.net/components/memory/joao-silva/trendforce-forecasts-nand-flash-price-fall-starting-in-q1-2027/">TrendForce:NAND 2027 第一季起下跌(KitGuru 轉述 11/19 報告)</a> · ✓ <a {a} href="https://udn.com/news/story/7240/9660689">TrendForce 7 月展望:2026 年 DRAM 缺口 1–2%(經濟日報 7/30)</a><br>
✓ <a {a} href="https://finance.technews.tw/2026/12/15/samsungs-dram-equipment-investment-to-surge-57-by-2027/">Omdia 設備投資、高盛 2028 預估(科技新報 12/15)</a> · ✓ <a {a} href="https://uanalyze.com.tw/articles/4471756114">三星:HBM 占產能與 3 倍晶圓;長鑫、南亞科、華邦電新廠時程(優分析 9/29)</a><br>
✓ <a {a} href="https://statementdog.com/news/17872">南亞科第三季法說(財報狗 10/13)</a> · ✓ <a {a} href="https://www.bnext.com.tw/article/92559/nanya-dram-contract-price-hike-spot-price-softening">南亞科資本支出上限、宏碁說法、第四季合約預估(數位時代 10/8)</a> · ✓ <a {a} href="https://technews.tw/2026/10/25/nanya-2028/">長鑫產能與南亞科新廠(商業周刊,科技新報轉載 10/25)</a><br>
✓ <a {a} href="https://www.aiposthub.com/phison-esmt-macronix-adata-nov-2026-revenue-memory-20261210/">11 月營收彙整(12/10;數字和本機月營收檔一致)</a><br>
? 「三大廠 2027 年產能全數售罄」:業界消息,只看到搜尋摘要,公司沒證實 · ? 美光新廠量產年份:只看到搜尋摘要 · ? 11 月中外資對 NAND 的示警(工商時報 11/18):網頁打不開,沒有引用<br>
? 新廠折舊分 5–8 年攤:我的假設 · ? 各公司 DRAM/NAND 歸類:照主要產品分,沒有對營收占比 · ? 12/17 族群上漲的原因:沒查到當日可靠報導<br>
上一輪時間表的股價取自本機日線(可能是還原價,所以只寫日期和跌幅,不寫價位)</div></div>""")

    body = A1 + A2 + A3 + A4 + A5 + A6 + A7 + QA
    html = shell(
        masthead="TW·財經報", stamp="記憶體",
        subtitle="景氣循環專刊②記憶體:現貨先跌了,合約還在漲 · 2026/12/17",
        nav=["頭版", "為什麼這樣定價", "新產能何時到", "全鏈體檢", "會計的世界", "股價反映什麼", "要對的答案", "測驗"],
        ticker_html=T, body_html=body,
        footer="素材:本機價格/月營收/財報/資產負債表+TrendForce、美銀、Omdia、南亞科與各家公開報導 · "
               "只陳述資料與情境推算,不是買賣建議 · TW-BACKTEST 財經報")
    return save_issue("記憶體", DATE, html)


if __name__ == "__main__":
    print("saved:", build())
