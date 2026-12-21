# -*- coding: utf-8 -*-
"""把工業電腦的查證結果合併成樹檔 data/industry_trees/ipc.json 和故事檔 data/industry_trees/_story/ipc.json。

用法(在專案根目錄):
    python -X utf8 data/industry_trees/_src/ipc/merge_ipc.py            # 只印結果、不寫檔
    python -X utf8 data/industry_trees/_src/ipc/merge_ipc.py --write    # 驗證全過才寫檔

來源(都在這個資料夾):
    research_A/B/C.json  2026-12-15 查的 18 家「營收是怎麼組成的」(產品別、應用別、地區別、客戶、最新說法)
    links_A.json         2026-12-19 查的板卡系統廠:具名客戶、Jetson Thor 主機、候選公司、最新說法
    links_B.json         2026-12-19 查的網安平台/強固/POS:具名客戶、候選公司(含工控記憶體)、最新說法
    story_I1.json        2026-12-19 查的產業層:需求、全球對手、零件價格、政策、時間表
    (links_*、story_I1 缺檔時照樣能跑,只是少那幾塊)
另外讀本機財報:make_paper_ipc1218.now_rows()(2026 前三季對去年同期的拆解、存貨、類型)。
樹檔和故事檔不要手改。要補一家公司或一條連結:改上面的來源檔或這支腳本裡的手寫區,再跑一次。
"""
import json
import os
import re
import sys
from urllib.parse import urlparse

import pandas as pd

sys.path.insert(0, os.getcwd())
HERE = os.path.dirname(os.path.abspath(__file__))
SL = pd.read_csv("data/stock_list.csv", dtype=str).set_index("code")["name"]
TODAY = "2026-12-19"


def _load(name, default):
    p = os.path.join(HERE, name)
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else default


RES = {c["code"]: c for k in "ABC" for c in _load(f"research_{k}.json", {"companies": []})["companies"]}
LA, LB, I1 = _load("links_A.json", {}), _load("links_B.json", {}), _load("story_I1.json", {})
ADJ = {str(a["code"]): a for a in LA.get("adjacent", []) + LB.get("adjacent", [])}


def i1(kind: str, kw: str) -> dict:
    """story_I1 裡第一筆文字含 kw 的條目(找不到回空 dict)。"""
    return next((x for x in I1.get(kind, []) if kw in str(x.get("text", "")) + str(x.get("name", "")) + str(x.get("what", ""))), {})


def main_src(code: str) -> str:
    """這家公司 12/15 查證時開過的第一個來源(多半是法說備忘)。"""
    for s in RES.get(code, {}).get("sources", []):
        if s.get("opened") and str(s.get("url", "")).startswith("http"):
            return s["url"]
    return ""


U_ADV_HIKE = "https://uanalyze.com.tw/articles/3532937731"
U_PPV = "https://udn.com/news/story/6851/9428618"
U_ROUND = "https://udn.com/news/story/7240/9439411"
U_NET = "https://money.udn.com/money/story/5607/9317014"

# ── 本機財報(2026 前三季對去年同期)──────────────────────────────
import make_paper_ipc1218 as PAPER                       # noqa: E402  只 import、不產生專刊

N = PAPER.now_rows(PAPER.load()).set_index("代號")
N.index = N.index.astype(str)
CORE = [str(c) for c in PAPER.CODES]
GM_DOWN = int((N["dgm"] < 0).sum())
OPX_DOWN = int((N["opx26"] < N["opx25"]).sum())
REV_MED, INV_MED = float(N["rev_g"].median()), float(N["inv_g"].median())
VOL, MAR, DGP = float(N["vol"].sum()), float(N["mar"].sum()), float(N["d_gp"].sum())
INV_BIG = int((N["inv_g"] >= 90).sum())
DIO_MED = float(N["dio"].median())

# ── 成員:主名單 18 家(角色、主業程度、占比都來自 12/15 查證檔)──────────────
#   lv:A=主業就是工業電腦 B=大約一半 C=上游或對照
CORE_SEG = {
    "board": ["2395", "6166", "6579", "2397", "3088", "3479", "3022", "8234", "8050"],
    "edge": ["6922"], "netsec_hw": ["6245", "6416", "3564"], "rugged": ["3005", "3416"], "pos": ["6206", "8114"], "si": ["6414"],
}
ROLE = {
    "2395": ("全球最大的工業電腦廠:嵌入式板卡與系統、工業物聯網、邊緣 AI 伺服器;沒有單一客戶超過一成", "A", "高階邊緣 AI 24.5%、半導體相關約 15%(2026 前三季);另有服務約兩成"),
    "6166": ("模組化電腦、顯示運算、邊緣運算平台、運動控制;美國是最大市場", "A", "機器人約 6–7%(2026 年中)"),
    "6579": ("華碩集團:嵌入式板卡與系統各半,另有 UP 開發板;子公司醫揚、捷波", "A", "AI 營收 23%(2026 前 10 個月)"),
    "2397": ("佳世達集團:工業板卡與系統,加上自動化通路與設備耗材", "B", "板卡與系統 59%、自動化通路 28%、設備耗材 13%(2025)"),
    "3088": ("嵌入式板卡、系統、工業平板;外銷八成以上,美洲最大", "A", "自動化與交通 50%、博弈約 12%、零售 10%、網通 8%、醫療 6–7%"),
    "3479": ("仁寶轉投資:嵌入式與工業電腦,美洲的醫療、博弈、零售專案為主", "A", "醫療 27%、博弈 19%、零售 18%、工業 10%(2025)"),
    "3022": ("邊緣運算、醫療、網通、代工設計四塊;終端很大一部分在美國", "A", "邊緣運算 31%、醫療 30%、網通 25%、代工設計 14%(2026 前三季)"),
    "8234": ("網通與網安硬體平台,加上物聯網自動化(含機器人控制器)、車載電腦", "A", "網通 33%、物聯網自動化 31%、車載 15%、智能監控 15%(2026 前三季)"),
    "8050": ("名義上是工業主機板,實際八成是替網通客戶做的高階系統", "A", "網通 51.6%、工業自動化 28.1%、零售 15.8%(2026 上半年)"),
    "6922": ("無風扇強固電腦與邊緣 AI 電腦:自駕與無人載具、國防專案", "A", "AI 邊緣電腦約 42%;軍工 6 月法說約一成、8 月副總對媒體說約兩成"),
    "6245": ("替資安軟體商設計製造防火牆、SD-WAN 等硬體平台;台達電是最大股東", "A", "網安 70%、AI 相關 15%、SD-WAN 12%(2026 前三季)"),
    "6416": ("網安與 SD-WAN 硬體平台的設計製造,另有資安託管服務", "A", "網安 66%、SD-WAN 21%(2026 前三季)"),
    "3564": ("網安硬體平台,客戶是第二、三線的資安軟體商;中國占三成;AI 伺服器小量出貨", "A", "網安 72%(2026 前三季,去年同期 86%)、邊緣與伺服器 22%"),
    "3005": ("聯華神通集團:一半是強固型電腦(Getac),另一半是機構件與航太扣件", "B", "強固電腦約一半,其中政府占五成"),
    "3416": ("強固型平板與顯示器:國防地面控制站、倉儲物流、醫療、車輛診斷", "A", "國防等其他類 51%、倉儲物流 20%、醫療 15%、車輛診斷 14%(2026 目標口徑)"),
    "6206": ("POS 終端機、自助結帳機、支付終端的設計製造,以代工為主", "A", "幾乎全部是 POS 與自助機台;支付型 POS 全年占比法人估 20%"),
    "8114": ("子公司瑞傳替客戶做嵌入式設備(AI 半導體測試平台、醫療、網通),加上 POS 與自助機台", "A", "瑞傳嵌入式代工 79%、POS 與自助機台 21%(2025 前三季)"),
    "6414": ("鴻海集團:工業電腦硬體、半導體廠務工程(帆宣)、軟體三塊;持有奧地利 Kontron 近 49%", "B", "工業電腦硬體 45.7%、廠務 42.6%、軟體 11.7%(2026 前三季)"),
}
# 候選公司(查證判定「在鏈上」才進樹):links_A 沒給站別的,這裡指定
ADJ_SEG = {"6570": "board", "3594": "board", "6569": "board", "6161": "board", "4995": "board", "2417": "edge", "5474": "edge", "6196": "si"}
STAGE_SEG = {"強固電腦": "rugged", "POS 與行動終端": "pos", "工控記憶體與儲存": "mem", "記憶體模組(對照組)": "memmod"}


def adj_seg(a: dict) -> str:
    return STAGE_SEG.get(a.get("stage", ""), ADJ_SEG.get(str(a["code"]), ""))


SEG_MEM = {k: [] for k in ("mem", "board", "edge", "netsec_hw", "rugged", "pos", "si", "memmod")}
for seg, cs in CORE_SEG.items():
    for c in cs:
        r, lv, share = ROLE[c]
        SEG_MEM[seg].append([c, SL[c], r, "✓", lv, share])
EXCLUDED = []
for c, a in ADJ.items():
    seg = adj_seg(a)
    if c not in SL.index:
        continue
    if a.get("verdict") == "在鏈上" and seg:
        SEG_MEM[seg].append([c, SL[c], a.get("role", ""), a.get("flag", "?"), "C" if seg in ("mem", "memmod") else "B", a.get("share", "")])
    elif seg != "memmod":
        EXCLUDED.append([c, SL[c], (a.get("why") or a.get("role") or "這次沒查到它在這條鏈上的證據") + ("(只看到摘要)" if a.get("flag") != "✓" else "")])
for c, a in ADJ.items():                                   # 對照組:不管判定如何都放在「對照」節點(它本來就不在鏈上)
    if adj_seg(a) == "memmod" and c in SL.index and a.get("verdict") != "在鏈上":
        SEG_MEM["memmod"].append([c, SL[c], a.get("role", "記憶體模組"), a.get("flag", "?"), "C", a.get("share", "")])
MEMBERS = {m[0] for ms in SEG_MEM.values() for m in ms}

