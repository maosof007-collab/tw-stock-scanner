# -*- coding: utf-8 -*-
"""工業電腦投影片:把樹檔 ipc.json、故事檔 _story/ipc.json 和本機財報寫成一份投影片,存進報告庫。

用法(在專案根目錄):
    python -X utf8 data/industry_trees/_src/ipc/make_slides.py           # 只產到暫存檔、印頁數與超出版面的頁
    python -X utf8 data/industry_trees/_src/ipc/make_slides.py --write   # 存進報告庫(/財經報 → 🎞 投影片)
標題和每頁要講什麼是手寫的;數字從樹檔、故事檔、查證檔、本機財報讀。先跑過 merge_ipc.py --write 再跑這支。
"""
import json
import os
import re
import sys

import pandas as pd

sys.path.insert(0, os.getcwd())
HERE = os.path.dirname(os.path.abspath(__file__))
import make_paper_ipc1218 as PAPER      # noqa: E402  只 import、不產生專刊
import tree_slides as S                 # noqa: E402
import tree_story                       # noqa: E402

DATE = "20261219"
SL = pd.read_csv("data/stock_list.csv", dtype=str).set_index("code")["name"]
TREE = json.load(open("data/industry_trees/ipc.json", encoding="utf-8"))
STORY = json.load(open("data/industry_trees/_story/ipc.json", encoding="utf-8"))
I1 = json.load(open(os.path.join(HERE, "story_I1.json"), encoding="utf-8"))
LA = json.load(open(os.path.join(HERE, "links_A.json"), encoding="utf-8"))
LB = json.load(open(os.path.join(HERE, "links_B.json"), encoding="utf-8"))
N = PAPER.now_rows(PAPER.load()).set_index("代號")
N.index = N.index.astype(str)
CORE = list(N.index)
GM_DOWN, INV_BIG = int((N["dgm"] < 0).sum()), int((N["inv_g"] >= 90).sum())
REV_MED, INV_MED = float(N["rev_g"].median()), float(N["inv_g"].median())
VOL, MAR, DGP = float(N["vol"].sum()), float(N["mar"].sum()), float(N["d_gp"].sum())
SUM = tree_story.summary(STORY)
MAP = TREE["map"]
MEMBERS = {str(m[0]) for key in ("trunk", "branches") for seg in TREE[key] for m in seg["members"]}
LOCAL = ("本機財報(18 家,到 2026 年第三季)", "", "")
ALL = ([x for x in STORY["demand"]["items"]] + [f for p in STORY["players"] for f in p["facts"]] + STORY["prices"] + STORY["walls"] + STORY["timeline"]
       + LA.get("links", []) + LB.get("links", []) + LA.get("robot_hosts", []) + LA.get("claims", []) + LB.get("claims", []) + I1.get("demand", []) + I1.get("prices", []))


def src(label: str, kw: str) -> tuple:
    """出處:找第一筆內容含 kw 的查證條目,回傳 (文字, 網址, ✓或?)。找不到就停,不要默默漏掉。"""
    for x in ALL:
        if kw in " ".join(str(x.get(k, "")) for k in ("text", "what", "say", "customer", "name", "item", "title", "model")):
            return (label, x.get("src", ""), x.get("flag", ""))
    raise SystemExit(f"找不到出處:{kw}")


def mid(name_kw: str):
    """TrendForce 一季的漲跌幅,取區間中點(找不到回 None)。"""
    for x in I1.get("prices", []):
        if name_kw in x.get("name", ""):
            m = re.search(r"季(增|減)\s*(\d+)[–-](\d+)%", x.get("to", ""))
            if m:
                v = (int(m.group(2)) + int(m.group(3))) / 2
                return v if m.group(1) == "增" else -v
    return None


neg = lambda s: s.replace("-", "−")
nm = lambda c: SL[c]
P = []          # 一頁一頁放進來

