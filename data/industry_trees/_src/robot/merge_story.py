# -*- coding: utf-8 -*-
"""把機器人的查證結果合併成故事檔 data/industry_trees/_story/robot.json(不動樹檔 robot.json)。

用法(在專案根目錄):
    python -X utf8 data/industry_trees/_src/robot/merge_story.py            # 只印結果、不寫檔
    python -X utf8 data/industry_trees/_src/robot/merge_story.py --write    # 驗證全過才寫檔

來源(都在這個資料夾,2026-12-19 查的):
    story_R1.json  需求(各家研究機構的出貨數字)、大腦晶片、其他關卡、美系六家進度、時間表
    story_R2.json  中國五家進度、零件價格、兩邊的政策牆、台廠最新說法、時間表
    cards_R3.json  14 家台廠的公司卡(核心技術、護城河、市場題材、未來風險、明年要盯),2026-12-20 查的
前兩份的起點是一份別人做的產業簡報(旺來機器人產業研究,2026-12)。簡報只當線索,每一條都自己開原文查過;
跟簡報對不上的地方寫在各條的註裡。故事檔不要手改:改來源檔或這支腳本的手寫區,再跑一次。
"""
import json
import os
import sys

import pandas as pd

sys.path.insert(0, os.getcwd())
HERE = os.path.dirname(os.path.abspath(__file__))
SL = pd.read_csv("data/stock_list.csv", dtype=str).set_index("code")["name"]
TODAY = "2026-12-20"
R1 = json.load(open(os.path.join(HERE, "story_R1.json"), encoding="utf-8"))
R2 = json.load(open(os.path.join(HERE, "story_R2.json"), encoding="utf-8"))
R3 = json.load(open(os.path.join(HERE, "cards_R3.json"), encoding="utf-8")) if os.path.exists(os.path.join(HERE, "cards_R3.json")) else {}
sys.path.insert(0, os.path.join(HERE, "..", "cyber"))
import fin_local as FL        # noqa: E402  本機財報算 2026 前三季對去年同期(跟資安樹共用)


def note(s: str) -> str:
    """查證註記:把「線索」改叫「簡報」,只剩「跟簡報一致」的就不留。"""
    s = str(s or "").replace("線索", "簡報")
    for k in ("數字與簡報一致。", "與簡報一致。", "數字與簡報一致", "與簡報一致"):
        s = s.replace(k, "")
    return s.strip()


def fact(x: dict, group: str = "", n: str = None) -> dict:
    d = dict(text=x.get("text", ""), by=x.get("by", ""), who=x.get("who", ""), date=x.get("date", ""), src=x.get("src", ""), flag=x.get("flag", "?"), note=note(x.get("note")) if n is None else n)
    if group:
        d["group"] = group
    return d


def find(rows: list, kw: str) -> dict:
    return next((x for x in rows if kw in x.get("text", "")), {})


# ── 需求是真是假 ────────────────────────────────────────────────
D1, D2 = R1.get("demand", []), R2.get("demand", [])
G1, G2, G3 = "① 賣了多少台(三家算法不同,不能放一起比)", "② 買去做什麼", "③ 明年的預估"
DEMAND = [fact(x, g) for g, kws in (
    (G1, ("出貨近 2.5 萬台", "第 3 季全球出貨超過 1.6 萬台", "產量超過 4 萬台")),
    (G2, ("三種用途合計", "製造只占 13%", "生產作業", "100 公分以下")),
    (G3, ("7.5 萬台", "最多」15 萬台", "受訪專家估 2027 年")),
) for kw in kws for x in [find(D1, kw)] if x] + [fact(x, G3) for x in D2]
BIG = dict(num="69%", label="2026 上半年賣出去的人形機器人,用在科研教育、表演展示、政府資料收集的比例(IDC)。2025 全年是 83.8%")

# ── 卡在哪裡(大腦晶片 + 其他關卡)──────────────────────────────────
CHIP_G = (("① 大腦:NVIDIA Jetson Thor", ("開賣", "早期採用者", "新名單", "全線漲價", "T3000")),
          ("② 模型在機器人身上跑多快", ("132 毫秒", "獨立開發者", "N1.7", "Helix 分兩層")),
          ("③ 自己做晶片的 Tesla", ("設計定案", "股東會說")),
          ("④ 中國的替代晶片", ("旭日 S600",)))