# ── 樹幹 ─────────────────────────────────────────────────────
def struct(kw: str) -> str:
    return next((x.get("text", "") for x in LB.get("structure", []) if kw in x.get("text", "")), "")


STRUCT = struct("跑在立端做的盒子")
TRUNK = [
    dict(stage="處理器與 AI 模組", seg=None,
         what="一台工業電腦最貴、也最不能隨便換的零件。板子是照某一顆處理器設計的,客戶認證過就不能改,所以處理器缺貨或漲價,下游只能等或自己吸收。台廠在這一站全部是買方。",
         glob="Intel、AMD(x86 處理器);NVIDIA(Jetson 邊緣 AI 模組);NXP、Qualcomm、瑞薩(Arm 處理器)",
         note="凌華 2026 年 6 月說處理器缺口 10–20%、交期拉長到 12–16 週;廣積 7 月說新案的處理器供應偏緊;友通 11 月說電路板等料件交期拉長是風險。"),
    dict(stage="工控記憶體與儲存", seg="mem",
         what="寬溫、固定料號、長期供貨的記憶體模組和固態硬碟。用的顆粒跟消費型一樣,所以價格跟著記憶體大盤走;差別是工控客戶要的是五到十年不改料。",
         glob="顆粒:三星、SK 海力士、美光、鎧俠。工控模組:宜鼎、創見、宇瞻,以及瑞士 Swissbit、美國 ATP",
         note="2025 年下半年起記憶體大漲。融程電董事長 2026 年 4 月說,記憶體占硬體成本從一兩成變成八成;瑞祺電通 11 月簡報寫 2027 年供給預期更緊、要提前備料。" + struct("上游工控記憶體")),
    dict(stage="嵌入式板卡與系統(通用型)", seg="board",
         what="把處理器、記憶體做成一片板子或一台無風扇的盒子,賣給各行各業的設備商裝進自己的機器。少量多樣,一個料號可以賣很多年。",
         glob="研華(全球最大,研究機構估市占 8.6%)、德國 Beckhoff(6.1%)、西門子(5.6%)、奧地利 Kontron(樺漢持股近 49%);前五大合計只有約 26%,很分散",
         note=f"2026 前三季這一站 9 家的營收年增中位數 {N.loc[CORE_SEG['board'], 'rev_g'].median():+.0f}%、毛利率 9 家裡 {int((N.loc[CORE_SEG['board'], 'dgm'] < 0).sum())} 家比去年低(本機財報)。"),
    dict(stage="邊緣 AI 主機與強固嵌入式", seg="edge",
         what="裝得下繪圖處理器、不怕震動和高溫的電腦,用在自駕車、無人載具、機器人和工廠的影像檢測。",
         glob="多數用 NVIDIA Jetson 或 Intel 平台;研華、凌華、研揚也有同類產品",
         note="宸曜的平台占比:Intel 最高、NVIDIA 第二、AMD 低於一成(2026-06 法說)。"),
    dict(stage="網安與網通硬體平台", seg="netsec_hw",
         what="資安軟體商(防火牆、SD-WAN)自己寫軟體,硬體交給台廠設計製造,貼上軟體商的牌子出貨。台廠賺的是設計製造的錢,客戶少而大,名字幾乎都不公開。",
         glob="客戶類型:Fortinet、Palo Alto Networks、Check Point 這一類資安設備商(哪一家對哪一家,公司不公開)",
         note=("立端 2025 年有三家客戶各占營收一成以上、合計 37.6%,財報只給代號。" + STRUCT)),
    dict(stage="強固型電腦", seg="rugged",
         what="摔不壞、防水防塵的筆電和平板,賣給軍警、消防、公用事業和工廠現場。客戶多半是政府標案,一標好幾年。",
         glob="Panasonic(Toughbook)、Dell(Rugged)、Getac(神基)三家最大;行動終端有 Zebra、Honeywell",
         note="神基 2026 年上半年強固電腦漲價 20–30%,前三季強固營收年增 16%。融程電說不接受漲價的客戶暫停出貨。" + struct("地面控制站")),
    dict(stage="POS 與自助機台", seg="pos",
         what="收銀機、自助結帳機、點餐機、支付終端。品牌商(NCR Voyix、Toast 這類)把硬體外包,台廠代工。",
         glob="品牌與客戶類型:NCR Voyix、Toast、Oracle、Diebold Nixdorf、Toshiba;代工:飛捷、振樺電、伍豐",
         note="振樺電說 POS 業務上半年因客戶預期漲價而提前拉貨,第三季就季減 16%。飛捷說成長來自出貨量,不是漲價。"),
    dict(stage="系統整合、廠務與服務", seg="si",
         what="不只賣電腦,連軟體、安裝、廠房工程一起包。營收很大、毛利率低,跟前面幾站是不同的生意。",
         glob="奧地利 Kontron;台灣帆宣(半導體廠務,樺漢集團)",
         note="樺漢第三季毛利率 19.5%(去年 21.7%),公司的解釋是低毛利的廠務占比升到 45%,不是記憶體。"),
    dict(stage="終端客戶(誰在買)", seg=None,
         what="設備商、資安軟體商、零售商、醫院、政府與軍方。它們買的不是電腦,是裝在自己產品裡的一個零件;認證一次要很久,所以換供應商很慢,砍單也很慢。",
         glob="半導體設備商、資安設備商、零售與餐飲系統商、醫療設備商、各國政府",
         note="查得到具名買方的只有少數幾家:樺漢(NCR Voyix 自己的新聞稿、ASML)、神基(德國 Rheinmetall 的士兵系統,官方案例)、融程電(Daimler Truck、Continental)、安勤(三大醫療影像廠「其中一家」,沒說哪家)、晶達(高鐵、北捷);立端和 Palo Alto Networks 是媒體寫的,公司沒證實。其他公司只給「應用別占比」,所以下面神經圖的連線多半只能連到應用別,連不到客戶名字。"),
]
BRANCH = [
    dict(stage="邊緣 AI 與機器人控制器", codes=["2395", "6166", "8234", "6579"],
         what="把 NVIDIA Jetson 這類 AI 模組做成主機,當機器人或無人載具的大腦。",
         glob="NVIDIA Jetson(2025 年 8 月開賣 Thor);Tesla 自己做晶片",
         push="機器人營收目前都還小:研華說今年成長兩到三倍但基期小;凌華約 6–7%,說 2028 年起才有較明顯貢獻;樺漢說機器人還在概念驗證,獲利貢獻要到 2030 年前後。"),
    dict(stage="記憶體模組廠(對照組)", seg="memmod",
         what="同一波記憶體漲價,模組廠是賺價差的那一方。放在這裡是為了對照:賺價差的毛利率長什麼樣。",
         glob="威剛、十銓、創見、金士頓",
         push="威剛單季毛利率 2025Q3–2026Q3:22.8% → 48.4% → 55.7% → 42.1% → 35.9%(本機財報)。研華同期 38.9% → 39.8% → 39.1% → 37.7% → 36.7%,一路往下。" + struct("對照組賺的是價差")),
]
HOSTS = {}
for h in sorted(LA.get("robot_hosts", []), key=lambda h: h.get("flag") != "✓"):
    if str(h.get("code")) in SL.index:
        HOSTS.setdefault(str(h["code"]), h)
BR_ROLE = {"2395": "機器人營收還小,公司說今年成長兩到三倍;有 Jetson 平台主機", "6166": "機器人約占 6–7%;約 10 個新型態機器人專案;與達明機器人合作",
           "8234": "子公司創博做機器人控制器;Intel 平台樣品預計 2027 年 1 月", "6579": "UP 開發板與邊緣 AI 平台,AI 營收 23%"}


def trunk_out():
    out = []
    for t in TRUNK:
        out.append(dict(stage=t["stage"], what=t["what"], **{"global": t["glob"]}, note=t["note"], members=SEG_MEM.get(t["seg"], []) if t["seg"] else []))
    return [x for x in out if x["members"] or x["stage"] in ("處理器與 AI 模組", "終端客戶(誰在買)")]


def branch_out():
    out = []
    for b in BRANCH:
        if b.get("seg"):
            ms = SEG_MEM[b["seg"]]
        else:
            ms = []
            for c in b["codes"]:
                h = HOSTS.get(c)
                role = BR_ROLE[c] + (f";Jetson Thor 主機 {h['model']}({h.get('shipped', '')})" if h and h.get("model") else "")
                ms.append([c, SL[c], role, "✓", ROLE[c][1], ROLE[c][2]])
            for c, h in HOSTS.items():
                if c in MEMBERS and c not in b["codes"]:
                    ms.append([c, SL[c], f"Jetson Thor 主機 {h.get('model', '')}:{h.get('text', '')}", h.get("flag", "?"), "B", ""])
        if ms:
            out.append(dict(stage=b["stage"], what=b["what"], **{"global": b["glob"]}, push=b["push"], members=ms))
    return out