# 1 封面
P.append(S.cover("產業樹|工業電腦", "工業電腦:營收多三成,<br>是真的有人要用,還是怕缺料先下單?", "板卡系統・網安硬體平台・強固電腦・POS",
                 [f"2026-12-19 整理|財報到 2026 年第三季、營收到 11 月|{len(MEMBERS)} 檔、{len(MAP['links'])} 條供貨連結",
                  f"{SUM['items']} 條說法,{SUM['opened']} 條開過原文。每頁最下面有出處:✓=開過原文、?=只看到摘要",
                  "完整內容與考題在 app 的「產業樹」頁(tree=ipc);18 家財報拆解在 12/18 工業電腦專刊"]))

# 2 結論
P.append(S.bullets("先講結論", "多賺的是營收變大,不是價差;要盯的是營收撐不撐得住", [
    ("這一波不是賺價差", neg(f"18 家裡 {GM_DOWN} 家毛利率比去年低。毛利多的 {DGP:.0f} 億元全部來自營收變大,毛利率變動是扣分的({MAR:+.0f} 億)。")),
    ("營收變大裡,有量也有價", "只有研華公布拆法:前九個月成長 49.1 個百分點,出貨量 28.6、漲價 20.5。"),
    ("存貨長得比營收快三倍", neg(f"存貨年增中位數 {INV_MED:+.0f}%、營收 {REV_MED:+.0f}%。研華說超過四成客戶把下半年的單一次下完。")),
    ("上一次這樣之後,營收掉、毛利率反而升", "2023 年有資料的 16 家裡 12 家營收衰退;德國同業 Beckhoff 隔年營收少 33%。"),
    ("接下來先看零件價格", "TrendForce 估儲存型快閃記憶體 2027 年第一季先轉跌,DRAM 要到 2028 年第一季。"),
], [LOCAL, src("研華 11 月法說", "出貨量貢獻 28.6"), src("TrendForce", "NAND 會比 DRAM 先轉跌")]))

# 3 三種生意
board = [c for c in ("2395", "6166", "6579", "2397", "3088", "3479", "3022", "8234", "8050")]
P.append(S.cols("產業長什麼樣", "工業電腦不是一種生意,是三種", [
    ("通用板卡與系統(9 家)", ["把處理器、記憶體做成板子或無風扇的盒子,賣給各行各業的設備商", "客戶最分散,一個料號賣五到十年", "研華、凌華、研揚、友通、艾訊、安勤、威強電、新漢、廣積",
                      neg(f"前三季營收年增中位數 {N.loc[board, 'rev_g'].median():+.0f}%,毛利率 {int((N.loc[board, 'dgm'] < 0).sum())} 家比去年低")]),
    ("替資安軟體商做硬體(3 家)", ["軟體商寫防火牆軟體,台廠設計製造盒子、貼客戶的牌子出貨", "客戶少而大,名字都不公開", "網安占營收:其陽 72%、立端 70%、瑞祺電通 66%", "立端 2025 年三家客戶就占 37.6%"]),
    ("強固電腦與 POS(4 家)", ["軍警與戶外用的筆電平板(標案),收銀與自助結帳機(代工)", "神基:強固約一半,其中政府占五成", "融程電:國防等「其他」類 51%", "飛捷幾乎全是 POS;振樺電 POS 只占兩成"]),
], [("12/15 查證的 18 家營收組成(各家法說、年報)", "", "✓"), LOCAL, src("其陽 12/18 法說", "聚焦第二與第三線")],
    note="另外兩家:樺漢只有 45.7% 是工業電腦硬體(半導體廠務工程占 42.6%);宸曜做邊緣 AI 與無人載具電腦(AI 邊緣電腦約 42%)。名字是工業電腦,不一定整家都是。", colors=[S.NAVY, S.RED, S.GOLD]))

