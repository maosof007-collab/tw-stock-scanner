# -*- coding: utf-8 -*-
"""財經報:被動元件專刊 2026/12/17 —— 缺的是高階,不是全部。

版式照 make_paper_cpo1111.py(整個族群、講現在、一個核心問題)。
寫法照「技術 → 供給 → 全鏈體檢 → 會計 → 股價反映什麼 → 事前寫下要對的答案」。
全鏈體檢表由本機資料即時算(價格、月營收、季報、集保、法人),其餘敘述是查證後手寫。
只讀本機檔案,不連網、不推播。
"""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).parent
DATA = ROOT / "data"
DATE = "20261217"

# 站別、代號(名稱一律讀 stock_list.csv,不手寫)
CHAIN = [("①材料", "6173", "陶瓷粉+MLCC"), ("①材料", "4760", "導電漿料"),
         ("②MLCC", "2327", "龍頭,MLCC/鉭電/電阻"), ("②MLCC", "2492", "MLCC/電阻"),
         ("②MLCC", "3026", "高壓高容 MLCC+代理"), ("②MLCC", "8163", "MLCC/電感"),
         ("③電阻", "2478", "晶片電阻"), ("③電阻", "3624", "薄膜電阻"), ("③電阻", "6834", "晶片電阻"),
         ("④鋁/固態電容", "2472", "鋁質電容"), ("④鋁/固態電容", "2375", "鋁質電容"),
         ("④鋁/固態電容", "6449", "固態電容"), ("④鋁/固態電容", "8042", "鋁質電容"),
         ("⑤電感", "3357", "電感"), ("⑤電感", "3236", "電感"),
         ("⑥保護元件", "2428", "保護元件"), ("⑥保護元件", "6224", "保護元件"),
         ("⑦通路", "3090", "被動元件通路"), ("⑦通路", "8043", "被動元件通路")]


def _names() -> dict:
    sl = pd.read_csv(DATA / "stock_list.csv", dtype=str)
    return dict(zip(sl["code"], sl["name"].str.replace("*", "", regex=False)))


def _price(code: str) -> pd.DataFrame:
    for suf in (".TW", ".TWO"):
        p = DATA / f"{code}{suf}.csv"
        if p.exists():
            d = pd.read_csv(p, index_col=0, parse_dates=True)
            d.columns = [c.lower() for c in d.columns]
            return d
    raise FileNotFoundError(code)


def build_rows(chain=None) -> pd.DataFrame:
    nm = _names()
    rev = pd.read_csv(DATA / "_rev_history.csv", dtype={"code": str})
    fin = pd.read_csv(DATA / "bulk_fin" / "fin_q_all.csv.gz", dtype={"code": str})
    rows = []
    for st, c, role in (chain or CHAIN):
        d = _price(c)
        y = d.loc["2026-01-01":]
        cl = d["close"]
        last = float(cl.iloc[-1])
        hi, hid = float(y["high"].max()), y["high"].idxmax()
        aft = y.loc[hid:]
        lo, lod = float(aft["low"].min()), aft["low"].idxmin()
        r = rev[rev.code == c].sort_values("ym")
        r26 = r[r.ym.astype(str).str.startswith("2026")]
        lr = r.iloc[-1]
        pk = r26.loc[r26.rev.idxmax()]
        f = fin[fin.code == c].sort_values("季度")
        q, qy = f.iloc[-1], f.iloc[-5]
        e26 = f[f["季度"].astype(str).str.startswith("2026")]["EPS"]
        est = float(e26.sum() + (e26.iloc[-1] if len(e26) == 3 else 0))
        big8 = np.nan
        tp = DATA / "tdcc" / f"{c}_tdcc.csv"
        if tp.exists():
            t = pd.read_csv(tp)
            b = t[t["level"] == 15].drop_duplicates("date").sort_values("date")
            if len(b) >= 9:
                big8 = float(b["pct"].iloc[-1] - b["pct"].iloc[-9])
                if abs(big8) > 20:                      # 資料異常(不可能八週變動兩成)就不列
                    big8 = np.nan
        it = fo = np.nan
        ip = DATA / "institutional" / f"{c}_inst.csv"
        if ip.exists():
            i = pd.read_csv(ip).sort_values("date")
            i = i[i.date >= "2026-10-08"]
            fc = [x for x in i.columns if x.startswith("外陸資買賣超")][0]
            it, fo = i["it_net"].sum() / 1000, i[fc].sum() / 1000
        dpk = (lr.rev / pk.rev - 1) * 100
        if lr.yoy < 0:
            cat = "年減"
        elif dpk > -0.5:
            cat = "營收創今年新高"
        elif dpk >= -10:
            cat = "離高峰 10% 內"
        else:
            cat = "已回落"
        rows.append(dict(
            站=st, 代號=c, 名稱=nm.get(c, "?"), 角色=role, 收=last, 今日=(last / cl.iloc[-2] - 1) * 100,
            距高=(last / hi - 1) * 100, 高日=hid.strftime("%m/%d"), 低日=lod.strftime("%m/%d"),
            自低=(last / lo - 1) * 100, 上MA20=bool(last > cl.rolling(20).mean().iloc[-1]),
            上MA60=bool(last > cl.rolling(60).mean().iloc[-1]),
            yoy=float(lr.yoy), 峰月=str(pk.ym)[-2:], 距峰=dpk, GM=float(q["毛利率%"]),
            GM差=float(q["毛利率%"] - qy["毛利率%"]), 估26=est, PE=(last / est if est > 0 else np.nan),
            大戶8週=big8, 投信=it, 外資=fo, 分類=cat, 資料日=d.index[-1].strftime("%m/%d"), 營收月=str(lr.ym)))
    return pd.DataFrame(rows)