GATE_G = (("⑤ 電池撐多久", ("90 分鐘", "2.3 度電")), ("⑥ 做事有多快", ("1,000 件", "1,200 件")), ("⑦ 安全標準", ("ISO 25785",)),
          ("⑧ 訓練資料", ("停止營運", "106 家", "每小時數百")), ("⑨ 手", ("13 個自由度",)))
GATES = [fact(x, g) for rows, groups in ((R1.get("chip", []), CHIP_G), (R1.get("gates", []), GATE_G)) for g, kws in groups for kw in kws for x in [find(rows, kw)] if x]
N_SRC = len(R1.get("chip", [])) + len(R1.get("gates", []))

# ── 誰跑最快 ──────────────────────────────────────────────────
STAGE_FIX = {"1X NEO": "已生產未交貨"}      # 工廠已在生產、但做出來的先給內部測試,查不到第三方證實有消費者收到貨
PLAYERS = [dict(name=p["name"], camp=p.get("camp", ""), stage=STAGE_FIX.get(p["name"], p.get("stage", "")), headline=p.get("headline", ""),
                slip=p.get("slip", ""), tw="" if p.get("tw") == "沒查到" else p.get("tw", ""), facts=[fact(x) for x in p.get("facts", [])])
           for p in R1.get("players", []) + R2.get("players", [])]

# ── 價格往哪走 ─────────────────────────────────────────────────
jet = find(R1.get("chip", []), "全線漲價")
asp = next((x for p in R2.get("players", []) for x in p.get("facts", []) if "平均售價" in x.get("text", "")), {})
PRICES = ([dict(item="整機均價(宇樹人形)", **{"from": "2023 年 59.34 萬人民幣"}, to="2025 年 16.64 萬(兩年 −72%)", **fact(asp))] if asp else []) + [
    dict(item=x.get("item", ""), **{"from": x.get("from", "")}, to=x.get("to", ""), **fact(x)) for x in R2.get("prices", [])
] + ([dict(item="大腦模組(NVIDIA Jetson T5000)", **{"from": "2,999 美元"}, to="4,999 美元(+67%)", **fact(jet))] if jet else [])

# ── 政策牆 ────────────────────────────────────────────────────
WALLS = [dict(side=x.get("side", ""), date=x.get("date", ""), title=x.get("title", ""), **{k: v for k, v in fact(x).items() if k != "date"}) for x in R2.get("walls", [])]

# ── 台廠位置:照「站哪一邊」分(分法是我訂的,依據是這次查到的公司說法)──────────────
GROUPS = [
    dict(name="接美系訂單", text="美國擋中國整機,美系整機廠要找非中國的零件。這一群等的是美系量產,而美系量產一直在延。", codes=["2049", "2464", "2233", "3023"]),
    dict(name="賣給中國廠、或主要在中國生產", text="中國量大、價格掉得快。這一群看得到出貨,但要看毛利撐不撐得住。", codes=["4540", "4566", "1597"]),
    dict(name="自己做關節或平台,沒有具名客戶或數量", text="多數講的是產品和方向。和大 7 月法說說諧波與行星減速器已開始供貨給數家客戶,但客戶保密、沒有數量。", codes=["2308", "1504", "1536", "2359"]),
    dict(name="做大腦主機(工業電腦)", text="七家台廠都發表了 Jetson Thor 主機,沒有一家說已出貨給機器人客戶。細節在工業電腦那棵樹。", codes=["2395", "6166"]),
]
# ── 營收有沒有跟上 ─────────────────────────────────────────────
PROG = {
    "2049": "滑軌 2027 年初開始分批出貨(要對);給矽谷客戶的雙臂物流機器人已延過一次,鉅亨寫年底小批量出貨、民報寫數量與交期都沒定",
    "2395": "機器人占營收多少沒公布;Jetson Thor 主機已發表,沒說出貨給誰",
    "2464": "12/10 法說(第三方整理):北美人形客戶已正式量產供貨,沒給出貨量;年底前有沒有真的下到 5 萬顆要對,公司自己估要賣到 30 萬顆才損益兩平",
    "4540": "蘇州新廠 2027 年第一季開始營運;中國市場占營收超過八成",
    "1536": "7/22 法說公司說諧波與行星減速器已開始供貨數家客戶(保密、沒數量);「明年 10 萬套」是記者寫的;前三季一季比一季虧得多",
    "1597": "「年底出貨」和「年底完成原型」同一頁兩種說法,要對",
    "2233": "10 月以後沒有新說法;赴美設廠要等董事會通過",
    "3023": "12/09 法說:2027 年整體營收雙位數成長,人形列為聚焦領域但沒給數字;公司說 2028 年是起飛的關鍵年",
    "2308": "10 月以後沒有新說法;公司說不做整機,只做關節模組等零件",
    "1504": "10 月以後沒有新說法;認證進度沒查到",
    "6166": "公司 7 月說 2027 年試量產、2028 年才較大規模放量",
    "4566": "「明年占營收兩成」是法人預期,而且是散熱加人形合計,不是公司給的機器人目標",
    "2359": "講的是四足機器狗,不是人形",
}
TW = [x for x in R2.get("tw", []) + R2.get("tw_older", []) if str(x.get("code")) in SL.index]
# 12/20 做公司卡時重開原文,抓到兩條舊說法寫過頭,這裡更正(來源檔 story_R2.json 不動)
DRIVER_FIX = {
    "4540": "優分析 10/30 原文寫有出貨的是 CPO 設備用的螺桿(兩家台系客戶);機器人只寫「已切入供應鏈」。機器人加 CPO 合計約占營收 5%。蘇州新廠規劃 2026 年底完工、2027 年第一季開始營運。",
    "4566": "公司說人形機器人關節零件拿到陸系客戶訂單,速度比預期快;無錫廠產能滿載,正評估再擴一倍。9 月報導說已打進中國人形關節零件大廠。「明年占營收兩成」是法人預期(散熱加人形合計),不是公司說的。",
}
FOLLOW = [dict(code=str(x["code"]), share=x.get("share", ""), driver=DRIVER_FIX.get(str(x["code"]), x.get("text", "")), prog=PROG.get(str(x["code"]), ""), by=x.get("by", ""), who=x.get("who", ""),
               date=x.get("date", ""), src=x.get("src", ""), flag=x.get("flag", "?")) for x in TW]