# 4 產業鏈
SHORT = {"處理器與 AI 模組": ("最貴、最不能換的零件;台廠全是買方", "Intel、AMD、NVIDIA"), "工控記憶體與儲存": ("寬溫、十年不改料;價格跟記憶體大盤走", "三星、SK 海力士、美光"),
         "嵌入式板卡與系統(通用型)": ("少量多樣,賣給設備商", "Beckhoff、西門子、Kontron"), "邊緣 AI 主機與強固嵌入式": ("裝得下繪圖處理器、不怕震動高溫", "多用 NVIDIA Jetson 平台"),
         "網安與網通硬體平台": ("替資安軟體商做盒子", "客戶類型:Fortinet、Palo Alto 這一類"), "強固型電腦": ("摔不壞的筆電平板,標案為主", "Panasonic、Dell、Zebra"),
         "POS 與自助機台": ("收銀機、自助結帳機,代工", "客戶類型:NCR Voyix、Toast"), "系統整合、廠務與服務": ("連軟體、工程一起包,毛利率低", "Kontron")}
rows = []
for seg in TREE["trunk"]:
    if seg["stage"] in SHORT:
        names = "、".join(m[1] for m in seg["members"][:9]) or "—(台廠在這一站是買方)"
        rows.append([seg["stage"].replace("(通用型)", ""), SHORT[seg["stage"]][0], SHORT[seg["stage"]][1], names])
P.append(S.table("產業長什麼樣", "從零件到終端:台廠站在中間,上游的價格和交期都在別人手上", ["站別", "做什麼", "國外大廠或客戶類型", "樹上的台廠"], rows,
                 [("樹檔 ipc.json(成員角色來自各家法說與年報)", "", "✓")], size=16, widths=["190px", "300px", "250px", ""]))

# 5 平常長多快
P.append(S.hbars("需求是真是假 ①", "全球一年長 3–8%,台廠今年長三成:多出來的要解釋", [
    ("全球市場(GMI 估,到 2035 年每年)", 3, "", S.MUTED),
    ("全球市場(Mordor 估,2026–2031 年每年)", 7.5, "", S.MUTED),
    ("美國 Zebra 第三季(扣掉併購)", 11.3, "", S.MUTED),
    ("台廠 2026 全年(DIGITIMES 4 月時估)", 12, "", S.MUTED),
    ("美國 Fortinet 第三季(產品營收是 +37%)", 20, "", S.MUTED),
    ("台廠 18 家前三季中位數(實際)", REV_MED, "", S.GOLD),
], [src("Global Market Insights", "Global Market Insights 估"), src("Mordor", "Mordor Intelligence 估"), src("DIGITIMES", "DIGITIMES 統計"), src("Zebra", "Zebra 2026Q3"), src("Fortinet", "Fortinet 2026Q3"), LOCAL],
    note="多出來的有三塊:漲價、提前下單、真的新需求。後面幾頁一塊一塊看。GMI=Global Market Insights。研究機構的口徑不含網安設備、POS、強固筆電,只能當量級參考。", lw=400, fmt="{:+.1f}", gap=20, bh=28))

# 6 漲價
P.append(S.big("需求是真是假 ②", "第一塊是漲價:研華的成長約四成來自價格", "20.5", "個百分點來自漲價<br>研華前九個月營收年增 49.1%,<br>出貨量貢獻 28.6 個百分點", [
    ("研華", "2025 年 10 月宣布板類約 +4%、系統約 +8%(這一句只看到摘要);另跟大客戶談好隨記憶體報價調整的價格機制。"),
    ("神基", "強固電腦上半年漲 20–30%,前三季強固營收只年增 16%。"),
    ("振樺電", "法說簡報寫已把成本反映到售價,但屬於轉嫁、沒有額外利潤;毛利率 49.3% → 40.2%。"),
    ("其他 15 家", "沒有公布價和量怎麼拆,不能替它們估。"),
], [src("研華 11 月法說(財報狗整理)", "出貨量貢獻 28.6"), ("神基、融程電(經濟日報)", "https://udn.com/news/story/6851/9428618", "✓"), LOCAL]))