# ── 慣性 / 痛點 / 限制 ──────────────────────────────────────────
INERTIA = [
    dict(text=f"缺料時客戶怕拿不到貨,會提前下單、下長單,接單出貨比衝到 1.5 以上;料到齊之後,這些訂單會消失。上一次是 2021–2022 缺料、2023 年去庫存:有資料的 16 家裡 12 家營收衰退、營業利益中位數少 14%(本機財報,見 12/18 工業電腦專刊)。", src=""),
    dict(text="零件漲價的年份毛利率往下、跌價的年份往上。原因是算術:原價轉嫁讓售價變大、每台賺的錢不變,毛利率就被稀釋。2019 年 17 家裡 16 家毛利率上升、2023 年 16 家裡 14 家上升,中位數都約 2.3 個百分點(本機財報)。", src=""),
    dict(text=f"營業利益放大靠的是費用率,不是毛利率。2026 前三季 18 家裡 {OPX_DOWN} 家費用率下降:營收變大、研發和業務的人沒有等比例增加(本機財報)。營收一掉,這一段會原封不動還回去。", src=""),
    dict(text="客戶名字不公開、但很黏。產品要過客戶認證,一個料號賣五到十年,所以公司只講「應用別占比」和「專案」,不講客戶。讀這個產業要習慣用占比和接單出貨比,而不是等公司點名。", src=""),
]
PAINS = [
    dict(pain=f"記憶體和處理器的價格、交期都在別人手上。2026 前三季 18 家裡 {GM_DOWN} 家毛利率比去年低。", flag="✓", src=U_PPV,
         fix="跟大客戶談好隨記憶體報價調整的價格機制(研華)、一次漲足(神基強固電腦漲 20–30%、融程電不接受就停出貨)、提前備料(廣積備到 2027 上半年、瑞祺電通還要再備)",
         who="研華(2395)、神基(3005)、融程電(3416)、廣積(8050)、瑞祺電通(6416)"),
    dict(pain="漲價轉嫁出去也不賺錢。振樺電 2026 年第二季簡報:已把成本上漲反映到售價,但屬於成本轉嫁,沒有帶來額外利潤;毛利率從 49.3% 掉到 40.2%。", flag="✓", src="",
         fix="只能等零件跌價,毛利率才會回來;安勤另外多了幫客戶買料的代採購,營收變大但幾乎不賺", who="振樺電(8114)、安勤(3479)"),
    dict(pain=f"存貨翻倍。18 家存貨年增的中位數 {INV_MED:+.0f}%,{INV_BIG} 家多了九成以上;存貨天數中位數 {DIO_MED:.0f} 天,零件一跌,高價庫存要賣一到兩季。", flag="✓", src="",
         fix="存貨打九折相當於一年營業利益的幾成:研華、飛捷、宸曜、融程電、振樺電、神基不到兩成;廣積、新漢、其陽超過一整年(本機財報算術,不是預測會跌一成)",
         who="壓力最大:新漢(8234)、其陽(3564)、廣積(8050)"),
    dict(pain="提前拉貨會還回去。振樺電的 POS 業務上半年因客戶預期漲價而提前拉貨,第三季就季減 16%;融程電的美系客戶一次下單到 2027 年底;研揚簡報自己寫「推升長單效應」。", flag="✓", src=U_ROUND,
         fix="融程電要求大客戶簽不可取消合約、甚至先付款", who="振樺電(8114)、融程電(3416)、研揚(6579)"),
    dict(pain="客戶集中。立端三家客戶各超過一成、合計 37.6%(2025);飛捷支付型 POS 單一客戶前三季貢獻超過 5 億;研揚 2026 年第一季有產品線因大客戶專案遞延而年減 11%(這一句只看到摘要)。", flag="✓", src=main_src("6245"),
         fix="沒有解法,只能分散專案;研華、友通沒有任何客戶到一成", who="立端(6245)、飛捷(6206)、研揚(6579)"),
]
LIMITS = [
    dict(limit="處理器和記憶體的供應是寡占,工業電腦廠沒有議價力。", src="",
         why="板子照某一顆處理器設計、客戶認證過就不能換;記憶體顆粒只有三四家做。缺貨時工業電腦的量太小,排在伺服器和手機後面。",
         check="看各家毛利率跟記憶體合約價的方向是不是相反;看存貨天數(備料多=怕拿不到)"),
    dict(limit="認證和專案週期很長,營收改變方向要一兩年。", src="",
         why="醫療、國防、交通的專案從設計到量產常常兩三年;好處是砍單慢,壞處是新題材(機器人、邊緣 AI)要很久才看得到營收。",
         check="公司講的量產時間點有沒有延後(故事層的時間表);題材占營收有沒有真的上升"),
    dict(limit="客戶不具名,外人沒辦法直接驗證訂單。", src="",
         why="多數公司不點名客戶。接單出貨比、在手訂單都是公司自己說的,缺料時客戶會重複下單,這兩個數字會虛胖。",
         check="拿接單出貨比去對下一季的營收和存貨;拿公司說的占比去對財報地區別"),
    dict(limit="高價庫存要一到兩季才賣得完,零件跌價的好處會晚到。", src="",
         why=f"存貨天數中位數 {DIO_MED:.0f} 天。零件開始跌之後,成本裡還是高價庫存;研華財務長講調價也是「一到兩季後反映」(只看到摘要)。所以順序是營收先動、毛利率後動。",
         check="存貨金額哪一季開始降;有沒有認列存貨跌價損失(宸曜前三季已認 2,091 萬)"),
]

# ── 公司說法(跟財報並排)──────────────────────────────────────
CLAIMS = {}
for c in CORE:
    rec = (RES.get(c, {}).get("recent") or [{}])[0]
    if rec.get("what"):
        CLAIMS[c] = dict(say=rec["what"], date=str(rec.get("date", ""))[:10], src=rec.get("src", ""), flag="✓" if str(rec.get("mark", "")).startswith("✓") else "?")
for x in LA.get("claims", []) + LB.get("claims", []):
    c = str(x.get("code"))
    if c in MEMBERS and x.get("say") and str(x.get("date", "")) >= str(CLAIMS.get(c, {}).get("date", "")):
        CLAIMS[c] = dict(say=x["say"], date=x.get("date", ""), src=x.get("src", ""), flag=x.get("flag", "?"))

# ── 神經圖 ───────────────────────────────────────────────────
CAMPS = [
    ("semi", "半導體設備與檢測", "半導體", "設備商把電腦裝進機台", "#2E7DD1",
     "研華半導體相關約占營收 15%,11 月的成長主要來自半導體設備用電腦;凌華「半導體設備與工廠自動化」那一塊前 11 月年增 74%;樺漢替 ASML 做客製設備;振樺電子公司瑞傳做 AI 半導體測試平台。",
     "半導體建廠與設備拉貨能不能延續到 2027 年", "2395"),
    ("factory", "工廠自動化與倉儲", "工廠", "產線、倉庫、設備", "#0E9F6E",
     "友通自動化占 42%、艾訊自動化與交通合計 50%、廣積 28%、融程電倉儲物流 20%。這一塊客戶最分散,沒有一家公司點名客戶。", "接單出貨比回到 1 以下是哪一季", "2397"),
    ("robot", "機器人與無人載具", "機器人", "控制器、邊緣 AI 主機", "#D97706",
     "都還小:研華說今年成長兩到三倍但基期小、凌華約 6–7%、樺漢說獲利貢獻要到 2030 年前後。宸曜的自駕與無人載具是少數已經算主業的。", "新漢機器人控制器 2027 年 1 月出樣品;廣積與 AMD 的專案 2027 年量產", "6166"),
    ("medical", "醫療", "醫療", "影像、手術、病床旁設備", "#DB2777",
     "威強電 30%、安勤 27%(公司目標 2027 年往四成)、融程電 15%、艾訊 6–7%。安勤有一家沒具名的醫療大客戶;醫療伺服器在手約 5 千多台。", "安勤醫療占比有沒有真的超過三成", "3479"),
    ("retail", "零售 POS 與支付", "零售", "收銀、自助結帳、支付", "#7C3AED",
     "飛捷整家都是;振樺電 POS 只占兩成;安勤 18%、廣積 16%、艾訊 10%。樺漢的 NCR Voyix 訂單 2026 年第二季起放量。振樺電說上半年客戶提前拉貨、第三季季減 16%。", "提前拉貨之後的回補有多大", "6206"),
    ("gaming", "博弈", "博弈", "博弈機台", "#B45309", "安勤 19%、艾訊約 10–13%。客戶沒有具名。", "", "3479"),
    ("netsec", "資安與網通設備商", "資安", "防火牆、SD-WAN 的硬體", "#DC2626",
     "其陽 72%(去年同期 86%)、立端 70%、瑞祺電通 66% 的營收來自這裡;廣積網通 51.6%、新漢 33%、威強電 25%、友通 22%。客戶是資安軟體商,公司都不講名字;立端 2025 年有三家客戶各超過一成。", "立端說 2027 年營收高雙位數成長(二手轉述),要對", "6245"),
    ("cloud", "雲端、資料中心、電信", "雲端", "邊緣伺服器、電信設備", "#0891B2",
     "瑞祺電通有沒具名的美系雲網服務客戶,11 月新簽約約 9 億、五年期;立端 AI 相關占 15%;樺漢和 Google 有雲端資安維運合作。", "", "6416"),
    ("defense", "國防與政府", "國防", "軍警、地面控制站", "#475569",
     "神基強固電腦一半賣政府;融程電說軍工至少成長五成;宸曜軍工約一到兩成(6 月法說說一成、8 月副總說兩成);安勤約 20 個軍工專案。都是標案,名字很少公開。", "神基無人機地面站目標占強固電腦 5–10%(已從 8–12% 下修)", "3005"),
    ("transport", "交通", "交通", "鐵路、車載", "#65A30D", "艾訊自動化與交通合計 50%;新漢車載 15%;威強電有德國鐵路專案;廣積 3%。", "", "3088"),
]
CAMP_ID = {c[0] for c in CAMPS}
D_ = {"2395": "2026-11-04", "6414": "2026-10-16", "6166": "2026-08-04", "8234": "2026-11-17", "3022": "2026-12-02", "3088": "2026-11-17", "6579": "2026-11-17",
      "2397": "2026-11-11", "8050": "2026-07-28", "3479": "2026-03-19", "6922": "2026-06-17", "3005": "2026-11-13", "6245": "2026-12-04", "6416": "2026-12-01",
      "3564": "2026-12-18", "3416": "2026-04-13", "8114": "2025-12-30", "6206": "2026-10-14"}