# ── 公司卡(格式同資安樹:五個格子,每條標誰說的、哪一天、有沒有開過原文)──────────────────
SEG_OF = {c: g["name"] for g in GROUPS for c in g["codes"]}
SEG_OF["4585"] = "做協作手臂與整機"
SHARE_OF = {str(x["code"]): x.get("share", "") for x in TW}
SEG_ORDER = [g["name"] for g in GROUPS] + ["做協作手臂與整機"]


def fin_line(c: str) -> str:
    try:
        return FL.line(FL.one(c))
    except Exception:           # 本機沒有這家的財報就不印
        return ""


import tree_story             # noqa: E402

CARD_ROWS = []

for co in R3.get("companies", []):
    c = str(co.get("code", ""))
    if c in SL.index:
        CARD_ROWS.append(tree_story.card_row(co, seg=SEG_OF.get(c, ""), fin=fin_line(c), mix=("機器人占營收:" + SHARE_OF[c]) if SHARE_OF.get(c) else "機器人占營收:公司沒公布"))
CARD_ROWS.sort(key=lambda r: SEG_ORDER.index(r["seg"]) if r["seg"] in SEG_ORDER else 99)

# ── 時間表 ────────────────────────────────────────────────────
TL = [dict(when=x.get("when", ""), what=x.get("what", ""), who=x.get("who", ""), by=x.get("by", ""), src=x.get("src", ""), flag=x.get("flag", "?"), slipped=x.get("slipped", ""))
      for x in R1.get("timeline", []) + R2.get("timeline", [])]