# 7 提前下單
P.append(S.bullets("需求是真是假 ③", "第二塊是提前下單:客戶怕拿不到貨,先把單下完", [
    ("研華 3 月", "超過四成客戶把下半年的單一次下完。記憶體是配額供應,研華只拿得到訂單的四到六成。"),
    ("研華在手訂單", "3 月 11.3 億美元 → 11 月約 25 億美元。公司說客戶是搶配貨順位,貨沒有提前出。"),
    ("融程電", "美系客戶為了躲漲價,一次下單到 2027 年底。"),
    ("買方也在囤", "美國 POS 商 Toast 的存貨從 1.14 億增到 2.44 億美元,財務長說是策略性多買多放。"),
    ("接單出貨比", "研華 1.64(美國 2.12)、友通 1.6、研揚約 1.5、凌華上半年 1.5、立端超過 1.5、瑞祺電通 1.36。"),
], [src("研華(商周)", "超過四成客戶"), src("研華 11 月法說", "搶配貨順位"), ("融程電(經濟日報)", "https://udn.com/news/story/7240/9439411", "✓"), src("Toast 法說", "Toast 存貨")],
    note="接單出貨比是公司自己說的。缺料時客戶會重複下單,這個數字會虛胖;要拿去對下一季的營收和存貨。", size=19))

# 8 存貨 vs 營收
d = N.sort_values("inv_g", ascending=False)
P.append(S.hbars2("需求是真是假 ④", f"18 家裡 {INV_BIG} 家存貨多了九成以上,長得比營收快三倍", [(nm(c), float(r.inv_g), float(r.rev_g)) for c, r in d.iterrows()],
                  ("存貨年增(2026 年第三季底)", "營收年增(前三季)"), [LOCAL],
                  note=neg(f"中位數:存貨 {INV_MED:+.0f}%、營收 {REV_MED:+.0f}%。存貨變多有兩件事疊在一起:備的料變多,同樣的料也變貴。")))

# 9 真需求
P.append(S.table("需求是真是假 ⑤", "第三塊是真的有人要用:半導體設備、邊緣 AI、國防、資安", ["誰", "數字", "要注意"], [
    ["研華", "高階邊緣 AI 占營收 24.5%、年增 109%;半導體今年以來接單出貨比 2.62", "半導體約占營收 15%,是管理層估計"],
    ["凌華", "「半導體設備與工廠自動化」前 11 月年增 74%", "是成長率,沒有給占比"],
    ["宸曜", "AI 邊緣電腦約占 42%;國防約兩成(8 月副總說法)", "6 月法說講的是約一成"],
    ["Fortinet(資安客戶群)", "第三季產品營收年增 37%", "上半年約 10 個百分點是漲價"],
    ["Kontron(歐洲同業)", "上半年航太與國防營收年增 31.8%", "整體營收是下滑的"],
    ["Zebra(美國同業)", "扣掉併購成長 11%,行動電腦部門 15%", "同樣在漲價,成長比台廠低很多"],
    ["Check Point(反例)", "產品營收年減約 19%", "資安硬體不是每一家都好"],
], [src("研華 11 月法說", "接單出貨比 1.64:美國"), src("宸曜(Taipei Times)", "無人機廠與軍用"), src("Fortinet", "Fortinet 2026Q3"), src("Kontron 半年報", "航太與國防營收年增 31.8%"), src("Zebra", "Zebra 2026Q3"), src("Check Point", "Check Point 2026Q3")],
    note="新需求占整體營收多少,給得出數字的只有研華和宸曜。", widths=["230px", "", "330px"]))

# 10 不是賺價差
P.append(S.lines("價格往哪走 ①", "賺價差的毛利率長這樣(威剛);工業電腦沒有一家是這個形狀", ["2025 年第三季", "第四季", "2026 年第一季", "第二季", "第三季"],
                 [("威剛(記憶體模組)", [22.8, 48.4, 55.7, 42.1, 35.9]), ("研華", [38.9, 39.8, 39.1, 37.7, 36.7])], [("本機財報(單季毛利率)", "", "")],
                 note=neg(f"18 家前三季毛利合計多 {DGP:.0f} 億元:營收變大貢獻 {VOL:+.0f} 億、毛利率變動貢獻 {MAR:+.0f} 億。{GM_DOWN} 家毛利率比去年低:把成本原價轉給客戶,售價變大、每台賺的錢不變,毛利率就被稀釋。")))