def _sg(v, nd=0, unit="%", plus=True):
    if v != v:
        return "—"
    if plus and abs(round(v, nd)) == 0:
        return "持平"
    s = f"{v:+.{nd}f}" if plus else f"{v:.{nd}f}"
    return s.replace("-", "−") + unit


def _n(v):
    return "—" if v != v else f"{v:+,.0f}".replace("-", "−").replace("+0", "0")


def _cls(v, good=0.0, bad=0.0):
    if v != v:
        return ""
    return " gd" if v > good else (" hl" if v < bad else "")


CAT_CLS = {"營收創今年新高": "gd", "離高峰 10% 內": "", "已回落": "hl", "年減": "hl"}


def table_html(df: pd.DataFrame) -> str:
    h = ("<table><tr><th>站|公司</th><th>收盤</th><th>距今年高點</th><th>11 月營收年增</th>"
         "<th>比今年最高月</th><th>Q3 毛利率(比去年)</th><th>千張大戶 8 週</th>"
         "<th>10/8 起投信/外資(張)</th><th>本益比*</th><th>營收分類</th></tr>")
    for r in df.itertuples():
        ma = "▲" if r.上MA20 else "▽"
        h += (f"<tr><td>{r.站}|<b>{r.名稱} {r.代號}</b><br><span style='color:#8d8272;font-size:13px'>{r.角色}</span></td>"
              f"<td class='num'>{r.收:,.1f} {ma}</td>"
              f"<td class='num hl'>{_sg(r.距高)}</td>"
              f"<td class='num{_cls(r.yoy, 20, 0)}'>{_sg(r.yoy)}</td>"
              f"<td class='num{_cls(r.距峰, -0.5, -10)}'>{'創高' if r.距峰 > -0.5 else _sg(r.距峰) + '(' + r.峰月 + ' 月)'}</td>"
              f"<td class='num{_cls(r.GM差, 3, -1)}'>{r.GM:.1f}%({_sg(r.GM差, 1, '')})</td>"
              f"<td class='num{_cls(r.大戶8週, 1, -3)}'>{_sg(r.大戶8週, 1, 'pp')}</td>"
              f"<td class='num'>{_n(r.投信)} / {_n(r.外資)}</td>"
              f"<td class='num'>{_sg(r.PE, 1, '', plus=False)}</td>"
              f"<td class='{CAT_CLS[r.分類]}'>{r.分類}</td></tr>")
    return h + "</table>"