VIEW = [
    "台數在長是真的,但約七成還是買去研究、表演、收資料。真的在工廠做生產作業的,Frost & Sullivan 算上半年只有 1,200 台。現在的需求是「有人買」,還不是「有人靠它賺錢」。",
    "美國這邊還沒有一家把機器大量交到外部客戶手上:Tesla 對外交貨延到約 2027 年底;Figure 說交了 350 台,但有媒體指出那是工廠產出;Agility、Apptronik 都是 2027 年才給客戶。台廠接的美系訂單(上銀的滑軌、盟英的減速機)時間也都落在 2027 年。2027 年是對答案的一年。",
    "中國那邊量大,但價格掉得很快:宇樹人形均價兩年掉 72%,靈巧手成本一年掉八成,綠的諧波把擴產案延兩年、毛利率是 2021 年以來最低。零件價格這樣掉,賣零件給中國廠的生意要看毛利,不能只看出貨量。",
    "兩道牆把市場切成兩半:美國 FCC 擋外國製整機,中國管制關節、技術和稀土出口。台廠站哪一邊,比做哪一種零件更重要;站美系這邊的要等美系量產。",
    "大腦在漲價(Jetson T5000 模組漲 67%)、關節在跌價。整機成本往哪走,要看兩邊誰快。",
    "日本 Harmonic Drive 的接單是最直接的溫度計:整體接單年增 87%,但人形機器人那一季只有 2.22 億日圓,公司自己說人形的大量產案要等 2028 到 2030 年。",
]
STORY = dict(
    updated=TODAY,
    demand=dict(title="出貨一年變四倍,是真的有人要用嗎?", big=BIG, items=DEMAND,
                note="三家研究機構對同一個上半年算出 2.2 萬、2.5 萬、3.6 萬台,差在算不算小型機。看趨勢可以,不要拿不同機構的數字互相加減。"),
    extra=[dict(tab="卡在哪裡", title="大腦晶片、電池、速度、安全標準、資料、手", items=GATES,
                note="分揀速度那兩筆只看到搜尋摘要(原站擋自動讀取),而且沒有同一種工作、同一班次的對照實測。")],
    players=PLAYERS, prices=PRICES, walls=WALLS,
    positions=dict(title="台廠站在哪一邊", axis="美國的牆擋中國整機,中國的牆擋關節和稀土出口。照這次查到的公司說法,把有講話的台廠分成四群。", groups=GROUPS,
                   note="分法是我訂的,依據只有公司自己講的客戶與產地;沒有公司公布過「中國占機器人營收多少」。全球傳動、直得的中國占比是整家公司的,不是機器人那一塊。"),
    follow=dict(title="講了機器人的公司,營收有沒有跟上", rows=FOLLOW,
                note="累計營收是整家公司的,不是機器人那一塊。占比沒公布的,營收成長不能算在機器人頭上。12/20 再查一輪:11–12 月有新說法的只有上銀、直得、研華、信邦、盟立五家,其餘最新停在 7–10 月。"),
    timeline=TL, view=VIEW)
if CARD_ROWS:
    STORY["cards"] = dict(title="公司卡:核心技術、護城河、市場題材、未來風險、明年要盯", rows=CARD_ROWS,
                          note="2026-12-20 查的。「本機資料」那一行是整家公司的財報,不是機器人那一塊。護城河格子空著的(全球傳動、東元、時碩工業)是機器人這塊沒查到認證、供應商編碼、專利或具名客戶,不是漏寫。")

# ── 檢查與輸出 ─────────────────────────────────────────────────
import industry_tree as it    # noqa: E402

TREE = it.load_all().get("robot", {})
bad = tree_story.validate(STORY, TREE)
members = {str(m[0]) for key in ("trunk", "branches") for seg in TREE.get(key, []) for m in seg.get("members", [])}
off = [f"{c} {SL[c]}" for c in {r["code"] for r in FOLLOW} | {c for g in GROUPS for c in g["codes"]} if c not in members]
print("需求", len(DEMAND), "/", len(D1) + len(D2), "筆;卡在哪裡", len(GATES), "/", N_SRC, "筆;玩家", len(PLAYERS), "家;價格", len(PRICES), ";牆", len(WALLS), ";營收", len(FOLLOW), "家;時間表", len(TL))
print("故事層:", json.dumps(tree_story.summary(STORY), ensure_ascii=False))
print("故事層提到、但機器人樹上沒有的公司:", "、".join(off) or "沒有")
print("查不到的(來源檔 not_found):", len(R1.get("not_found", [])) + len(R2.get("not_found", [])), "條")
print("公司卡:", "、".join(f"{SL[r['code']]}({sum(len(r[k]) for k, _ in tree_story.CARD_KEYS)} 條" + (",缺 " + "/".join(r["missing"]) if r["missing"] else "") + ")" for r in CARD_ROWS) or "沒有")
print("查核:", "全過" if not bad else "\n  " + "\n  ".join(bad))
if "--write" in sys.argv and not bad:
    os.makedirs("data/industry_trees/_story", exist_ok=True)
    json.dump(STORY, open("data/industry_trees/_story/robot.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("已寫出 data/industry_trees/_story/robot.json")
elif "--write" in sys.argv:
    print("查核沒過,沒有寫檔")