NO = "沒有具名"
# (代號, 應用別, 客戶, 說了什麼, 還沒供貨?) —— 全部來自 12/15 查證檔(公司法說或年報口徑,等級 A、開過原文)
LOCAL = [
    ("2395", "semi", NO, "半導體相關約占營收 15%(2026 前三季);11 月營收成長主要來自半導體設備用電腦。年報寫明沒有單一客戶到一成。", False),
    ("2395", "robot", NO, "機器人營收還小、占比沒公布;公司說今年預期成長兩到三倍。", False),
    ("6414", "robot", NO, "公司說機器人還在概念驗證,獲利顯著貢獻要到 2030 年前後。", True),
    ("6166", "robot", NO, "機器人相關約占營收 6–7%;約 10 個新型態機器人專案進行中,公司說 2028 年起才有較明顯貢獻。", False),
    ("6166", "semi", NO, "「半導體設備與工廠自動化」那一塊前 11 月年增 74%(公司口徑)。", False),
    ("8234", "netsec", NO, "網路通訊事業群(網安與企業級網路硬體)占 33%,去年同期 44%。沒有具名客戶。", False),
    ("8234", "robot", NO, "機器人控制器(子公司創博)併在物聯網自動化 31% 裡,沒有單獨占比;Intel 平台樣品預計 2027 年 1 月。", False),
    ("8234", "transport", NO, "車載電腦占 15%。", False),
    ("3022", "medical", NO, "醫療占 30%(生理訊號、基因定序、內視鏡主機)。", False),
    ("3022", "netsec", NO, "網通占 25%;400G 資料中心防火牆預計 2027 年至 2028 年第一季量產。", False),
    ("3022", "transport", "德國鐵路專案", "第三季有德國鐵路等大型專案出貨(公司法說提到的專案,沒有說客戶全名)。", False),
    ("3022", "robot", "中國人形機器人控制器專案", "法說提到的專案之一,沒有金額。", True),
    ("3088", "factory", NO, "自動化與交通運輸合計占 50%。", False),
    ("3088", "transport", NO, "自動化與交通運輸合計占 50%(公司沒有把兩者分開)。", False),
    ("3088", "gaming", NO, "博弈約 10–13%;歐洲有固定的大型客戶(零售、博弈),沒有具名。", False),
    ("3088", "retail", NO, "零售約 10%。", False),
    ("3088", "netsec", NO, "網通約 8%。", False),
    ("3088", "medical", NO, "醫療約 6–7%。", False),
    ("6579", "semi", NO, "公司列的五大垂直市場:半導體設備、資料中心、邊緣 AI、醫療設備、國防軍工;沒有給占比。", False),
    ("2397", "factory", NO, "智能自動化占 42%(2026 前三季);沒有單一客戶到一成。", False),
    ("2397", "netsec", NO, "網路安全產品線占 22%。", False),
    ("8050", "netsec", "代工設計大客戶(沒有具名)", "網通占 51.6%(2026 上半年),2025 年從 40.5% 跳到 52.4%;公司只說與代工設計大客戶深度合作。", False),
    ("8050", "factory", NO, "工業自動化占 28.1%。", False),
    ("8050", "retail", NO, "智慧零售占 15.8%。", False),
    ("8050", "robot", "與 AMD 合作的機器人專案", "預計 2026 年第四季概念驗證、2027 年量產;目前沒有營收。", True),
    ("3479", "medical", "醫療大客戶(沒有具名)", "醫療占 27%(2025),公司預期 2026 年超過三成、2027 年往四成;歐洲 2025 年成長主要來自一家醫療大客戶。", False),
    ("3479", "gaming", NO, "博弈占 19%。", False),
    ("3479", "retail", "日本連鎖超商(沒有具名)", "零售占 18%;日本連鎖超商平板換機 3 萬台以上,2027 年 9 月起出貨。", False),
    ("3479", "defense", NO, "2026 年 3 月時約 20 個軍工專案、部分下半年量產;沒有單獨占比。", False),
    ("6922", "robot", NO, "自駕與無人載具是主要應用;AI 邊緣電腦約占 42%。", False),
    ("6922", "defense", NO, "軍工國防約占一成,公司說客戶多為政府專案。", False),
    ("6245", "netsec", "三家客戶各超過一成(財報只給代號)", "網路安全占 70%(2026 前三季)。2025 年三家客戶各占 13.4%、12.5%、11.6%,合計 37.6%;名字沒有公開。", False),
    ("6245", "cloud", NO, "AI 相關(邊緣 AI、能源)占 15%、SD-WAN 占 12%。", False),
    ("6416", "netsec", NO, "網路安全占 66%、SD-WAN 占 21%(2026 前三季)。", False),
    ("6416", "cloud", "美系雲網服務客戶(沒有具名)", "2026 年 11 月新簽約約 9 億元、五年期;成長動能含美系雲網服務客戶專案。", False),
    ("3005", "defense", NO, "強固型電腦約一半賣給政府相關單位;公司只說取得歐洲、美國客戶訂單。", False),
    ("3416", "defense", NO, "國防、地面控制站等「其他」類占 51%(2026 目標口徑);董事長說軍工業績至少成長五成。", False),
    ("3416", "factory", NO, "倉儲物流占 20%。", False),
    ("3416", "medical", NO, "醫療保健占 15%。", False),
    ("8114", "semi", "AI 半導體檢測平台客戶(沒有具名)", "子公司瑞傳替客戶做 AI 半導體測試平台,2025 年上半年客戶提早拉貨遠超預期。", False),
    ("8114", "retail", NO, "POS 與自助機台占 21%(2025 前三季)。", False),
    ("6206", "retail", "支付型 POS 單一客戶(沒有具名)", "支付型 POS 單一客戶 2026 前三季累計貢獻超過 5 億元(同期公司營收 51.4 億元)。", False),
]
NODE_OF_CODE = {m[0]: seg for seg, ms in SEG_MEM.items() for m in ms}
LINKS = [dict(code=c, camp=camp, customer=cust, grade="A", what=what, date=D_[c], src=main_src(c), flag="✓", node=NODE_OF_CODE[c], tent=tent) for c, camp, cust, what, tent in LOCAL]
N_LOCAL = len(LINKS)
DROPPED, MERGED = [], 0
LOCAL_AT = {(l["code"], l["camp"]): l for l in LINKS}
UNNAMED = ("未具名", "沒點名", "沒有具名", "沒寫名字", "公司沒說")
for x in LA.get("links", []) + LB.get("links", []):
    c, camp, cust, what = str(x.get("code")), x.get("vertical"), str(x.get("customer", "")), str(x.get("what", ""))
    junk = next((k for k in ("不是客戶", "不是買方") if k in cust), "") or next((k for k in ("舊資料", "舊案", "無法核實", "不是外部客戶") if k in cust + what), "")
    if c not in MEMBERS or camp not in CAMP_ID or x.get("grade") not in ("A", "B", "C") or x.get("flag") not in ("✓", "?") or junk:
        DROPPED.append(f"{c} {x.get('name')}→{camp}:{cust[:20]}" + (f"[{junk}]" if junk else ""))
        continue
    if any(k in cust for k in UNNAMED) and (c, camp) in LOCAL_AT and x["flag"] == "✓" and not x.get("tent"):
        LOCAL_AT[(c, camp)]["what"] += f" 12/19 補查({str(x.get('date', ''))[:7]}):{what}"      # 同一家、同一種客戶、又沒名字:併成一條
        MERGED += 1
        continue
    partner = any(k in cust + what for k in ("夥伴", "合作開發", "策略聯盟", "是合作", "結盟"))
    LINKS.append(dict(code=c, camp=camp, customer=cust, grade=x["grade"], what=what, date=x.get("date", ""), src=x.get("src", ""),
                      flag=x["flag"], node=NODE_OF_CODE[c], tent=bool(x.get("tent")) or partner))
NAMED = [(l["code"], l["customer"], l["grade"], l["flag"]) for l in LINKS[N_LOCAL:] if not l["tent"] and not any(k in l["customer"] for k in UNNAMED)
         and any(x.get("named") and str(x.get("code")) == l["code"] and x.get("customer") == l["customer"] for x in LA.get("links", []) + LB.get("links", []))]
NODES = [("上游零件", [("mem", "工控記憶體與儲存", "寬溫、長期供貨的記憶體與固態硬碟")]),
         ("板卡與系統", [("board", "嵌入式板卡與系統", "通用型,賣給各行各業的設備商"), ("edge", "邊緣 AI 與強固嵌入式", "裝繪圖處理器、不怕震動高溫")]),
         ("專用機", [("netsec_hw", "網安與網通硬體平台", "替資安軟體商做硬體"), ("rugged", "強固型電腦", "軍警、戶外、工廠現場"), ("pos", "POS 與自助機台", "零售與支付")]),
         ("整合與對照", [("si", "系統整合與廠務", "連軟體、工程一起包"), ("memmod", "記憶體模組廠(對照組)", "賺價差的一方,不在這條鏈上")])]
ROWS = []
for rn, ns in NODES:
    nodes = [dict(id=i, name=n, sub=s, members=[m[0] for m in SEG_MEM[i]]) for i, n, s in ns if SEG_MEM[i]]
    if nodes:
        ROWS.append(dict(name=rn, nodes=nodes))