# 11 記憶體價格
Q = ["2025Q3", "2025Q4", "2026Q1", "2026Q2", "2026Q3", "2026Q4", "2027Q1"]
dram = [mid(f"DRAM 合約價(一般型,DDR4+DDR5 合計){q}") if q == "2025Q3" else mid(f"DRAM 合約價(一般型){q}") for q in Q]
nand = [mid(f"NAND Flash 合約價 {q}") for q in Q]
assert sum(v is not None for v in dram) >= 6 and sum(v is not None for v in nand) >= 6, (dram, nand)
P.append(S.vbars("價格往哪走 ②", "記憶體的漲幅已經在收斂;儲存估 2027 年第一季先轉跌", [q.replace("Q", " 年第 ") + " 季" for q in Q],
                 [("DRAM 合約價(每季漲跌)", dram), ("儲存型快閃記憶體合約價", nand)],
                 [src("TrendForce(DRAM 2027 展望)", "2027 年漲幅逐季縮小"), src("TrendForce(媒體轉述,儲存)", "NAND 會比 DRAM 先轉跌")],
                 note="取 TrendForce 每季區間的中點;只有 2025 年第四季的 DRAM 是實際值,其餘是季初預估。DRAM 2027 年第一季沒有公開數字,只說漲幅再縮小;基本情境是 2027 下半年持平、2028 年第一季才跌。"
                      "其他零件:處理器約漲 10–20%、電路板約漲 15–20%(研華說法),NVIDIA Jetson 模組 7 月漲 33–101%。", h=300))

# 12 上一次
P.append(S.cols("價格往哪走 ③", "上一次缺料結束之後:營收掉,毛利率反而升", [
    ("台廠 2023 年", ["有資料的 16 家裡 12 家營收衰退", "營業利益中位數少 14%", "毛利率卻有 14 家上升:零件便宜了,原價轉嫁的稀釋消失", "出問題的是營收,不是毛利率"]),
    ("德國 Beckhoff", ["2021–2023 三年累計成長超過 80%", "2024 年營收 17.5 → 11.7 億歐元,少 33%", "公司自己說前三年是「過度的榮景」", "2025 年回升 6%;從高點到回穩約兩年"]),
    ("美國 Rockwell", ["2024 年 3 月執行長還在說:設備商客戶在消化缺料時多訂的庫存", "缺料高峰在 2022 年,拖了一年半以上", "同場另一家公司說:工業下行通常訂單連續年減 4 到 6 季"]),
], [LOCAL, src("Beckhoff 2024 年度", "過度的榮景"), src("Beckhoff 2025 年度", "拋在後面"), src("Rockwell(2024-03)", "多訂")], colors=[S.NAVY, S.GOLD, S.MUTED]))

# 13 誰最痛
TYPE_READ = {"利益放大": "營業利益增幅是營收的 1.5 倍以上,靠費用率下降。營收一掉,這一段會還回去", "跟營收差不多": "營業利益跟營收一起長", "營收變大沒多賺": "漲價或代採購把營收撐大,沒有留下利潤",
             "去年基期高": "去年有大專案墊高基期", "獲利太小": "去年營業利益不到 1 億元;存貨一跌價就可能吃掉一整年"}
rows = []
for g in STORY["positions"]["groups"]:
    cs = sorted(g["codes"], key=lambda c: N.loc[c, "cut10"])
    cell = "、".join(f"{nm(c)} <b>{N.loc[c, 'cut10']:.0f}%</b>" for c in cs)
    rows.append([f"{g['name']}({len(cs)} 家)", cell, TYPE_READ[g["name"]]])