def build() -> Path:
    from newspaper import shell, save_issue

    df = build_rows()
    n = len(df)
    g = lambda code: df[df.代號 == code].iloc[0]
    hst, yag, wal = g("3026"), g("2327"), g("2492")
    n_hi = int((df.分類 == "營收創今年新高").sum())
    n_near = int((df.分類 == "離高峰 10% 內").sum())
    n_back = int((df.分類 == "已回落").sum())
    n_neg = int((df.分類 == "年減").sum())
    n20, n60 = int(df.上MA20.sum()), int(df.上MA60.sum())
    n_newlow = int((df.低日 == "12/16").sum())
    names = lambda m: "、".join(df[m].名稱)
    gm_up = names(df.GM差 >= 8)
    gm_flat = names(df.GM差 <= 1)
    limit_up = names(df.今日 >= 9.5)
    dmin, dmax = df.距高.max(), df.距高.min()          # 最淺、最深
    px = hst.收
    scen = [("維持第三季水準", 16.7), ("產能 +40%,價格不變", 23.4), ("產能 +40%,價格再好 10%", 29.2),
            ("產能 +40%,價格再好 20%(≈法人共識 34.2)", 34.9), ("產能 +40%,價格跌 15%", 14.8),
            ("只多賣 20%,價格跌 30%(循環反轉)", 4.6)]
    scen_html = "".join(
        f"<tr><td>{a}</td><td class='num'>{e:.1f} 元</td><td class='num'>{px / e:.0f} 倍</td>"
        f"<td class='num'>{e * 12:,.0f}–{e * 16:,.0f} 元</td></tr>" for a, e in scen)

    T = (f"<b>被動元件</b> {n} 檔距今年高點 <span class='num'>{_sg(dmin)}〜{_sg(dmax)}</span>"
         f"·站上月線 <b>{n20}</b> 檔、站上季線 <b>{n60}</b> 檔"
         f"|11 月營收:創今年新高 <span class='up'>{n_hi}</span> 檔·已回落 {n_back} 檔·年減 {n_neg} 檔"
         f"|12/17 禾伸堂 <span class='up'>{_sg(hst.今日, 1)}</span>·華新科 <span class='up'>{_sg(wal.今日, 1)}</span>"
         f"·國巨 <span class='up'>{_sg(yag.今日, 1)}</span>(大盤 +3.8%)"
         "|TrendForce:高階缺到 2027 上半年,但台陸廠 2027 訂單出貨比只估 1.03")

    A1 = f"""<div class="sect" id="0"><div class="slabel"><span class="tag">A1</span><h2>頭版</h2>
<span class="src">資料到 {hst.資料日}|月營收到 11 月、季報到第三季</span></div>
<div class="head1">缺的是高階 不是全部</div>
<div class="deck">被動元件 7 月上旬見頂,到現在 {n} 檔離高點 {_sg(dmin)}〜{_sg(dmax)},站上季線的有 {n60} 檔。2018 年也是 7 月見頂、半年內跌掉七成。這期只回答一題:<b>這次跌掉的是訂單,還是本益比?</b>答案是分兩半——龍頭和吃得到高階的,營收還在創高;做一般規格的,營收已經回頭。</div>
<div class="byline">本報整理|寫法:先講這顆電容在機櫃裡做什麼,再講為什麼擴不快,再看全鏈數字,最後回到財報和股價。同日的禾伸堂復盤長文(/研究文章)是往回看,這一期是往前看。</div>
<div class="cols2"><div>
<p class="dropcap">先講和 2018 年最大的不同。2018 年國巨股價 7/10 見頂,8 月營收還創新高,9 月月減 3%,<span class="hl">10 月直接月減 38%</span>,11 月再減 15%;股價半年內跌掉 72%。那次是<b>訂單真的沒了</b>:通路庫存太高,加上貿易戰。這次國巨股價 7/1 見頂,五個半月後的 11 月營收 180.3 億,<span class="gd">是今年最高</span>;10/29 法說講第三季訂單出貨比接近 2、第四季稼動率高於 95%。股價一樣跌了 {abs(yag.距高):.0f}%,但到目前為止,跌的是本益比(高點 61 倍 → 現在 {yag.PE:.0f} 倍),不是訂單。</p>
<p>但「訂單沒事」只對一半。{n} 檔裡,11 月營收創今年新高的只有 <b>{n_hi}</b> 檔({names(df.分類 == "營收創今年新高")});已經比今年最高月少一成以上的有 <b>{n_back}</b> 檔({names(df.分類 == "已回落")});{names(df.分類 == "年減")}已經年減。<b>同一個族群,正在分成兩邊。</b></p>
<p>分界線在產品規格。TrendForce(11/9、12/15)的說法是:高階高容 MLCC 缺到 2027 年上半年,第一、二季最緊,AI 特規品第一季估漲 25–30%;同一時間,中低容消費級現貨價 10 月跌了約 5%,筆電代工廠第四季訂單年減 10–15%。它對 2027 年的預估是<b>全球 MLCC 顆數微減 0.9%、產值卻增加 10–12%</b>——賣得更少、賺得更多,錢集中在高階。日韓大廠稼動率接近 100%、訂單出貨比 1.31;台陸廠平均只估 88%、1.03。</p>
<p>所以這期的判定是:<b>循環還沒被證偽,但它不是 2018 年那種「什麼都缺」的循環</b>。看一家公司要先問三件事:它做的規格在不在缺的那一邊、它有沒有過認證、它的新產能什麼時候開出來。A2、A3 先把這三件事的物理和產能講清楚,A4 是全鏈的數字。</p>
</div><div class="sidebar"><h3>三十秒看懂本期</h3>
<div class="kv"><div class="k">發生什麼</div><div class="v">{n} 檔距今年高點 {_sg(dmin)}〜{_sg(dmax)};{n60} 檔站上季線;{n_newlow} 檔 12/16 才創高點以來新低</div></div>
<div class="kv"><div class="k">和 2018 哪裡不一樣</div><div class="v">2018 股價見頂後第 3 個月,國巨營收月減 38%;這次第 4 個月營收創新高</div></div>
<div class="kv"><div class="k">但是</div><div class="v">創高 {n_hi} 檔、離高峰一成內 {n_near} 檔、已回落 {n_back} 檔、年減 {n_neg} 檔</div></div>
<div class="kv"><div class="k">分界線</div><div class="v">高階高容、高壓(AI 用)缺到 2027 上半年;消費級現貨價 10 月跌 5%</div></div>
<div class="kv"><div class="k">禾伸堂</div><div class="v">11 月營收比 9 月高峰少 {abs(hst.距峰):.0f}%;AI 那一塊還在長,非 AI 在縮(A5)</div></div>
<div class="kv"><div class="k">下一個答案</div><div class="v">1/10 前公布的 12 月營收;2018 年的反轉是從「月減」開始的</div></div>
</div></div></div>"""

    A2 = """<div class="sect" id="1"><div class="slabel"><span class="tag">A2</span><h2>這顆電容在機櫃裡做什麼</h2>
<span class="src">來源與查證狀態列在 A8 最下面</span></div>
<div class="head1" style="font-size:28px">一條公式 兩種材質 三個增量</div>
<div class="card"><h4>一條公式:電容值 = 介電常數 × 面積 × 層數 ÷ 介質厚度</h4>
MLCC 是把陶瓷介質和金屬電極一層一層疊起來燒成的。要<b>容值大</b>,就要介電常數高、層數多、每層薄。要<b>耐高壓</b>,每層介質就得厚——厚了容值就掉,只能靠更大的面積、更多層補回來。所以「高壓又高容」的料一定是大尺寸、幾百層,一顆占用疊層機和燒結爐的時間是一般品的好幾倍。TrendForce 的數字:高階高容品的生產週期是中低容常規品的 <b>3–5 倍</b>。<b>這就是為什麼 AI 用的料一多,整個產業的有效產能會變少。</b></div>
<div class="card"><h4>兩種材質:一種求穩,一種求大</h4>
<table><tr><th></th><th>NP0/C0G(第一類)</th><th>X7R/X8R/X6S(第二類)</th></tr>
<tr><td>特性</td><td>容值不隨溫度、電壓、時間變;損耗極低;但容值做不大</td><td>同體積容值大很多;但加了直流電壓、溫度一高,容值會掉,損耗也大</td></tr>
<tr><td>用在哪</td><td>高頻切換的地方:諧振電路、飛電容</td><td>濾波、儲能、退耦(穩住電壓)</td></tr>
<tr><td>誰在做高階</td><td>高壓 NP0 是電源端的料(禾伸堂主攻這一塊)</td><td>運算板上的低壓高容是村田、三星電機的地盤</td></tr></table>
這裡有一個容易混在一起的地方:媒體講的「AI 伺服器 MLCC 用量暴增」多半是指<b>運算板</b>上的低壓高容品(Blackwell 每張板約 6,500 顆,Rubin 約 12,000 顆,Rubin Ultra 約 18,000 顆,高容占 75%→85%)。禾伸堂吃的是<b>電源端</b>的高壓品,是另一個市場,不能直接拿板端的顆數去推它的營收。</div>
<div class="card"><h4>三個增量:電壓從 48V 拉到 800V,電源端多了什麼</h4>
<div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;font-family:'Microsoft JhengHei',sans-serif;font-size:14.5px;margin:8px 0"><span style="color:#8d8272;width:74px">現在</span><span style="border:1px solid #6b6154;border-radius:6px;padding:4px 10px">市電</span>→<span style="border:1px solid #6b6154;border-radius:6px;padding:4px 10px">機櫃電源(PSU)</span>→<span style="border:1px solid #6b6154;border-radius:6px;padding:4px 10px">48V 銅排</span>→<span style="border:1px solid #6b6154;border-radius:6px;padding:4px 10px">12V</span>→<span style="border:1px solid #6b6154;border-radius:6px;padding:4px 10px">GPU</span></div>
<div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;font-family:'Microsoft JhengHei',sans-serif;font-size:14.5px;margin:8px 0"><span style="color:#8d8272;width:74px">800V 架構</span><span style="border:1px solid #6b6154;border-radius:6px;padding:4px 10px">市電</span>→<span style="border:1px solid #e8b64c;color:#e8b64c;border-radius:6px;padding:4px 10px">集中整流成 800V 直流 ①</span>→<span style="border:1px solid #e8b64c;color:#e8b64c;border-radius:6px;padding:4px 10px">多級降壓+飛電容 ②</span>→<span style="border:1px solid #e8b64c;color:#e8b64c;border-radius:6px;padding:4px 10px">每個運算托盤自己降壓 ③</span>→<span style="border:1px solid #6b6154;border-radius:6px;padding:4px 10px">GPU</span></div>
① <b>耐壓跳一級</b>:母線從 48V 變 800V,諧振電容要 1,000–1,250V 等級;耐壓不夠就得多顆串聯。不管哪條路,單價或顆數都增加。<br>
② <b>飛電容是新東西</b>:800V 一口氣降到 12V 跨度太大,要分好幾級;每一級之間靠飛電容搬電荷,漣波電流很大,第二類材質撐不住,幾乎只能用高壓 NP0。48V 架構裡沒有這個零件。<br>
③ <b>安裝點變多</b>:降壓從集中在電源櫃,分散到每一層運算托盤,每個托盤都要自己的一組;而且貼著 GPU,要耐高溫(X8R)。<br>
<span style="color:#8d8272">時程:輝達的說法是 800V 隨下一代機櫃 2027 年導入。所以 2026 年的 AI 營收來自現有架構的電源升級(禾伸堂法說:電源從 600–800W 升到 18–30kW,電源櫃到 110kW),<b>800V 那一段還沒進財報</b>。上面「哪個位置用哪種料」是照電路原理推的,不是公司公布的出貨明細。</span></div></div>"""

    A3 = """<div class="sect" id="2"><div class="slabel"><span class="tag">A3</span><h2>為什麼擴不快|誰說了什麼</h2>
<span class="src">TrendForce、三家法說、本機擴產查核表</span></div>
<div class="head1" style="font-size:28px">設備要等一年 新產能 2028 才到</div>
<table><tr><th>誰</th><th>說了什麼</th><th>日期</th></tr>
<tr><td><b>TrendForce</b></td><td>高階高容缺到 2027 上半年,第一、二季最緊;疊層機、燒結爐交期一年以上,新機最快 2027 第四季進廠、2028 第一季放量,<b>2027 全年高階產能零新增</b>;AI 特規 X6S 2027 第一季估漲 25–30%;2027 年 MLCC 均價年增約 18%</td><td>11/9、12/15</td></tr>
<tr><td><b>TrendForce(另一面)</b></td><td>消費級現貨價 10 月初跌約 5% 後止穩;<b>高階規格的漲幅已經開始放緩</b>;筆電代工第四季訂單年減 10–15%;2027 年台陸廠平均稼動率約 88%、訂單出貨比 1.03(日韓接近 100%、1.31)</td><td>11/9、12/15</td></tr>
<tr><td><b>村田</b></td><td>會加快擴產,但新產能 2028 年以前開不出來;常規品停產;價格協商以「維持合理利潤」為目標(意思是不會猛漲)</td><td>11–12 月</td></tr>
<tr><td><b>國巨</b></td><td>第三季訂單出貨比接近 2,特殊品比標準品好;稼動率接近 95%,第四季高於 95%;第四季營收、毛利率「微幅季增」;擴產只講去瓶頸、逐步增加,沒給金額</td><td>10/29</td></tr>
<tr><td><b>禾伸堂</b></td><td>被動元件占營收 49%(第四季目標 50%);AI 占被動元件 35%(第四季目標 38%,2025 年是 19%);2026 年產出 +30%、2027 年再 +40%;五年資本支出 35 億以上;客戶從 GPU 擴到 TPU、ASIC,已在談 2028 年的設計</td><td>11/10</td></tr>
<tr><td><b>大毅</b></td><td>訂單出貨比「維持 1 以上」;稼動率 85–90%;AI 占營收 15%;<b>消費規格需求有延遲或縮減</b>;10 月營收月減 3.6%</td><td>11/11</td></tr></table>
<div class="card"><h4>把六個說法疊起來</h4>
① <b>供給端這次確實擴不快</b>,而且不是公司自己說的:設備交期一年以上,這是物理限制。本機的擴產查核也對得上——近四季資本支出除以折舊,國巨 0.71、華新科 0.52、禾伸堂 0.90,<b>三家蓋的都還沒有折舊掉的多</b>。2018 年那種全產業搶著擴產的畫面,到第三季財報為止沒有出現。<br>
② <b>需求端是分裂的</b>:國巨說訂單出貨比接近 2,TrendForce 對台陸廠 2027 年的平均只估 1.03,大毅自己說 1 以上。三個數字不矛盾——國巨有特殊品(鉭電、AI 用料),平均值被做一般規格的廠拉下來。<b>「台廠受惠轉單」這句話,對每一家的含金量差很多。</b><br>
③ <b>價格不是全面漲</b>:特規漲 25–30% 和消費級跌 5% 同時存在,而且 TrendForce 已經寫了「高階漲幅開始放緩」。村田的態度是要供貨穩定、不要猛漲。<br>
④ 唯一蓋得比折舊多很多的是鈺邦(資本支出÷折舊 3.29,存貨天數 95 → 131 天),而它 11 月營收已經年減。<b>先擴產、需求沒跟上</b>,這是循環股最典型的受傷方式,它是族群裡第一個出現這個樣子的。</div></div>"""

    A4 = f"""<div class="sect" id="3"><div class="slabel"><span class="tag">A4</span><h2>全鏈體檢|七站 {n} 檔({hst.資料日} 收盤)</h2>
<span class="src">▲站上月線 ▽月線下</span></div>
<div class="head1" style="font-size:28px">價格欄全紅 營收欄分成兩邊</div>
{table_html(df)}
<p style="color:#8d8272;font-size:14px">*本益比=收盤÷(2026 前三季 EPS+第四季用第三季代)。營收分類規則:11 月是今年最高=創高;比最高月少 10% 以內/以上;年增率為負=年減。</p><p>讀法:①<b>先看最右欄,不要先看跌幅</b>。跌幅每一檔都差不多({_sg(dmin)}〜{_sg(dmax)}),分不出誰好誰壞;營收分得出來。創今年新高的 {n_hi} 檔和已回落的 {n_back} 檔,現在的本益比沒有明顯差別——市場還沒有照營收把它們分開定價。②<b>毛利率比去年高最多的</b>是{gm_up}(都多 8 個百分點以上);毛利率沒動或倒退的是{gm_flat}——後面這幾檔的營收成長沒有變成定價能力。③<b>籌碼</b>:10/8 以來投信在賣國巨、禾伸堂、華新科、日電貿(賣最多的四檔),外資同期買禾伸堂、賣國巨和華新科;千張大戶八週多數是減少。④12/17 整個族群漲 4–10%,同一天大盤漲 3.8%,所以只有接近漲停的幾檔({limit_up})算是明顯強過大盤;當天的原因我沒查到可靠報導,不亂歸因。⑤國巨的年增率可能含併購貢獻,我沒有拆。</p></div>"""

    A5 = f"""<div class="sect" id="4"><div class="slabel"><span class="tag">A5</span><h2>回到會計的世界|禾伸堂 3026</h2>
<span class="src">本機財報三表,到 2026 第三季</span></div>
<div class="head1" style="font-size:28px">一年多賣 11 億 成本只多 3.8 億</div>
<div class="card"><h4>① 新增的營收,三分之二直接變毛利</h4>
<table><tr><th>億元</th><th>2025 Q3</th><th>2026 Q3</th><th>增加</th></tr>
<tr><td>營收</td><td class="num">34.33</td><td class="num">45.38</td><td class="num">+11.05</td></tr>
<tr><td>營業成本</td><td class="num">28.08</td><td class="num">31.88</td><td class="num">+3.80</td></tr>
<tr><td>毛利</td><td class="num">6.25</td><td class="num">13.50</td><td class="num gd">+7.25</td></tr>
<tr><td>營業費用</td><td class="num">3.56</td><td class="num">4.58</td><td class="num">+1.02</td></tr>
<tr><td>營業利益</td><td class="num">2.68</td><td class="num">8.93</td><td class="num gd">+6.25</td></tr></table>
多出來的 11.05 億營收裡,7.25 億是毛利,<b>增量毛利率 66%</b>(公司整體才 29.8%)。如果只是多賣貨,增量毛利率不會比原本高這麼多;這個數字只能用「漲價+賣更貴的料」解釋。這是價格循環在財報上的長相。反過來也一樣:價格回頭時,少掉的營收也是三分之二直接從獲利扣。</div>
<div class="card"><h4>② 這一年的獲利,是在舊設備上賺的</h4>
廠房設備帳面值:2024 年中 43.9 億 → 2026 年第一季 37.2 億(連降兩年,折舊比新買的多)→ 第三季 39.4 億,<b>第三季才第一次回升</b>。折舊每年穩定在 7.1–7.3 億。也就是說 2026 年毛利率從 18% 升到 30%,沒有新折舊來吃。<br>
往後不一樣:公司說五年要投 35 億以上。2026 前三季投資活動現金流出 11.49 億(和法說的「已投入 11 億多」對得上;其中帳上列購置設備的約 5.6 億,其餘我沒拆到明細,應是預付設備款)。35 億如果分 7–10 年攤,<b>每年多 3.5–5 億折舊</b>,相當於 2026 年營業利益(前三季 20 億)的一成多。新產能開出來那一季,要看營收的增加有沒有蓋過這筆。</div>
<div class="card"><h4>③ 存貨和現金:兩個要盯的數字</h4>
存貨 20.5 億(2025 Q3,三年低點)→ 26.9 億,增加 31%;同期營業成本只增加 14%,<b>存貨天數從 67 天升到 77 天</b>。營收在成長時備貨變多是正常的,但 2020–2021 年禾伸堂就是存貨堆太高、後面消化三年。77 天離 2024 年底的水準(存貨 25.7 億、季成本 27.1 億,約 86 天)不遠了。<br>
現金 54.7 億(2025 Q2)→ 37.1 億;短期借款 8.9 億(2024 Q2)→ 27.7 億。前三季營業現金流 14.6 億,投資流出 11.5 億。11 月決議現金增資 700 萬股(約股本 4%;訂價和用途我沒查到原文)。<b>擴產的錢開始比賺進來的現金跑得快</b>,這在擴產初期是常態,但它讓公司對「2027 年價格撐不撐得住」的依賴變高。</div>
<div class="card"><h4>④ 第四季:AI 那一塊在長,其他在縮</h4>
10、11 月營收各 14.3 億,比 9 月的 16.0 億少 {abs(hst.距峰):.0f}%。假設 12 月持平,第四季約 43 億,比第三季少 5%,是今年第一次季減。套公司自己給的第四季目標(被動占 50%、AI 占被動 38%)去拆:
<table><tr><th>億元/季</th><th>Q3 實際(反推)</th><th>Q4 推估</th><th>變化</th></tr>
<tr><td>被動元件—AI 用</td><td class="num">7.8</td><td class="num">8.2</td><td class="num gd">+5%</td></tr>
<tr><td>被動元件—非 AI</td><td class="num">14.5</td><td class="num">13.3</td><td class="num hl">−8%</td></tr>
<tr><td>代理、模組、其他</td><td class="num">23.1</td><td class="num">21.5</td><td class="num hl">−7%</td></tr></table>
這張表有兩個假設(12 月營收持平、公司達成占比目標),不是實際數字。但方向和 A3 的產業說法一致:<b>禾伸堂自己內部也是「高階在長、一般在縮」</b>。去年 10 月也比 9 月低,所以有季節因素;要等 12 月和 1 月的數字才分得出來。</div></div>"""

    A6 = f"""<div class="sect" id="5"><div class="slabel"><span class="tag">A6</span><h2>股價現在在反映什麼</h2>
<span class="src">情境是推算,不是預測</span></div>
<div class="head1" style="font-size:28px">{px:,.1f} 元隱含的假設:新產能賣得掉 價格不跌</div>
<p style="color:#8d8272;font-size:14px">情境以 2026 第三季為基礎(被動元件每季 22.2 億、毛利率約 48%;其他業務 23.1 億、毛利率 12%;股本含現增 1.729 億股)。12–16 倍是 2018 年被動元件高點市場實際給過的本益比。分部毛利率是用法說占比反推的,不是公司公布。</p><table><tr><th>禾伸堂 2027 年情境</th><th>EPS</th><th>{px:,.1f} 元的本益比</th><th>用 12–16 倍換算的股價</th></tr>{scen_html}</table>
<div class="card"><h4>三句話讀這張表</h4>
① {px:,.1f} 元落在「產能 +40%、價格不變」到「價格再好 10%」這兩列換算的範圍裡。<b>市場現在付的價錢,等於相信新產能賣得掉、而且價格不跌。</b>法人共識(34.2 元)那種「價格再好兩成」的情境,股價沒有付;價格下跌的情境,股價也沒有付。<br>
② 7 月高點 1,045 元時,連最樂觀那一列都要 30 倍才撐得住;那時候買的不是循環,是把它當 AI 成長股。現在的價位回到「用循環股的算法講得通」的範圍。<br>
③ 同樣多 40% 產能,價格好兩成和跌一成五,EPS 差 2.4 倍。<b>2027 年賺多少,幾乎只取決於價格</b>——所以該盯的是 A7 那幾個會透露價格的數字,不是出貨量。<br>
<span style="color:#8d8272">這張表沒算新廠折舊(A5 ②:每年多 3.5–5 億,約 EPS 1.6–2.3 元)、沒算現增稀釋以外的變化、假設代理業務不成長。各列 EPS 會比實際偏高一點。</span></div>
<div class="card"><h4>族群的位置</h4>
7 月高點時,禾伸堂 68 倍、國巨 61 倍、華新科 45 倍(2018 年高點是 12–16 倍)。現在國巨 {yag.PE:.0f} 倍、華新科 {wal.PE:.0f} 倍、禾伸堂 {hst.PE:.0f} 倍,<b>回到 2018 年高點那個水準附近</b>。2018 年從 16 倍繼續往下,是因為 EPS 本身腰斬;這次 EPS 到第三季還在升。所以接下來股價往哪走,關鍵不在本益比還能不能再縮,而在 EPS 會不會掉——又回到價格。</div></div>"""

    A7 = """<div class="sect" id="6"><div class="slabel"><span class="tag">A7</span><h2>事前寫下來|接下來要對的答案</h2></div>
<div class="head1" style="font-size:28px">六個數字 每一個都有日期</div>
<table><tr><th>什麼時候</th><th>看什麼</th><th>哪種結果代表循環還在</th><th>哪種結果代表要改判斷</th></tr>
<tr><td>1/10 前</td><td>12 月營收</td><td>國巨續創高;禾伸堂回到 15 億以上</td><td>國巨月減超過一成(2018 年是月減 38%);禾伸堂低於 14 億</td></tr>
<tr><td>1 月底–2 月</td><td>國巨法說</td><td>訂單出貨比仍明顯大於 1、稼動率維持 95%</td><td>訂單出貨比掉回 1 附近;開始講庫存調整</td></tr>
<tr><td>2027 第一季</td><td>合約價</td><td>日廠跟進三星電機調漲;AI 特規漲幅落在 TrendForce 估的 25–30%</td><td>特規漲幅縮到個位數;消費級再跌</td></tr>
<tr><td>3 月</td><td>禾伸堂第四季財報</td><td>毛利率不低於第三季的 29.8%(AI 占比目標拉高,組合應該更好)</td><td>毛利率季減(2018 年就是第四季開始掉)</td></tr>
<tr><td>3 月</td><td>禾伸堂存貨天數</td><td>停在 77 天上下</td><td>超過 86 天(2024 年底的水準)</td></tr>
<tr><td>2027 上半年</td><td>800V 機櫃時程、輝達新平台出貨</td><td>照 2027 年導入</td><td>延後(高壓 NP0 的新增量就往後推)</td></tr></table>
<div class="card"><h4>反方劇本</h4>
① <b>TrendForce 那個 1.03 才是真相</b>:台廠吃到的轉單多半是日韓不要的常規品,價格沒有定價權;高階認證過不了,營收跟著消費電子一起往下。族群裡「已回落」那一類的家數會繼續擴大。<br>
② <b>高階漲幅停了</b>:TrendForce 已經寫「漲幅開始放緩」;如果第一季特規合約價沒有漲,2027 年「價格再好」的情境就要拿掉,禾伸堂剩「產能 +40%、價格不變」那一列。<br>
③ <b>AI 資本支出放慢</b>:高階這一邊的需求只有一個來源。這不是被動元件自己能決定的。<br>
④ <b>擴產撞上價格回頭</b>:新產能 2027–2028 年開出,折舊增加;如果同時價格下跌,就是鈺邦現在的樣子放大版。<br>
⑤ <b>大盤</b>:族群從高點跌六到七成,有一半是 10 月以來大盤的系統性下跌;大盤再探底時,基本面好壞擋不住。</div></div>"""

    qa = [
        ("這次和 2018 年最大的差別是什麼?", "2018 年國巨股價見頂後第 3 個月,營收月減 38%,訂單真的消失;這次見頂後第 4 個月(11 月),國巨營收創今年新高、訂單出貨比接近 2。到目前為止跌的是本益比。"),
        ("為什麼說「缺的是高階,不是全部」?", "TrendForce:高階高容缺到 2027 上半年、AI 特規估漲 25–30%;同時消費級現貨價 10 月跌約 5%、筆電訂單年減 10–15%。2027 年全球顆數 −0.9%、產值 +10–12%。"),
        ("為什麼高壓高容的料特別吃產能?", "電容值=介電常數×面積×層數÷介質厚度。耐高壓要介質厚,厚了容值掉,只能靠大面積、多層補;生產週期是常規品的 3–5 倍。"),
        ("NP0 和 X7R 各用在哪?", "NP0 容值穩、損耗低但做不大,用在高頻切換的諧振電路和飛電容;X7R/X8R 容值大但加壓升溫會掉容,用在濾波、儲能、退耦。"),
        ("800V 架構對電源端 MLCC 多了哪三個增量?", "耐壓跳一級(1,000–1,250V)、多級降壓帶來全新的飛電容、降壓分散到每個運算托盤使安裝點變多。輝達說 2027 年導入,目前還沒進財報。"),
        ("媒體說 AI 伺服器每張板一萬多顆 MLCC,可以直接套到禾伸堂嗎?", "不行。那是運算板上的低壓高容品,主要是村田、三星電機的市場;禾伸堂做的是電源端高壓品。"),
        ("供給這次擴不快的證據是什麼?", "疊層機、燒結爐交期一年以上,新機最快 2027 第四季進廠;村田新產能 2028 才開;本機查核:國巨、華新科、禾伸堂近四季資本支出都還低於折舊。"),
        ("禾伸堂「增量毛利率 66%」是什麼意思?", "2026 Q3 比去年同季多 11.05 億營收,其中 7.25 億變成毛利。遠高於整體毛利率 29.8%,只能用漲價和產品組合變好解釋;價格回頭時也會同比例扣回去。"),
        ("禾伸堂財報上要盯的兩個數字?", "存貨天數(67 → 77 天,2024 年底約 86 天)和折舊(五年投 35 億以上,每年多 3.5–5 億)。"),
        ("族群裡第一個出現「先擴產、需求沒跟上」樣子的是誰?", "鈺邦:資本支出÷折舊 3.29、存貨天數 95 → 131 天,11 月營收年減。"),
        ("禾伸堂現在的股價隱含什麼假設?", "落在「2027 年產能 +40%、價格不變到再好 10%」換算的範圍內:相信新產能賣得掉、價格不跌;沒有付法人共識那種價格再好兩成的情境。"),
        ("下一個要對的答案是哪一天、哪個數字?", "1/10 前公布的 12 月營收。2018 年的反轉是從營收月減開始確認的。"),
    ]
    QA = ('<div class="sect" id="7"><div class="slabel"><span class="tag">A8</span>'
          '<h2>讀者測驗|十二題</h2></div>'
          + "".join(f"<details><summary>第{i + 1}題:{q}</summary><p>✅ {a}</p></details>"
                    for i, (q, a) in enumerate(qa))
          + """<div class="card"><h4>來源與查證狀態</h4>
✓=開過原文(我或查證代理);?=只有轉述,沒對到原文<br>
✓ <a style="color:#b8ad9c" href="https://www.eetasia.com/ai-demand-tightens-high-capacitance-mlcc-supply-through-1h27/">TrendForce:高階 MLCC 缺到 2027 上半年(EE Times Asia 11/9)</a><br>
✓ <a style="color:#b8ad9c" href="https://www.bnext.com.tw/article/93509/mlcc-shortage-ai-murata-samsung-taiwan">MLCC 缺貨漲價、每張板用量、2027 稼動率與訂單出貨比(數位時代 12/15)</a><br>
✓ <a style="color:#b8ad9c" href="https://www.moneyweekly.com.tw/_Article?AID=268690">村田對價格的態度、台廠前三季數字(理財周刊 12/9)</a><br>
✓ <a style="color:#b8ad9c" href="https://uanalyze.com.tw/articles/8967257977">國巨 10/29 法說(優分析)</a> · ✓ <a style="color:#b8ad9c" href="https://uanalyze.com.tw/articles/6384458874">禾伸堂 11/10 法說(優分析)</a> · ✓ <a style="color:#b8ad9c" href="https://uanalyze.com.tw/articles/3486259138">大毅 11/11 法說(優分析)</a><br>
✓ <a style="color:#b8ad9c" href="https://finance.technews.tw/2018/10/08/yageo-revenue-september/">國巨 2018 年 9 月營收</a> · ✓ <a style="color:#b8ad9c" href="https://finance.technews.tw/2018/11/06/passive-components-market-condition/">2018 年 11 月市況與 10 月營收月減 38%</a> · ? <a style="color:#b8ad9c" href="https://finance.technews.tw/2018/12/07/yageo-november-revenue/">國巨 2018 年 11 月營收(只看到搜尋摘要)</a><br>
✓ <a style="color:#b8ad9c" href="https://developer.nvidia.com/blog/nvidia-800-v-hvdc-architecture-will-power-the-next-generation-of-ai-factories/">輝達 800V 架構(技術部落格)</a><br>
✓ <a style="color:#b8ad9c" href="https://www.threads.com/@sofartsogut/post/DW6Ur05kuJF">被動元件需求循環(Threads sofartsogut 4/9)</a>:A2 的料號對位和 A5 的看財報角度參考這篇;內容是作者的推論,我沒有拿公司文件逐條對<br>
? 禾伸堂現金增資 700 萬股:訂價與用途沒查到原文 · ? 國巨年增率有沒有含併購:沒拆 · ? 12/17 族群上漲的原因:沒查到當日可靠報導</div></div>""")

    body = A1 + A2 + A3 + A4 + A5 + A6 + A7 + QA
    html = shell(
        masthead="TW·財經報", stamp="被動元件",
        subtitle="景氣循環專刊①被動元件:缺的是高階,不是全部 · 2026/12/17",
        nav=["頭版", "這顆電容做什麼", "為什麼擴不快", "全鏈體檢", "會計的世界", "股價反映什麼", "要對的答案", "測驗"],
        ticker_html=T, body_html=body,
        footer="素材:本機價格/月營收/財報三表/集保/法人資料+TrendForce、國巨、禾伸堂、大毅公開報導 · "
               "只陳述資料與情境推算,不是買賣建議 · TW-BACKTEST 財經報")
    return save_issue("被動元件", DATE, html)


if __name__ == "__main__":
    print("saved:", build())