LIVE_NODES = [n["id"] for r in ROWS for n in r["nodes"]]
PRODUCT_NODES = [n for n in ("board", "edge", "netsec_hw", "rugged", "pos") if n in LIVE_NODES]
BB = "研華第三季 1.64(美國 2.12)、友通 1.6、研揚約 1.5、凌華上半年 1.5、立端超過 1.5、瑞祺電通 1.36、融程電 1.1 以上"
GATES = [
    dict(id="g1", title="接單出貨比回到 1", status=f"多數在 1.3 以上:{BB}。", next="哪一季開始往 1 掉。2022 年也很高,2023 年 16 家裡 12 家營收衰退。",
         camps=[], grade="A", date="2026-11-04", src=main_src("2395"), flag="✓", minor=False),
    dict(id="g2", title="存貨金額開始下降", status=f"18 家存貨年增中位數 {INV_MED:+.0f}%;研華 110 → 230 億元。", next="2027-03-31 前的第四季財報:存貨是再增還是開始降、有沒有認列跌價損失。",
         camps=[], grade="A", date="2026-11-14", src="", flag="✓", minor=False),
    dict(id="g3", title="記憶體合約價轉跌", status="記憶體從 2025 年下半年漲到現在;融程電董事長說記憶體占硬體成本從一兩成變成八成。", next=("TrendForce 的估計:儲存型快閃記憶體 2027 年第一季先轉為季減 0–5%、第二季全面下跌;DRAM 2027 年漲幅逐季縮小、下半年可能持平、2028 年第一季才跌。轉跌是客戶停止提前下單的起點,也是毛利率回升的起點(晚一到兩季)。"
               if i1("prices", "2027Q1 與之後") else "合約價哪一季轉跌:那是客戶停止提前下單的起點,也是毛利率回升的起點(晚一到兩季)。"),
         camps=[], grade="A" if not i1("prices", "2027Q1 與之後") else "B", date=i1("prices", "2027Q1 與之後").get("date", "2026-04-13"), src=i1("prices", "2027Q1 與之後").get("src", U_ROUND), flag="✓", minor=False),
]
BOTTLE = [
    dict(id="b1", title="記憶體又貴又缺", text="融程電董事長:記憶體占硬體成本從一兩成變成八成、買齊八成的料;瑞祺電通簡報:2027 年供給預期更緊,要提前備料;新漢上半年營收年減 10%,公司說是記憶體缺料加搬廠。",
         who="備料:廣積、瑞祺電通、宸曜、融程電;價格機制:研華", nodes=PRODUCT_NODES, grade="A", src=U_ROUND, flag="✓", date="2026-04-13", minor=False),
    dict(id="b2", title="處理器交期拉長", text="凌華 2026 年 6 月說處理器缺口 10–20%、交期 12–16 週;廣積 7 月說新案的處理器供應偏緊。",
         who="凌華、廣積", nodes=[n for n in ("board",) if n in LIVE_NODES], grade="A", src=main_src("6166"), flag="✓", date="2026-06-03", minor=False),
    dict(id="b3", title="電路板與被動元件也在漲", text="瑞祺電通簡報把電路板、積層陶瓷電容、處理器都列為毛利率的短期變數;振樺電說電路板、儲存零件漲價壓到第三季毛利率;友通說電路板等料件交期拉長是風險。",
         who="瑞祺電通、振樺電、友通", nodes=[n for n in ("netsec_hw", "pos") if n in LIVE_NODES], grade="A", src=main_src("2397"), flag="✓", date="2026-11-11", minor=False),
]
BOM = [
    dict(item="記憶體占成本", text="融程電董事長 2026 年 4 月法說:記憶體占硬體成本從一兩成變成八成(是他對自家強固平板的說法,不能套到每一家)。網通設備同業則說 DDR4 約占成本 8–10%(只看到搜尋摘要)。兩個數字差很多,因為產品不同、講的時間點也不同。",
         grade="A", src=U_ROUND, flag="✓"),
    dict(item="漲價幅度(公司自己講的)", text="研華:板類漲約 4%、系統漲約 8%,2026 年第一季起反映(只看到搜尋摘要);神基:強固電腦上半年已漲 20–30%;融程電:2025 年 9 月起談漲價,2026 年 3 月底幾乎所有客戶談完。其餘公司沒講。",
         grade="A", src=U_PPV, flag="✓"),
    dict(item="漲價之後多賺了嗎", text=f"沒有。18 家前三季毛利合計多 {DGP:.0f} 億元:營收變大貢獻 {VOL:+.0f} 億、毛利率變動貢獻 {MAR:+.0f} 億(本機財報拆解)。振樺電簡報直接寫轉嫁沒有額外利潤。".replace("-", "−"),
         grade="A", src="", flag="✓"),
]
SPECS = {c: dict(text=f"Jetson Thor 主機 {h.get('model', '')}:{h.get('text', '')}({h.get('shipped', '')})", date=h.get("date", ""), src=h.get("src", ""), flag=h.get("flag", "?"))
         for c, h in HOSTS.items() if c in MEMBERS}
N_NAMED_LOCAL = sum(1 for l in LINKS[:N_LOCAL] if "沒有具名" not in l["customer"] and "代號" not in l["customer"])
TAKE = [
    f"{len(MEMBERS)} 檔、{len(LINKS)} 條連結。查得到具名買方的只有少數幾家:樺漢(NCR Voyix 自己的新聞稿、ASML)、神基(德國 Rheinmetall 的士兵系統,官方案例)、融程電(Daimler Truck、Continental)、安勤(三大醫療影像廠「其中一家」,沒說哪家)、晶達(高鐵、北捷);立端和 Palo Alto Networks 是媒體寫的,公司沒證實。所以這張圖的線多半連到「哪一種客戶」。",
    "真正的分工是三種生意:通用板卡與系統(客戶最分散)、替資安軟體商做硬體(客戶少而大)、強固電腦與 POS(標案和代工)。樺漢和神基只有一半算工業電腦。",
    f"2026 前三季 18 家營收年增中位數 {REV_MED:+.0f}%,但毛利率比去年低的有 {GM_DOWN} 家;毛利多的 {DGP:.0f} 億元來自營收變大({VOL:+.0f} 億),毛利率變動是 {MAR:+.0f} 億。漲價是把成本轉出去,不是賺價差。".replace("-", "−"),
    f"存貨年增中位數 {INV_MED:+.0f}%、接單出貨比多數在 1.3 以上。2022 年也是這個樣子,2023 年 16 家裡 12 家營收衰退。這次有半導體設備、邊緣 AI、國防這些新需求,占多少公司多半沒給數字。",
    "機器人和邊緣 AI 是題材,營收還小:凌華 6–7%、研華說基期小、樺漢說要到 2030 年前後。已經算主業的是宸曜(AI 邊緣電腦約 42%)和研華的高階邊緣 AI(24.5%)。",
    "網安三家(其陽 72%、立端 70%、瑞祺電通 66%)是純度最高的一群,但客戶名字都不公開;立端三家客戶就占 37.6%,媒體點名過的只有立端和 Palo Alto Networks。",
]
MAP = dict(status={"A": "主業", "B": "一半左右", "C": "上游或對照"}, unit="一台工業電腦", topic="工業電腦",
           camps=[dict(id=i, name=n, short=sh, sub=sub, color=col, status=st, next=nx, tw_named={"retail": "樺漢→NCR Voyix(NCR 新聞稿)", "defense": "神基→Rheinmetall(官方案例)", "netsec": "立端→Palo Alto(媒體寫的)", "transport": "融程電→Daimler Truck;晶達→高鐵、北捷", "semi": "樺漢→ASML"}.get(i, ""), grade="A", date=D_[k], src=main_src(k), flag="✓")
                  for i, n, sh, sub, col, st, nx, k in CAMPS],
           gates=GATES, rows=ROWS, bottlenecks=BOTTLE, links=LINKS, specs=SPECS, bom=BOM, takeaways=TAKE)

# ── 隨堂考(手寫題;另外系統會照樹上成員自動出題)────────────────────────
QUIZ = [
    dict(q="2026 前三季,18 家工業電腦廠裡毛利率比去年同期低的有幾家?", options=["3 家", "8 家", f"{GM_DOWN} 家", "18 家"], answer=2,
         why=f"{GM_DOWN} 家下降。零件漲價時把成本原價轉給客戶,售價變大、每台賺的錢不變,毛利率就被稀釋。", src=""),
    dict(q="18 家前三季毛利合計多了約 180 億元。拆成「營收變大」和「毛利率變動」,各貢獻多少?", options=["各一半", f"營收變大 {VOL:+.0f} 億、毛利率變動 {MAR:+.0f} 億".replace("-", "−"), "全部來自毛利率上升", "營收變大是負的"], answer=1,
         why="多賺的毛利全部來自營收變大;毛利率變動是扣分的。所以這一波不是賺價差。", src=""),
    dict(q="真的靠記憶體漲價賺價差的公司,毛利率會長什麼樣?", options=["一路往下", "先衝高、便宜庫存賣完就回落", "完全不變", "跟營收同方向"], answer=1,
         why="對照組威剛單季毛利率 22.8% → 48.4% → 55.7% → 42.1% → 35.9%。工業電腦 18 家沒有一家是這個形狀。", src=""),
    dict(q="資安軟體商的防火牆,台廠在裡面做什麼?", options=["寫防火牆軟體", "設計製造硬體平台,貼軟體商的牌子出貨", "只賣記憶體", "負責銷售通路"], answer=1,
         why="立端、瑞祺電通、其陽做的是硬體平台;軟體和品牌是客戶的,所以客戶少而大、名字不公開。", src=main_src("6245")),
    dict(q="網安占營收最高的是哪一家?", options=["研華", "立端(70%)", "其陽(72%)", "瑞祺電通(66%)"], answer=2, why="2026 前三季:其陽 72%(去年同期 86%,因為伺服器與邊緣產品變多)、立端 70%、瑞祺電通 66%。", src=main_src("3564")),
    dict(q="神基的強固型電腦大約占營收多少?", options=["幾乎全部", "大約一半", "一成", "三成"], answer=1, why="大約一半;另一半是機構件和航太扣件。強固電腦裡又有一半賣給政府。", src=main_src("3005")),
    dict(q="樺漢 2026 前三季,工業電腦硬體占營收多少?", options=["約 90%", "約 70%", "45.7%", "約 20%"], answer=2, why="工業電腦硬體 45.7%、半導體廠務工程(帆宣)42.6%、軟體 11.7%。名字是工業電腦,一大半不是。", src=main_src("6414")),
    dict(q="振樺電第二季簡報怎麼形容漲價?", options=["漲價帶來額外利潤", "已反映到售價,但屬於成本轉嫁、沒有額外利潤", "完全沒有漲價", "客戶全部拒絕"], answer=1,
         why="這是「轉嫁不賺錢」最直接的公司說法;它的毛利率從 49.3% 掉到 40.2%。", src=""),
    dict(q="上兩次零件跌價(2019、2023),多數公司的毛利率怎麼走?", options=["兩次都下降", "兩次都上升", "一升一降", "沒有變化"], answer=1,
         why="2019 年 17 家裡 16 家上升、2023 年 16 家裡 14 家上升。零件便宜之後毛利率反而回來。", src=""),
    dict(q="2023 年毛利率上升,為什麼多數公司獲利還是掉?", options=["費用暴增", "營收衰退:缺料時提前下的訂單消失了", "匯損", "稅率提高"], answer=1,
         why="16 家裡 12 家營收衰退、營業利益中位數少 14%。出問題的是營收,不是毛利率。", src=""),
    dict(q="「接單出貨比 1.6」該怎麼讀?", options=["需求一定比去年多六成", "接到的單比出掉的貨多六成;缺料時客戶會重複下單,數字會虛胖", "毛利率 60%", "庫存只剩 1.6 個月"], answer=1,
         why="它是公司自己說的、而且缺料時會虛胖。要拿去對下一季的營收和存貨。", src=main_src("2397")),
    dict(q="存貨打九折,相當於一年營業利益比例最高的三家是?", options=["研華、飛捷、宸曜", "新漢、其陽、廣積", "神基、樺漢、凌華", "立端、瑞祺電通、友通"], answer=1,
         why="這三家獲利墊很薄、存貨又大,打九折就超過一整年的營業利益(算術,不是預測會跌一成)。", src=""),
    dict(q="立端 2025 年有幾家客戶各占營收一成以上?", options=["沒有", "一家", "三家", "七家"], answer=2, why="三家各 13.4%、12.5%、11.6%,合計 37.6%;財報只給代號。", src=main_src("6245")),
    dict(q="哪一家公司自己說機器人的獲利貢獻要到 2030 年前後?", options=["研華", "凌華", "樺漢", "宸曜"], answer=2, why="樺漢說機器人還在概念驗證。凌華說 2028 年起才有較明顯貢獻;研華說基期小。", src=main_src("6414")),
]