P.append(S.table("台廠位置", "同一個族群,零件跌價時會走成兩種樣子", ["今年多賺的錢從哪來", "公司(數字=存貨打九折,等於一年營業利益的幾成)", "怎麼讀"], rows, [LOCAL],
                 note="數字是算術,不是預測會跌一成。分類用 2026 前三季對去年同期:營業利益增幅是營收增幅的幾倍;門檻(0.8 倍、1.5 倍)是我訂的,剛好在線上的公司換個門檻就換一類。", size=16.5, widths=["200px", "", "360px"]))

# 14 客戶
P.append(S.table("誰賣給誰", "客戶多半不具名:查得到名字的買方只有這幾家", ["台廠", "買方", "賣什麼", "誰說的"], [
    ["樺漢", "NCR Voyix", "自助結帳機與 POS 硬體的設計、製造、供貨", S.chip("公司", "✓") + "NCR 自己的新聞稿"],
    ["樺漢", "ASML", "客製設備(集團的廠務與設備那一塊)", S.chip("法人", "✓") + "法人整理,沒有金額"],
    ["神基", "Rheinmetall(德國聯邦國防軍)", "士兵系統用的強固平板與筆電;已超過 1,000 台,預計 2027 年中前超過 4,000 台", S.chip("公司", "✓") + "神基官方案例"],
    ["融程電", "Daimler Truck、Continental", "車輛診斷用的強固平板,專案續約", S.chip("公司", "✓") + "法說摘要"],
    ["安勤", "三大醫療影像廠「其中一家」", "心導管伺服器,一年約 6,000 台", S.chip("公司", "✓") + "公司沒說是哪一家"],
    ["晶達", "臺灣高鐵、臺北捷運、矽谷捷運", "車廂顯示器", S.chip("公司", "✓") + "法說點名"],
    ["立端", "Palo Alto Networks", "預先驗證過的網路設備硬體", S.chip("媒體", "✓") + "媒體寫的,公司沒證實"],
], [src("NCR Voyix 新聞稿", "NCR Voyix 新聞稿"), src("神基案例", "Rheinmetall"), src("融程電法說", "Daimler Truck"), src("安勤(鏡週刊)", "其中一家"), src("晶達法說", "臺灣高鐵"), src("立端(經濟日報)", "Palo Alto Networks(PANW)")],
    note="查不到名字的:網安三家的資安軟體商客戶、瑞祺電通的美系雲端客戶、宸曜與融程電的國防客戶、振樺電的半導體測試客戶、飛捷的支付型 POS 客戶。所以神經圖的線多半連到「哪一種客戶」。",
    size=16, widths=["80px", "250px", "", "250px"]))

# 15 全球對手與客戶群
tagc = {"客戶群": "#0E7490", "對手": S.GOLD, "上游": "#7C3AED"}
rows = [[html_name, f"<span class='tag' style='background:{tagc.get(p['stage'], S.MUTED)}'>{p['stage']}</span>", p["headline"]]
        for p in STORY["players"] for html_name in [S.E(p["name"].replace("(Digital Industries)", "").replace("(嵌入式與 PC 處理器)", "").replace(" Technologies", "").replace(" Automation", ""))]]
P.append(S.table("全球對手與客戶群", "國外同業和客戶群:有人創高,有人還在谷底", ["公司", "", "現在的狀況(一句話)"], rows,
                 [src("Kontron", "在手訂單 27.52 億歐元"), src("Fortinet", "總營收 20.8 億美元"), src("Palo Alto", "產品營收 5.95 億美元"), src("Check Point", "觸底"), src("Zebra", "記憶體零件價格會一路漲")],
                 note="客戶群=台廠賣東西的對象;對手=同一站的國外同業;上游=台廠買料的地方。每家的細節與出處在產業樹頁「全球對手與客戶群」分頁。", size=16.5, widths=["200px", "86px", ""]))

# 16 機器人
hosts = {}
for h in sorted(LA.get("robot_hosts", []), key=lambda h: h.get("flag") != "✓"):
    hosts.setdefault(str(h["code"]), h)
