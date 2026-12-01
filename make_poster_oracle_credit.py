# -*- coding: utf-8 -*-
"""觀點查證海報:甲骨文 CDS 比貝爾斯登還寬?AI 融資出問題,台廠誰有關(2026-11-25)
起因:使用者貼了一張圖(甲骨文 5 年 CDS 316bp > 貝爾斯登 2008/1 的 176bp),說「甲骨文相關的公司看起來不太妙,AI 融資出現大問題」。
外部說法是 11/25 查證後手抄:● 讀過那一篇原文,? 只有第三方轉述或我的記憶。
台廠股價與本益比每次執行都用本機日線、ai_capex_exposure 重算。
手動:python -X utf8 make_poster_oracle_credit.py"""
import glob
import math

import pandas as pd

import ai_capex_exposure as X
from poster import bignums, card, checks, row, save_poster, shell_flow, slink, ud
from twtime import now_tw

PEAK, PREV = "2026-10-06", "2026-11-13"      # 加權高點;SemiAnalysis 下修那一天
# 媒體點名「切入甲骨文 AI 供應鏈」的伺服器代工(經濟日報 2026/10/2 ●:記者的產業分析,沒有公司公告、沒有營收占比)
# 「主要/新增」的分法來自 DigiTimes 2025/9 的轉述 ?(報導寫各公司不評論)
TW = [("2317", "鴻海", "主要供應商 ?"), ("3706", "神達", "主要供應商 ?"), ("2382", "廣達", "後來新增 ?"), ("6669", "緯穎", "後來新增 ?")]
CDS, REC = 316, 0.40                          # 圖上的數字(bp);換算違約機率用的回收率假設


def px(code: str) -> pd.Series:
    f = glob.glob(f"data/{code}.TW*.csv")[0]
    return pd.read_csv(f, parse_dates=["Date"]).dropna(subset=["Close"]).set_index("Date").Close


def moves(s: pd.Series) -> tuple:
    return ((s.iloc[-1] / s[:PEAK].iloc[-1] - 1) * 100, (s.iloc[-1] / s[:PREV].iloc[-1] - 1) * 100, (s.iloc[-1] / s.iloc[-2] - 1) * 100)


def pc(x: float, d: int = 1) -> str:
    return f"{x:+.{d}f}%"


bm = pd.read_csv("data/benchmark_TWII.csv", parse_dates=["Date"]).set_index("Date").Close
MD = f"{bm.index[-1].month}/{bm.index[-1].day}"
T = X.stock_table()
T["代號"] = T["代號"].astype(str)
T = T.set_index("代號")

tb = (f'<table><tr><th>公司</th><th>和甲骨文的關係</th><th>10/6 高點<br>至今</th><th>11/13<br>至今</th><th>{MD}<br>當日</th>'
      '<th>本益比<br><small>近 3 年中位</small></th></tr>')
rows = []
for code, name, rel in TW:
    s = px(code)
    if s.index[-1] != bm.index[-1]:
        raise SystemExit(f"{code} 日線到 {s.index[-1].date()}、大盤到 {bm.index[-1].date()},不是同一天,先更新資料")
    a, b, c = moves(s)
    pe = (f'{T.loc[code, "本益比"]:.1f}<br><small>{T.loc[code, "本益比中位"]:.1f}</small>' if code in T.index else "—")
    rows.append((code, name, a, b, c))
    tb += (f'<tr><td><b>{slink(code, name)}</b> {code}</td><td><small>{rel}</small></td>'
           f'<td class="n">{ud(round(a, 1), pc(a))}</td><td class="n">{ud(round(b, 1), pc(b))}</td>'
           f'<td class="n">{ud(round(c, 1), pc(c))}</td><td class="n">{pe}</td></tr>')
ba, bb, bc = moves(bm)
tb += (f'<tr><td><b>加權指數</b></td><td><small>對照</small></td><td class="n">{ud(round(ba, 1), pc(ba))}</td>'
       f'<td class="n">{ud(round(bb, 1), pc(bb))}</td><td class="n">{ud(round(bc, 1), pc(bc))}</td><td class="n">—</td></tr></table>')
worse = [n for _, n, a, _, _ in rows if a < ba]
c_tw = card("台廠裡被點名和甲骨文有關的", tb
            + '<div class="note">名單來源:經濟日報 10/2 ● 寫鴻海、神達、廣達、緯穎「切入甲骨文 AI 供應鏈」,是記者的產業分析,'
              '<b>沒有公司公告,也沒有任何一家揭露甲骨文占營收多少</b>。散熱、電源、機殼有沒有直接供貨,我沒查到可靠來源,所以不列。'
              '本益比是系統用近四季 EPS 算的(神達不在系統的族群表裡)。</div>', f"股價到 {MD} 收盤")

annual = CDS / 1e4 / (1 - REC)
cum5 = 1 - math.exp(-annual * 5)
c_claim = card("這張圖說了什麼,查到什麼", checks([
    ("ok", "<b>方向是真的</b> ●:甲骨文、Alphabet、SpaceX、CoreWeave 的 5 年期 CDS 利差在 11/24 都創歷史新高"
           "(S&P Global Market Intelligence 資料,MoneyDJ/科技新報 11/25)"),
    ("wn", f"<b>{CDS}bp 這個數字我找不到原始報價</b> ?:它出自 ZeroHedge 11/24 的貼文和幾篇轉述。別的報導寫 11/20 盤中 327.9bp、"
           "11/24 是 355.68bp ?——各家數字不一樣,但都在 300 以上"),
    ("wn", "<b>「比貝爾斯登還寬」是 ZeroHedge 的說法</b> ●(TIKR 11/24 寫明出處),不是券商或信評的結論"),
    ("xx", "<b>CoreWeave 更嚴重</b> ●:市場隱含的 5 年違約機率 68%;2032 年到期、票面 9.625% 的債跌到 74.9 美分,發行以來最低。"
           "圖上寫 1,145bp,另有報導寫 1,232.6bp ?"),
    ("wn", "<b>不只一家</b> ●:Meta、亞馬遜、Alphabet、微軟四家的一籃子 CDS 115.6bp 也創新高;軟銀 501bp,2022/10 以來最高"),
    ("wn", f"換算(我自己算的,假設違約後收回 {REC * 100:.0f}%):{CDS}bp 約等於市場定價<b>每年 {annual * 100:.1f}%</b>、"
           f"5 年累計約 {cum5 * 100:.0f}% 的違約機率"),
]), "●=讀過原文 ?=轉述")