# ── 樹檔 ─────────────────────────────────────────────────────
SOURCES, _seen = [], set()
for u, d in [(l["src"], l["date"]) for l in LINKS] + [(v["src"], v["date"]) for v in CLAIMS.values()] + [(U_PPV, "2026-04-08"), (U_ROUND, "2026-04-13"), (U_ADV_HIKE, "2025-11"), (U_NET, "")]:
    if str(u).startswith("http") and u not in _seen:
        _seen.add(u)
        SOURCES.append(dict(title=urlparse(u).netloc.replace("www.", ""), url=u, date=d))
TREE = dict(
    title="工業電腦(板卡系統・網安平台・強固電腦・POS)", updated=TODAY,
    question="工業電腦從零件到終端拆開來:台廠各站在哪、賣給哪一種客戶、這一波營收是真的有人要用,還是怕缺料先下單?",
    thesis=(f"工業電腦不是一種生意,是三種:通用板卡與系統(研華等 9 家,客戶最分散)、替資安軟體商做硬體(立端、瑞祺電通、其陽,客戶少而大)、強固電腦與 POS(神基、融程電、飛捷、振樺電,標案和代工)。"
            f"2026 前三季 18 家營收年增中位數 {REV_MED:+.0f}%,但 {GM_DOWN} 家毛利率比去年低;漲價是把記憶體成本轉給客戶,多賺的是營收變大和費用沒跟著長。"
            f"同時存貨年增中位數 {INV_MED:+.0f}%、接單出貨比多數在 1.3 以上,跟 2022 年缺料時很像,那一次之後 2023 年有 12 家營收衰退。這次多了半導體設備、邊緣 AI、國防的新需求,占多少多數公司沒給數字。").replace("-", "−"),
    trunk=trunk_out(), branches=branch_out(), inertia=INERTIA, pains=PAINS, limits=LIMITS, claims=CLAIMS, excluded=EXCLUDED, quiz=QUIZ, sources=SOURCES, map=MAP)

# ── 故事檔 ───────────────────────────────────────────────────
TYPE_TEXT = {
    "利益放大": "營業利益的增幅是營收增幅的 1.5 倍以上。靠的是費用率下降,不是毛利率。營收一掉,這一段會還回去。",
    "跟營收差不多": "營業利益跟營收差不多一起長(0.8 到 1.5 倍)。",
    "營收變大沒多賺": "營收變大,營業利益幾乎沒動。漲價或代採購把營收撐大,但沒有留下利潤。",
    "去年基期高": "營收比去年少。去年有大專案墊高基期。",
    "獲利太小": "去年前三季營業利益不到 1 億元,倍數沒有意義。存貨一跌價就可能吃掉一整年獲利。",
}
GROUPS = [dict(name=t, text=TYPE_TEXT[t], codes=[c for c in CORE if N.loc[c, "型"] == t]) for t in TYPE_TEXT if (N["型"] == t).any()]
FOLLOW = {
    "2395": ("高階邊緣 AI 24.5%、半導體相關約 15%(2026 前三季)", "第三季接單出貨比 1.64、在手訂單約 25 億美元;11 月成長主要來自半導體設備用電腦", "機器人營收還小,公司說今年成長兩到三倍;看第四季毛利率有沒有守住 36%"),
    "6414": ("工業電腦硬體 45.7%、廠務 42.6%(2026 前三季)", "廠務(帆宣)成長最快,第三季占 45%;在手訂單超過 2,550 億元", "NCR Voyix 訂單第二季起放量;機器人還在概念驗證,公司說獲利貢獻要到 2030 年前後"),
    "6166": ("機器人約 6–7%(2026 年中)", "上半年接單出貨比 1.5;各產品線年增 36–71%,只有客製強固電腦年減 9%", "約 10 個新型態機器人專案進行中,公司說 2028 年起才有較明顯貢獻"),
    "8234": ("網通 33%、物聯網自動化 31%(機器人控制器沒有單獨占比)", "上半年營收年減 10%(記憶體缺料加搬廠),第三季才回來;在手訂單約 40 億元", "機器人控制器:Intel 平台樣品預計 2027 年 1 月、Qualcomm 產品最快 2027 年第二季"),
    "3022": ("邊緣運算 31%、醫療 30%、網通 25%(2026 前三季)", "第三季營收年增 78%,有德國鐵路等大型專案出貨;營收靠專案,一季一季差很多", "400G 資料中心防火牆預計 2027 年至 2028 年第一季量產;楊梅新廠 2028 年試量產"),
    "3088": ("自動化與交通 50%;AI 運算相關 2026 年預期近 15%(是預期不是實績)", "前三季營收已超過去年全年;10 月單月新高 10.12 億、11 月回落到 8.09 億", "2027 年起改四大事業群;看 11 月的回落是不是開始"),
    "6579": ("AI 營收 23%(2026 前 10 個月)", "接單出貨比約 1.5、能見度到 2027 年第一季;5 月起併入日本子公司,成長裡有併購", "公司目標 2027 年第一或第二季單季營收破 40 億"),
    "2397": ("板卡與系統 59%(2025);網安產品線 22%", "第三季接單出貨比 1.6;三個 NVIDIA 相關專案,第一個已量產", "第二個專案 2027 年第二季、第三個第三季量產;存貨 47.6 億元、占總資產三成"),
    "8050": ("網通 51.6%(2026 上半年);邊緣 AI 物聯網只有 0.02%", "網通占一半以上;6 月營收含客戶補貼的零件價差(這種營收沒有毛利)", "與 AMD 合作的機器人專案 2026 年第四季概念驗證、2027 年量產;第三季毛利率掉到 15.0%"),
    "3479": ("醫療 27%、博弈 19%、零售 18%(2025)", "11 月成長主要來自出貨量;醫療伺服器在手約 5 千多台;多了低毛利的代採購", "2027 年目標營收年增至少一成;日本連鎖超商平板 3 萬台以上,2027 年 9 月起出貨"),
    "6922": ("AI 邊緣電腦約 42%;軍工約一到兩成(6 月說一成、8 月說兩成)", "前三季營收年增約五成(本機財報);2026 年第一季亞洲年增 74%、歐洲 40%、美洲 17%", "公司說軍工占比 2026 年會再提高(沒給數字);存貨天數比去年低"),
    "6245": ("網安 70%、AI 相關 15%、SD-WAN 12%(2026 前三季)", "接單出貨比超過 1.5;三家客戶各超過一成(2025 年合計 37.6%)", "公司估 2027 年營收高雙位數成長(二手轉述);存貨年增 117%"),
    "6416": ("網安 66%、SD-WAN 21%(2026 前三季)", "接單出貨比 1.36;第二季起有高毛利新專案", "11 月新簽約約 9 億元、五年期;公司說 2027 年供給更緊、要提前備料"),
    "3564": ("網安 72%(2026 前三季,去年同期 86%);中國占三成", "前三季營收年增三成,但費用長得更快,營業利益只有 0.4 億元", "2026 年的占比要看 12/18 法說;存貨比淨值還多"),
    "3005": ("強固電腦約一半,其中政府占五成", "強固電腦上半年漲價 20–30%,前三季強固營收只年增 16%", "2027 年營收估年增 5–10%、強固電腦雙位數;無人機地面站目標占強固 5–10%(已下修)"),
    "3416": ("國防等「其他」類 51%(2026 目標口徑,沒有單獨的軍工占比)", "部分美系客戶一次下單到 2027 年底、簽不可取消合約;在手訂單破 40 億元", "11/10 法說:接單出貨比 1.1 以上、2027 年營收目標成長兩成以上;現有產能約可做 60 億元營收,已接近飽和"),
    "8114": ("瑞傳嵌入式代工 79%、POS 與自助機台 21%(2025 前三季)", "去年同期有 AI 半導體測試平台大量出貨,基期高;POS 上半年被提前拉貨、第三季季減 16%", "2026 年的占比要看 12/18 法說"),
    "6206": ("幾乎全部是 POS;支付型 POS 全年占比法人估 20%", "公司說成長來自出貨量、不是漲價;支付型 POS 單一客戶前三季貢獻超過 5 億元", "軟體營收目標 2027 年占 10%;風險是單一產品、單一客戶"),
}
CL = {str(x.get("code")): x for x in LA.get("claims", []) + LB.get("claims", [])}
for c in ("3564", "8114"):                                # 12/18 法說:查到了就把「要看法說」換成法說內容
    if c in CL and str(CL[c].get("date", "")) >= "2026-12-18":
        s, d, _ = FOLLOW[c]
        FOLLOW[c] = (s, d, CL[c]["say"])
        D_[c + "_f"] = CL[c]["date"]