rows = [[nm(c), S.E(re.sub(r"[((].*?[))]", "", h.get("model", ""))), ("<b class='gold'>已有客戶導入,但不是機器人客戶</b>" if h.get("shipped") == "已出貨" else "只發表產品") + ("(只看到摘要)" if h.get("flag") != "✓" else "")]
        for c in ("2395", "6166", "8234", "6579", "6245", "2417", "5474") for h in [hosts.get(c)] if h]
P.append(S.table("題材 vs 營收", f"機器人還是題材:{len(rows)} 家發表了 Jetson Thor 主機,沒有一家說已出貨給機器人客戶", ["公司", "主機", "狀態"], rows,
                 [src("研華新聞稿", "早期樣品可提供"), src("凌華新聞稿", "DLAP-711 給人形機器人"), src("研揚", "BOXER-8741AI"), src("聰泰(優分析)", "取代笨重的小型伺服器")],
                 note="機器人占營收:凌華年中說約 6–7%、10 月報導寫 7–8%,公司說 2028 年起才有較明顯貢獻;研華說今年成長兩到三倍但基期小;樺漢說獲利貢獻要到 2030 年前後。"
                      "已經有出貨的:友通(歐美機器手臂客戶,三個專案的第一個已量產)、威強電(中國人形機器人控制器,量很小)。宸曜的 HRT-300 只看到搜尋摘要,沒列進表。", size=17, widths=["120px", "440px", ""]))

# 17 政策牆
P.append(S.cols("政策牆", "關稅目前多半豁免或 15%;國防採購和歐盟資安規定是新門檻", [
    ("美國關稅", ["半導體關稅第一階段(1/15 生效):只課裝了特定高階晶片的產品,民用工業用途豁免", "台美協定:15%、不疊加(要等雙方完成國內程序)", "301 關稅提案(11/25):台灣最高 15%,電腦(稅號 8471)在豁免清單裡;還不是定案"]),
    ("美國國防採購", ["2026 年度國防授權法:國防部不得買「中國擁有或控制」的廠商做的電腦,在哪裡生產都一樣", "2027 年中起:武器系統不得含中國軍事企業的零件,要追到二、三級供應商"]),
    ("歐盟", ["網路韌性法:2026-09-11 起,被實際利用的漏洞要通報(已經開始)", "2027-12-11 全面適用:含數位元件的產品沒有合規標誌不能賣", "立端說這是舊硬體換新的理由之一"]),
], [src("白宮公告(EY 整理)", "特定先進運算晶片"), src("USTR", "最惠國稅率或 15%"), src("301 提案", "USTR 對 14 個經濟體"), src("國防授權法(律師事務所整理)", "第 850 條"), src("歐盟執委會", "2027-12-11 起主要義務")],
    note="查不到的:工業電腦進美國現在實際繳多少,沒有任何開過的頁面給明確答案;也沒有公司或法人把訂單歸因於國防授權法。", colors=[S.NAVY, S.RED, S.GOLD]))

# 18 營收
Y = tree_story.ytd(CORE).sort_values("ytd", ascending=False)
P.append(S.hbars("營收有沒有跟上", f"今年累計營收 {int((Y['ytd'] > 0).sum())} 家成長;要看的是 12 月之後撐不撐得住", [(nm(c), float(r.ytd), neg(f"11 月單月 {r.m:+.0f}%"), None) for c, r in Y.iterrows()],
                 [("本機月營收(1–11 月累計對去年同期)", "", "")],
                 note="累計營收是整家公司的。艾訊 10 月單月新高 10.12 億元、11 月回落到 8.09 億元;飛捷 11 月比 10 月少 17.5%(這一句只看到摘要)。各家「題材占營收多少」在產業樹頁「營收有沒有跟上」分頁。",
                 lw=110, fmt="{:+.1f}", gap=5, bh=15))