c_num = card("甲骨文的錢", bignums([
    ("總債務", "1,691 億美元", "8 月底 ●"),
    ("2026 會計年度", "支出 557 億", "營業現金流只有 320 億 ●"),
    ("標普評等", "BBB-", "再降一級就是垃圾級 ●"),
]) + '<div class="note">● TIKR 11/24:11/2 募了約 100 億美元股票加 100 億美元債;11/20 公司說 OpenAI 合約的資金已經到位;'
     "分析師預期自由現金流到 2028 會計年度都是負的;2027 會計年度淨現金資本支出上限 700 億美元。"
     "? 另有報導:還有 2,880 億美元資料中心租約還沒起租、不在帳上;新墨西哥州、威斯康辛州兩座資料中心可能延後,大摩警告延後會加重信用風險。</div>")

c_concl = card("結論", checks([
    ("xx", "<b>債市現在是用垃圾級在替甲骨文定價</b>:評等還是投資級(BBB-),但 300bp 以上的 CDS 是垃圾級公司的水位。"
           "這是「借錢變很貴」,還不是「還不出錢」"),
    ("wn", "<b>和貝爾斯登只有數字可以比</b>:貝爾斯登是靠隔夜借款撐住的券商、槓桿三十倍上下 ?,死於幾天內的擠兌。"
           "甲骨文有軟體本業的現金流,債多半是長期債。2007 年整個市場的 CDS 水位也比現在低,同一個數字代表的意思不一樣"),
    ("wn", "<b>傳到台廠的路徑是「支出延後」,不是「倒帳」</b>:借錢成本上升 → 資料中心蓋得慢 → 伺服器拉貨往後。"
           "法人的看法是遞延不是取消,和建置時程連動高的是伺服器代工、散熱、電源、PCB ?"),
    ("ok" if not worse else "wn",
     f"{MD} 收盤,四檔從 10/6 高點算都跌得比大盤({pc(ba)})多" if len(worse) == len(rows)
     else f"{MD} 收盤,從 10/6 高點算跌得比大盤({pc(ba)})多的有:{'、'.join(worse) or '沒有'}"),
    ("ok", "<b>我沒查到甲骨文對台廠砍單的報導</b>;查到的是資料中心工期可能延後"),
]), extra_cls="grow")

c_watch = card("接下來看什麼", checks([
    ("wn", "<b>12 月中甲骨文財報</b> ●:700 億美元的支出上限有沒有守住、OpenAI 以外的訂單有沒有增加"),
    ("wn", "<b>標普會不會再降評</b> ●:槓桿維持在 4 倍以上、或 2029 會計年度前看不到自由現金流轉正,就可能降到垃圾級 ?"),
    ("wn", "<b>四家代工的月營收</b>:12/10 前公布 11 月營收,拉貨有沒有往後,這裡最先看得到(系統的月營收分頁)"),
    ("wn", "CoreWeave 的債券價格:它借不到錢,最先受影響的是輝達的出貨,再來才是組裝廠"),
]))

c_read = card("讀這張表要注意", checks([
    ("wn", "台廠名單是媒體點名,不是公司揭露;四家各有很多別的客戶,甲骨文占多少沒有公開數字,不能從這張表推算影響金額"),
    ("wn", "CDS 的報價各家資料商不同,而且交易量小的時候跳動很大;看方向和水位,不要看個位數"),
    ("wn", "● 是我讀了那一篇原文;? 是只看到別人轉述或我自己的記憶。標 ? 的數字要用之前先找原始出處"),
]), extra_cls="risk")

date = f"{now_tw():%Y%m%d}"
html = shell_flow(
    title_html="<b>甲骨文的債被當垃圾級定價</b>:AI 融資卡住,台廠誰有關?",
    subtitle=(f"甲骨文、CoreWeave 等 5 年 CDS 在 11/24 創歷史新高;圖上的 {CDS}bp 換算約每年 {annual * 100:.0f}% 違約機率。"
              f"被點名的四家代工從 10/6 高點跌 {abs(max(r[2] for r in rows)):.0f}%~{abs(min(r[2] for r in rows)):.0f}%,大盤 {pc(ba)}"),
    brand="AI 融資",
    blocks=[("wide", row([c_claim, c_tw])), c_num, c_concl, c_watch, c_read],
    footer=(f"{date[:4]}/{date[4:6]}/{date[6:]} · 外部說法 11/25 查證後手抄(●=讀過原文 ?=第三方轉述或記憶);"
            f"股價與本益比為本機資料(到 {MD} 收盤) · 研究筆記,非投資建議"),
    kind="view")
print("saved:", save_poster("甲骨文信用", date, html))
for r in rows:
    print(r[0], r[1], [round(v, 1) for v in r[2:]])
print("TWII", [round(v, 1) for v in (ba, bb, bc)], "| annual", round(annual * 100, 2), "cum5", round(cum5 * 100, 1))