FOLLOW_ROWS = [dict(code=c, share=s, driver=d, prog=p, by="公司", who="法說", date=D_.get(c + "_f", D_[c]), src=(CL[c].get("src") if c + "_f" in D_ else main_src(c)), flag="✓" if c + "_f" not in D_ else CL[c].get("flag", "?"))
               for c, (s, d, p) in FOLLOW.items()]


def cl_src(code: str, date: str = "") -> str:
    """這次查到的說法或候選公司的網址(給時間表用)。"""
    for x in LA.get("claims", []) + LB.get("claims", []):
        if str(x.get("code")) == code and (not date or x.get("date") == date) and str(x.get("src", "")).startswith("http"):
            return x["src"]
    return ADJ.get(code, {}).get("src", "") if str(ADJ.get(code, {}).get("src", "")).startswith("http") else ""


def fact(x: dict) -> dict:
    return {k: x.get(k, "") for k in ("text", "by", "who", "date", "src", "flag", "note")}


def dm(group: str, x: dict, note: str = None) -> dict:
    """story_I1 的需求條目 → 故事層條目(拿掉開頭的【標籤】,改用分組小標)。"""
    if not x:
        return {}
    text = x["text"].split("】", 1)[-1] if x["text"].startswith("【") else x["text"]
    return dict(group=group, text=text, by=x.get("by", ""), who=x.get("who", ""), date=x.get("date", ""), src=x.get("src", ""), flag=x.get("flag", "?"), note=x.get("note", "") if note is None else note)


G1, G2, G3, G4 = "① 這個產業平常長多快", "② 提前下單、囤料的證據", "③ 真的有人要用的證據", "④ 反例,和上一次的結果"
DEMAND = [d for d in [
    dm(G1, i1("demand", "Global Market Insights"), "研究機構估全球一年長 3–8%;台廠今年前三季中位數約 30%。差距就是要解釋的東西"),
    dm(G1, i1("demand", "DIGITIMES 統計"), "4 月時估全年成長約 12%,實際前三季中位數約 30%"),
    dict(group=G2, text=f"2026 前三季 18 家營收年增中位數 {REV_MED:+.0f}%;同一時間存貨年增中位數 {INV_MED:+.0f}%,{INV_BIG} 家多了九成以上。存貨長得比營收快三倍,代表大家在囤料。".replace("-", "−"),
         by="本機", who="18 家財報", date="2026-11-14", src="", flag="", note="本機財報現算;細節在 12/18 工業電腦專刊"),
    dm(G2, i1("demand", "超過四成客戶")),
    dm(G2, i1("demand", "搶配貨順位")),
    dict(group=G2, text=f"接單出貨比多數很高:{BB}。", by="公司", who="各家法說", date="2026-11-04", src=main_src("2395"), flag="✓", note="接單出貨比是公司自己說的;缺料時客戶會重複下單,數字會虛胖"),
    dict(group=G2, text="被漲價逼出來的訂單,公司自己講過:融程電的美系客戶為了躲漲價一次下單到 2027 年底;振樺電的 POS 上半年被提前拉貨、第三季就季減 16%;研揚簡報寫漲價缺貨「推升長單效應」。",
         by="公司", who="融程電、振樺電、研揚", date="2026-04-13", src=U_ROUND, flag="✓", note=""),
    dm(G2, i1("demand", "Toast 存貨"), "買方自己說在囤硬體:上游看到的訂單有一部分是備貨"),
] + [dict(group=G2, text=f"{x.get('name', '')}:{x['say']}", by="法人" if "投顧" in x["say"] else "公司", who=x.get("name", ""), date=x.get("date", ""), src=x.get("src", ""), flag=x.get("flag", "?"),
          note="上游記憶體模組廠看到的工業電腦客戶") for x in LB.get("claims", []) if str(x.get("code")) == "5289" and "延後" in x.get("say", "")
] + [
    dm(G3, i1("demand", "出貨量貢獻 28.6"), "研華自己拆的:成長 49 個百分點裡,約 29 個是出貨量、約 20 個是漲價。量是真的有長"),
    dict(group=G3, text="研華高階邊緣 AI 占 24.5%、年增 109%,半導體今年以來接單出貨比 2.62;凌華「半導體設備與工廠自動化」前 11 月年增 74%;融程電說軍工至少成長五成。",
         by="公司", who="研華、凌華、融程電", date="2026-11-04", src=main_src("2395"), flag="✓", note="這些是成長率,不是占比;新需求占整體多少,多數公司沒給數字"),
    dm(G3, i1("demand", "Fortinet 2026Q3")),
    dm(G3, i1("demand", "Zebra 2026Q3"), "同樣在漲價的美國同業,扣掉併購只長 11–15%,比台廠的 30% 低很多"),
    dm(G3, i1("demand", "尚未交貨的產品增加到"), "這是「貨出不去」,不是需求提前"),
    dm(G4, i1("demand", "Check Point 2026Q3"), "網安硬體不是每一家都好"),
    dict(group=G4, text="台廠上一次:2021–2022 缺料時也是接單出貨比很高,2023 年有資料的 16 家裡 12 家營收衰退、營業利益中位數少 14%。", by="本機", who="18 家財報", date="2026-12-18", src="", flag="", note="友通 2023 年報重編,不列入比較"),
    dm(G4, i1("demand", "過度的榮景"), "國外同業上一輪的量尺:三年漲八成,接著一年掉三分之一"),
    dm(G4, i1("demand", "拋在後面"), "從高點(2023)到回穩(2025 年底)約兩年"),
    dm(G4, i1("demand", "多訂")),
] if d]
PLAYERS = [dict(name=p.get("name", ""), camp=p.get("country", ""), stage={"板卡與系統": "對手", "強固電腦": "對手", "工廠自動化": "對手", "POS": "客戶群", "網安設備平台的客戶": "客戶群", "邊緣 AI 模組": "上游"}.get(p.get("stage", ""), "對手"),
                headline=p.get("headline", ""), slip="", tw="", facts=[fact(x) for x in p.get("facts", [])]) for p in I1.get("peers", [])]
PRICES = [dict(item=x.get("name", "").replace("合約價", "").replace("(一般型,DDR4+DDR5 合計)", "").replace("(一般型)", ""), **{"from": x.get("from", "")}, to=re.sub(r"^20\d\dQ\d\s*", "", str(x.get("to", ""))), text=x.get("text", ""), by=x.get("by", ""), who=x.get("who", ""), date=x.get("date", ""),
          src=x.get("src", ""), flag=x.get("flag", "?"), note=x.get("note", "")) for x in I1.get("prices", [])
] + [dict(item="研華的售價", **{"from": "2025 年 10 月宣布"}, to="板類約 +4%、系統約 +8%", text="2026 年第一季起反映;另外跟大客戶談好隨記憶體報價調整的價格機制。公司 11 月法說自己拆:前九個月營收年增 49.1%,出貨量貢獻 28.6 個百分點、漲價貢獻 20.5 個百分點。",
         by="公司", who="研華法說(媒體轉述)", date="2025-11-05", src=U_ADV_HIKE, flag="?", note="板類 4%、系統 8% 只看到搜尋摘要;漲價貢獻 20.5 個百分點是 11 月法說的數字(出處見「需求是真是假」那一頁)"),
    dict(item="神基強固電腦", **{"from": "2026 年 2 月啟動協商"}, to="上半年已漲 20–30%", text="公司說不排除今年季季漲價;但前三季強固電腦營收只年增 16%。漲價 20–30%、營收只多 16%,出貨台數大概沒有增加(這句是我的推算,公司沒公布台數)。",
         by="公司", who="神基", date="2026-04-08", src=U_PPV, flag="✓", note=""),
    dict(item="融程電強固平板", **{"from": "2025 年 9 月起談"}, to="2026 年 3 月底幾乎所有客戶談完", text="不接受漲價的客戶暫停出貨;董事長說記憶體占硬體成本從一兩成變成八成。",
         by="公司", who="融程電董事長", date="2026-04-13", src=U_ROUND, flag="✓", note=""),
    dict(item="18 家毛利率", **{"from": f"2025 前三季"}, to=f"{GM_DOWN} 家下降", text=f"毛利多的 {DGP:.0f} 億元裡,營收變大 {VOL:+.0f} 億、毛利率變動 {MAR:+.0f} 億。漲價是成本轉嫁,沒有留下價差。".replace("-", "−"),
         by="本機", who="18 家財報", date="2026-11-14", src="", flag="", note=""),
] + [dict(item=f"{SL[c]}({'對照組' if adj_seg(a) == 'memmod' else '上游'})", **{"from": ""}, to="公司說法", text=a["say"], by="公司", who=SL[c] + "法說", date=a.get("date", ""), src=a.get("src", ""),
          flag=a.get("flag", "?"), note="記憶體模組廠是賺價差的一方,放在這裡對照" if adj_seg(a) == "memmod" else "") for c, a in ADJ.items() if a.get("say") and adj_seg(a) in ("mem", "memmod") and c in SL.index
]
WALLS = [dict(side=x.get("side", ""), date=x.get("date", ""), title=x.get("title", ""), text=x.get("text", ""), by=x.get("by", ""), who=x.get("who", ""), src=x.get("src", ""),
              flag=x.get("flag", "?"), note=x.get("note", "")) for x in I1.get("walls", [])]