# 19 時間點
P.append(S.steps("要盯的時間點", "先看營收,再看存貨,最後才是毛利率", [
    ("2027-01-10", "12 月營收:研華、凌華、友通有沒有維持 11 月的水準", "月營收公告", ""),
    ("2027-01", "研華第四季營收有沒有落在財測 9.7–9.9 億美元、毛利率 36–38%", "研華 11 月法說", ""),
    ("2027 年第一季", "儲存型快閃記憶體合約價是不是轉為季減 0–5%", "TrendForce(媒體轉述)", ""),
    ("2027-03-31", "第四季財報:存貨是再增還是開始降,有沒有認列存貨跌價損失", "財報", ""),
    ("2027 年第二季", "友通第二個 NVIDIA 相關專案量產;研揚單季營收破 40 億元", "友通、研揚法說", ""),
    ("2027 年", "神基:無人機地面站占強固電腦 5–10%", "神基 11 月法說", "目標從 8–12% 下修過"),
    ("2027 下半年", "DRAM 合約價是不是持平(悲觀情境是第四季就開始跌)", "TrendForce", ""),
    ("2027-12-11", "歐盟網路韌性法全面適用", "歐盟執委會", ""),
    ("2028 年第一季", "DRAM 合約價開始下跌(TrendForce 的基本情境)", "TrendForce", ""),
], [src("研華 11 月法說", "營收是否落在財測"), src("TrendForce", "2027 年漲幅逐季縮小")], note="這些日期是公司自己講的或官方程序。完整 34 個時間點在產業樹頁「要盯的時間點」分頁,會照當天日期分成已到期、90 天內、更後面。"))

# 20 看法
P.append(S.bullets("我的看法(是推測,不是事實)", "該問的不是「毛利率哪裡來」,是「營收撐不撐得住」", [
    ("順序", "我猜營收先動、毛利率後動:客戶先停止提前下單,高價庫存要賣一到兩季。中間那一兩季最難看,2023 年上半年就是這個樣子。"),
    ("跟 2022 年不一樣的地方", "多了半導體設備、邊緣 AI、國防。但給得出占比的只有研華和宸曜,其他公司的新需求還分不出是題材還是營收。"),
    ("漲價那一塊會先消失", "研華的成長約四成是漲價。零件轉跌之後,這一塊營收不用少賣一台就會縮。"),
    ("同一個族群會走成兩種", "獲利厚、存貨相對小的撐得住;獲利薄、存貨大的,跌價一成就可能吃掉一整年。"),
], [("我的判斷,用上一頁的時間點來對", "", "")], size=19.5))

# 21 限制
P.append(S.bullets("查不到的,和這份的限制", "哪些地方還不能當成已知", [
    ("關稅", "工業電腦進美國現在實際繳多少,沒有答案。"),
    ("客戶名字", "網安三家、國防、半導體測試、支付型 POS 的客戶都不具名;連線只能連到應用別。"),
    ("價和量", "只有研華公布成長裡多少是漲價。其他 17 家我沒有替它們估。"),
    ("✓ 的意思", "查證時開過那一頁。是查證程式開頁後回報的,我沒有逐條再開一次原文;有些是第三方整理的法說摘要。"),
    ("? 的意思", "只看到搜尋摘要,或原站擋自動讀取。"),
    ("不是投資建議", "這份只整理事實、公司說法和算術,沒有目標價。"),
], [(f"{SUM['items']} 條說法:公司 {SUM['by']['公司']}、官方 {SUM['by']['官方']}、法人與研究機構 {SUM['by']['法人'] + SUM['by']['研究機構']}、媒體 {SUM['by']['媒體']}、本機 {SUM['by']['本機']}", "", "")], size=19))

DOC = S.build("工業電腦產業研究", P)
if "--write" in sys.argv:
    print("saved:", S.save("工業電腦", DATE, DOC))
else:
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.environ.get("TEMP", "."), "slides_ipc.html")
    open(out, "w", encoding="utf-8").write(DOC)
    print("試產:", out)
print(len(P), "頁")