TL = [
    dict(when="2027-01-10", what="12 月營收:研華、凌華、友通有沒有維持在 11 月的水準;11 月已經比今年高點回落一成以上的 10 家有沒有回升", who="月營收公告", by="本機", src="", flag="", slipped=""),
    dict(when="2027-01", what="新漢機器人控制器的 Intel 平台樣品", who="新漢 2026-11-17 法說", by="公司", src=main_src("8234"), flag="✓", slipped=""),
    dict(when="2027-03-31", what="各家第四季財報:存貨金額是再增還是開始降、有沒有認列存貨跌價損失;毛利率是持平還是回升", who="財報", by="本機", src="", flag="", slipped=""),
    dict(when="2027-03-31", what="研華第四季法說:毛利率有沒有落在指引的 36–38%;接單出貨比有沒有從 1.64 往 1 掉", who="研華 2026-11-04 法說", by="公司", src=main_src("2395"), flag="✓", slipped=""),
    dict(when="2027-05-15", what="2027 年第一季財報:費用率有沒有維持在今年的低水位(研華 17.8%、艾訊 19.7%)", who="財報", by="本機", src="", flag="", slipped=""),
    dict(when="2027-Q2", what="友通第二個 NVIDIA 相關專案量產(第三個是第三季)", who="友通 2026-11-11 法說", by="公司", src=main_src("2397"), flag="✓", slipped=""),
    dict(when="2027-Q2", what="研揚單季營收破 40 億元(公司說第一或第二季)", who="研揚 2026-11-17 法說", by="公司", src=main_src("6579"), flag="✓", slipped=""),
    dict(when="2027-Q2", what="新漢機器人控制器的 Qualcomm 產品(公司說最快第二季)", who="新漢 2026-11-17 法說", by="公司", src=main_src("8234"), flag="✓", slipped=""),
    dict(when="2027-09", what="安勤日本連鎖超商平板開始出貨(3 萬台以上)", who="安勤 2026-11-18 法說", by="公司", src="https://uanalyze.com.tw/articles/5487160079", flag="✓", slipped=""),
    dict(when="2027", what="廣積與 AMD 合作的機器人專案量產(2026 年第四季先做概念驗證)", who="廣積 2026-07-28 法說", by="公司", src="https://blog.fugle.tw/post/earnings-call-8050-2026-07-28", flag="✓", slipped=""),
    dict(when="2027", what="神基 2027 年營收年增 5–10%、強固電腦雙位數成長;無人機地面站占強固電腦 5–10%", who="神基 2026-11-13 法說", by="公司", src=main_src("3005"), flag="✓", slipped="無人機目標從 8–12% 下修過一次"),
    dict(when="2027", what="立端 2027 年營收高雙位數成長", who="立端 2026-12-04 法說(二手轉述)", by="公司", src=main_src("6245"), flag="?", slipped=""),
    dict(when="2028-Q1", what="威強電 400G 資料中心防火牆量產(公司說 2027 年至 2028 年第一季)", who="威強電 2026-12-02 法說", by="公司", src=main_src("3022"), flag="✓", slipped=""),
    dict(when="2028", what="威強電楊梅新廠試量產;凌華說機器人 2028 年起才有較明顯貢獻", who="威強電、凌華法說", by="公司", src=main_src("3022"), flag="✓", slipped=""),
] + [dict(when=w, what=what, who=who, by="公司", src=cl_src(c, d), flag="✓", slipped="") for w, what, who, c, d in (
    ("2026-12-21", "茂訊法說(2025 年底說 2026 年訂單能見度八到九成,要對)", "茂訊", "3213", ""),
    ("2027-Q1", "神基:零組件還貴的話第一季再漲價;第四季毛利率有沒有回到公司估的 31.1–31.7%", "神基 2026-11-13 法說", "3005", "2026-11-14"),
    ("2027-Q2", "伍豐三大手搖飲品牌約 910 家門店開始出貨", "伍豐 2026-12-18 法說", "8076", "2026-12-18"),
    ("2027-H2", "振樺電次世代 AI 晶片測試平台能不能量產(公司說下半年才看得清楚)", "振樺電 2026-12-18 法說", "8114", "2026-12-18"),
    ("2027", "瑞祺電通 2027 年營收雙位數成長;其陽 AI 伺服器與液冷 2027 年起逐步放量;融程電營收成長兩成以上", "各家法說", "6416", "2026-11-28"),
) if c in MEMBERS and cl_src(c, d)
] + [dict(when=x.get("when", ""), what=x.get("what", ""), who=x.get("who", ""), by=x.get("by", ""), src=x.get("src", ""), flag=x.get("flag", "?"), slipped="") for x in I1.get("timeline", [])
     if not any(k in str(x.get("what", "")) for k in ("COMPUTEX", "Embedded World", "GTC 2027", "Siemens 2027", "Beckhoff 公布", "綠能事業重組", "公聽會開始"))]
VIEW = [
    "這一波不是賺價差。漲價把記憶體成本轉給客戶,毛利率反而被稀釋;多賺的是營收變大、費用沒有跟著長。所以該問的不是「記憶體跌了毛利率哪裡來」,而是「營收撐不撐得住」。",
    "營收裡有多少是漲價?只有研華給了數字:前九個月成長 49 個百分點,約 20 個是漲價、約 29 個是出貨量。量是真的有長,但漲價那一塊在零件轉跌後會先消失。其他 17 家沒有公布這個拆法,我不能替它們估。",
    "零件轉跌的順序,TrendForce 估儲存先跌(2027 年第一季)、DRAM 晚一年(2028 年第一季)。我的判斷是營收先動、毛利率後動:客戶先停止提前下單,高價庫存要賣一到兩季。中間那一兩季最難看,2023 年上半年就是這個樣子;德國 Beckhoff 那一次是三年漲八成、隔年掉三分之一。",
    "這次跟 2022 年不一樣的地方是半導體設備、邊緣 AI、國防這些新需求。但只有研華(高階邊緣 AI 24.5%)、宸曜(AI 邊緣電腦約 42%)給得出占比,其他公司的「新需求」還分不出來是題材還是營收。",
    "存貨承受力差很多。研華、飛捷、宸曜這種獲利厚、存貨相對小的,跌價一成傷不到筋骨;新漢、其陽、廣積獲利薄、存貨大,同樣的跌價可以吃掉一整年。同一個族群,跌價時會走成兩種樣子。",
    "機器人對工業電腦還是題材:七家都發表了 Jetson Thor 主機,沒有一家說已經出貨給機器人客戶;公司自己講的時間是 2028 到 2030 年。",
]
STORY = dict(
    updated=TODAY, stages=["客戶群", "對手", "上游"], players_title="全球對手與客戶群",
    players_note="「客戶群」是台廠賣東西的對象(看它們的硬體需求);「對手」是同一站的國外同業(看它們的訂單是不是也在回落);「上游」是台廠買料的地方。",
    demand=dict(title="營收多三成,是真的有人要用,還是怕缺料先下單?", big=dict(num=f"{INV_MED:+.0f}%".replace("-", "−"), label=f"18 家存貨年增的中位數(2026 年第三季)。同一時間營收年增中位數是 {REV_MED:+.0f}%"), items=DEMAND,
                note="兩種訂單現在混在一起,財報分不開。能分開的時間點是記憶體合約價轉跌之後的那一兩季:提前下的單會消失,真需求會留下來。"),
    players=PLAYERS, prices=PRICES, walls=WALLS,
    positions=dict(title="18 家照「今年多賺的錢從哪來」分五類", axis="用 2026 前三季對去年同期:營業利益的增幅是營收增幅的幾倍(本機財報現算)。這個分法回答的是「營收掉的時候誰最痛」。", groups=GROUPS,
                   note="利益放大那一類看起來最好,但它是靠營收規模把費用攤薄的;營收一回落,放大的那一段會照同樣的倍數縮回去。分類的門檻(0.8 倍、1.5 倍)是我訂的,剛好在線上的公司換個門檻就換一類。"),
    follow=dict(title="營收都在長,撐起來的東西不一樣", rows=FOLLOW_ROWS, note="「題材占營收」各家口徑不同(有的是產品別、有的是應用別、有的是目標不是實績),不能橫向相加或直接比大小。"),
    timeline=TL, view=VIEW)

# ── 檢查與輸出 ─────────────────────────────────────────────────
import industry_tree as it    # noqa: E402
import tree_map               # noqa: E402
import tree_story             # noqa: E402

bad = it.validate(TREE) + tree_map.validate_map(TREE) + tree_story.validate(STORY, TREE)
for m in (m for ms in SEG_MEM.values() for m in ms):
    if m[3] not in ("✓", "?"):
        bad.append(f"{m[0]} {m[1]} 沒標 ✓ 或 ?")
sm, ss = tree_map.summary(TREE), tree_story.summary(STORY)
print(f"成員 {len(MEMBERS)} 檔(主名單 18 + 候選進樹 {len(MEMBERS) - 18});別掛錯 {len(EXCLUDED)} 檔:{'、'.join(x[1] for x in EXCLUDED) or '—'}")
print(f"樹幹 {len(TREE['trunk'])} 段、枝葉 {len(TREE['branches'])} 段;說法 {len(CLAIMS)} 家;考題 {len(QUIZ)} 題;來源 {len(SOURCES)} 個")
print(f"連結 {sm['links']} 條(本機查證檔 {N_LOCAL}、這次新查 {sm['links'] - N_LOCAL});A {sm['grade']['A']} B {sm['grade']['B']} C {sm['grade']['C']};開過原文 {sm['opened']};還沒供貨 {sm['tent']};沒連結的 {sm['unlinked']} 檔")
print(f"新查的連結裡,沒具名、併進本機那一條的 {MERGED} 條")
print("具名、而且說到已供貨的(要人工看過):")
for c, n, g, f in NAMED:
    print(f"   {g}{f} {SL[c]} → {n}")
if DROPPED:
    print("沒收進來的連結(成員不在樹上、應用別不在清單、或沒標等級):", ";".join(DROPPED))
print("故事層:", json.dumps(ss, ensure_ascii=False))
print("缺的來源檔:", "、".join(n for n, x in (("links_A", LA), ("links_B", LB), ("story_I1", I1)) if not x) or "沒有")
print("查核:", "全過" if not bad else "\n  " + "\n  ".join(bad))
if "--write" in sys.argv and not bad:
    os.makedirs("data/industry_trees/_story", exist_ok=True)
    json.dump(TREE, open("data/industry_trees/ipc.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(STORY, open("data/industry_trees/_story/ipc.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("已寫出 data/industry_trees/ipc.json 與 data/industry_trees/_story/ipc.json")
elif "--write" in sys.argv:
    print("查核沒過,沒有寫檔")
