# -*- coding: utf-8 -*-
"""把四份查證結果(slice_A..D.json)合併成 data/industry_trees/ai_rack.json。可重跑。
用法(在專案根目錄):python -X utf8 <這支> [--write]
"""
import json
import os
import re
import sys

sys.path.insert(0, os.getcwd())
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
SL = pd.read_csv("data/stock_list.csv", dtype=str).set_index("code")["name"]
S = {k: json.load(open(os.path.join(HERE, f"slice_{k}.json"), encoding="utf-8")) for k in "ABCDE"}          # E = 2026-12-11 依宏致 12 月兩場法說補的(宏致、Bloom Energy 燃料電池鏈)

# ── 節點(神經圖一格)= (列, id, 名稱, 一句話, [來源站]) ─────────────────────
ROWS = ["晶片:設計、製造、記憶體", "封裝、測試、載板", "板子與零件", "機櫃與水冷", "網路", "機櫃電源", "機房外的電"]
NODES = [
    (0, "asic", "自研晶片設計服務", "替雲端大廠把晶片設計做完、向台積電投片", ["C:asic"]),
    (0, "foundry", "晶圓代工", "3 奈米、2 奈米,幾乎由台積電獨占", ["A:foundry"]),
    (0, "wafer", "矽晶圓與耗材", "矽晶圓、光罩盒、鑽石碟、再生晶圓", ["A:wafer"]),
    (0, "memory", "記憶體", "高頻寬記憶體台灣沒人做,台廠吃排擠缺貨", ["A:memory"]),
    (1, "cowos", "CoWoS 先進封裝", "把運算晶片和記憶體並排封在一起", ["A:cowos"]),
    (1, "cowos_eq", "封裝設備", "清洗蝕刻、點膠、黏晶、壓膜、除泡", ["A:cowos_eq"]),
    (1, "test", "晶片測試", "探針卡、測試座、分選機、代工測試", ["A:test", "B:test_equip"]),
    (1, "substrate", "ABF 載板", "晶片和主機板之間的轉接板", ["A:substrate"]),
    (1, "sub_mat", "載板材料與設備", "低熱膨脹玻纖布、真空壓膜機", ["A:sub_mat"]),
    (2, "ccl", "銅箔基板與銅箔", "電路板的原料板,等級 M7 到 M9", ["B:ccl", "B:copper_foil"]),
    (2, "pcb", "電路板", "幾十層的主機板、交換器板", ["B:pcb"]),
    (2, "bmc", "管理晶片與韌體", "遠端開關機、監看溫度的小晶片(BMC)", ["B:bmc", "B:firmware"]),
    (2, "parts", "訊號、時脈、電容", "訊號重整晶片、石英振盪器、陶瓷電容", ["B:retimer", "B:timing", "B:mlcc"]),
    (2, "socket", "插座與連接器", "處理器插座、記憶體模組座", ["B:socket", "C:connector", "E:connector"]),
    (2, "fan", "風扇", "全水冷之後用量變少", ["B:fan"]),
    (3, "chassis", "機殼與機櫃", "托盤外殼、機櫃鐵架、水冷側櫃", ["B:chassis"]),
    (3, "rail", "滑軌", "讓每層伺服器像抽屜一樣拉出來", ["C:rail"]),
    (3, "rack_odm", "整櫃組裝", "裝好、測完,整座送進機房", ["B:rack_odm", "B:rack_test"]),
    (3, "coldplate", "水冷板與分歧管", "貼在晶片上帶走熱的金屬板", ["C:coldplate"]),
    (3, "qd", "快接頭", "插拔時自動封住不漏液的接頭", ["C:qd"]),
    (3, "cdu", "冷卻液分配裝置", "機櫃水路的幫浦加熱交換站", ["C:cdu"]),
    (3, "heat", "機房排熱", "板式熱交換器、冰水主機", ["C:heat"]),
    (4, "copper", "銅纜與線束", "機櫃內一兩公尺的高速線與電源線", ["C:copper"]),
    (4, "switch", "交換器", "把機櫃連成一張網", ["C:switch"]),
    (4, "opt_epi", "光通訊:磊晶", "雷射與檢光晶片的原料片", ["C:opt_epi"]),
    (4, "opt_chip", "光通訊:雷射晶片", "把磊晶片做成雷射與檢光晶片", ["C:opt_chip"]),
    (4, "opt_passive", "光通訊:被動元件", "光纖陣列、濾光片、高芯數光纜", ["C:opt_passive"]),
    (4, "opt_module", "光通訊:模組", "可以插進交換器的光收發模組", ["C:opt_module"]),
    (5, "psu", "電源供應器", "把交流電轉成機櫃用的直流電", ["D:psu"]),
    (5, "hvdc", "800 伏直流換代", "電源搬到機櫃外,用高壓直流送進來", ["D:hvdc"]),
    (5, "bbu", "備援電池", "停電時先頂幾十秒到幾分鐘", ["D:bbu"]),
    (5, "cap", "電源用電容", "鋁電解、固態、固液混合電容", ["D:cap"]),
    (5, "pmic", "電源晶片", "把電一路降到晶片吃的 1 伏以下", ["D:pmic", "B:power_ic"]),
    (6, "xfmr", "電力變壓器", "把高壓電網的電降給機房用", ["D:xfmr"]),
    (6, "swgr", "配電盤與開關", "分電、切斷故障的設備", ["D:swgr"]),
    (6, "cable", "電力電纜", "變電所到機房的中高壓電纜", ["D:cable"]),
    (6, "gen", "現場自備發電", "電網接不上就自己發電:燃氣渦輪、燃料電池", ["D:gen", "E:gen"]),
    (6, "gridq", "接電排隊", "向電力公司申請接上電網(沒有台廠)", ["D:gridq"]),
]
NODE_OF = {s: n[1] for n in NODES for s in n[4]}

# ── 樹幹與枝葉 = (key, 種類, 段名, 在做什麼, 全球主要玩家, 說明或推動力, [節點]) ──────────
STAGES = [
    ("t1", "trunk", "晶圓代工與晶圓材料", "把設計好的運算晶片做在矽晶圓上;開工前要先有矽晶圓、光罩盒和研磨耗材。",
     "台積電(先進製程幾乎獨占)、三星、英特爾;矽晶圓:信越、勝高、環球晶",
     "台積電 2026-07 法說:3 奈米以下供需缺口相當大,需求可能強到 2029 或 2030 年,蓋新廠要 2–3 年;2026 年資本支出上修到 600–640 億美元。環球晶 11 月說 2027 年矽晶圓會比 2026 年更缺。",
     ["foundry", "wafer"]),
    ("t2", "trunk", "記憶體", "高頻寬記憶體(HBM)疊在運算晶片旁邊餵資料。台灣沒有公司量產,台廠做的是被它排擠而缺貨的一般型記憶體和記憶體封裝。",
     "SK 海力士、三星、美光(三家寡占)",
     "摩根士丹利估 Vera Rubin 一櫃的記憶體約 200 萬美元、占整櫃約四分之一,上一代只有約 37 萬美元。南亞科第 3 季平均售價季增約 60%;華邦電說 2027 年比 2026 年更緊。",
     ["memory"]),
    ("t3", "trunk", "先進封裝與晶片測試", "CoWoS 把運算晶片和高頻寬記憶體並排封在一片中介層上;封裝前後都要通電測試(探針卡、測試座、分選機)。",
     "封裝:台積電(主力)、日月光投控、艾克爾;測試:愛德萬、泰瑞達、福達電子",
     "魏哲家 7 月說先進封裝產能緊到限制客戶產品上市;法人估台積電 CoWoS 月產能 2026 年底 13–14 萬片、2027 年底 18–20 萬片。日月光說瓶頸是廠房空間、不是訂單。京元電子 2026 年資本支出兩度上修到 500 億元。",
     ["cowos", "test"]),
    ("t4", "trunk", "封裝設備", "封裝廠產線上的機器:清洗蝕刻、點膠、黏晶、壓膜烘烤、除泡。",
     "迪思科、貝思、ASMPT、東京威力科創;台廠是在地供應商",
     "部分設備交期從 6–9 個月拉長到 9–12 個月。弘塑稼動率 100–120%;印能科技明年產能要翻倍。這一站的公司幾乎都不點名客戶。",
     ["cowos_eq"]),
    ("t5", "trunk", "ABF 載板與材料", "載板是晶片和主機板之間的轉接板;骨架是低熱膨脹玻纖布,一層層疊上去要用真空壓膜機。",
     "載板:揖斐電、欣興、新光電氣、奧特斯、南電、景碩;玻纖布:日東紡",
     "高盛估 ABF 載板缺口 2026 下半年 14%、2027 年 34%、2028 年 51%。日東紡滿載,福島新廠 2027 年 7 月才出貨。高盛說真空壓膜機交期排到 2031 年,是整條鏈上排最久的機器。",
     ["substrate", "sub_mat"]),
    ("t6", "trunk", "銅箔基板與電路板", "玻纖布浸樹脂、貼銅箔壓成銅箔基板,再做成幾十層的主機板與交換器板。",
     "板材:台光電、台燿、聯茂、斗山、松下;電路板:金像電、滬電、勝宏、TTM",
     "摩根士丹利估一櫃的電路板約 11.7 萬美元,上一代約 3.5 萬美元。台光電說銅箔基板未來兩年滿產、第四季漲 5–20%,玻纖布估 2027 下半年才緩解。下一代 Kyber 機櫃因電路板難做延到 2028 年(SemiAnalysis)。",
     ["ccl", "pcb"]),
    ("t7", "trunk", "板上晶片與零件", "板子上的小零件:管理晶片(BMC)、開機韌體、訊號重整晶片、石英振盪器、電容、處理器插座、風扇。",
     "管理晶片:信驊;電容:村田、三星電機、國巨;插座:泰科、安費諾、嘉澤",
     "金額占整櫃很小(電容一櫃約 4,320 美元,不到千分之一),但顆數暴增:新唐說一櫃的管理晶片從 10–20 顆增加到 80–120 顆。石英和插座廠的 AI 營收多半來自光模組或一般伺服器,不是輝達機櫃。",
     ["bmc", "parts", "socket", "fan"]),
    ("t8", "trunk", "機殼與滑軌", "托盤的金屬外殼、整座機櫃的鐵架,和讓每層伺服器像抽屜一樣拉出來的滑軌。",
     "勤誠、晟銘電、川湖、營邦、鴻海(自製)",
     "不缺產能,缺的是別人的料:勤誠說客戶缺記憶體、GPU 時會放慢提貨;法人說川湖第 3 季稼動率從八成降到六成。滑軌的議題是專利與第二供應商。",
     ["chassis", "rail"]),
    ("t9", "trunk", "整櫃組裝", "把運算托盤、交換器、電源、水冷管路裝進機櫃,測試後整座送進機房。",
     "鴻海、廣達、緯創、緯穎、英業達、美超微、戴爾",
     "最貴的 GPU 和記憶體只是過手,代工廠賺的是組裝與自製零件:2026 第三季毛利率鴻海 6.02%、緯創 5.9%、英業達 4.17%。廣達說第三、四季 AI 機櫃櫃數略減,營收靠單價撐。",
     ["rack_odm"]),
    ("t10", "trunk", "銅纜與交換器", "機櫃裡距離只有一兩公尺,晶片與交換器之間用銅線連;交換器把機櫃連成一張網。",
     "線纜:安費諾、泰科、莫仕、Credo;交換器:Celestica、輝達、Arista、思科、智邦",
     "TrendForce:2027 年機櫃內高速連線仍以銅纜為主。Dell'Oro 說 AI 交換器是供給受限、不是需求受限。銅纜晶片廠 Credo 單一客戶 xAI 約占一半營收,客戶很集中。",
     ["copper", "switch"]),
    ("t11", "trunk", "機櫃電源", "把機房的交流電轉成機櫃用的直流電;停電時由備援電池先頂;下一代改用 800 伏直流、把電源搬到機櫃外。",
     "台達電、光寶科、Flex、麥格米特;電池:松下;電源晶片:英飛凌、MPS",
     "一座 GB300 機櫃耗電約 132–142 千瓦,Vera Rubin 約 225 千瓦。800 伏換代比原先喊的慢:AES-KY 11 月說既有客戶專案延到 2027 下半年甚至年底。備援電池不缺貨,順達稼動率只有六到七成。",
     ["psu", "hvdc", "bbu", "cap", "pmic"]),
    ("t12", "trunk", "水冷與排熱", "冷板貼在晶片上帶走熱,分歧管和快接頭把冷卻液送到每一層,冷卻液分配裝置再把熱交給機房冰水。",
     "冷板:Cooler Master、奇鋐、BOYD、雙鴻;分配裝置:Vertiv、施耐德;冰水主機:Trane、Carrier",
     "摩根士丹利估一櫃的水冷零件約 5 萬美元,只占整櫃 1% 左右。奇鋐 11 月說供給還是遠遠不足。快接頭新進者多,風險從缺貨轉到漏液與認證。",
     ["coldplate", "qd", "cdu", "heat"]),
    ("b1", "branch", "雲端大廠自研晶片", "替雲端大廠把自己定規格的晶片做完後段設計、向台積電投片、協調封裝測試。",
     "博通(Counterpoint 估 2027 年市占約 60%)、Marvell",
     "Google、亞馬遜、微軟、Meta 不想只買輝達,自己定規格做晶片。TrendForce:2026 年用自研晶片的 AI 伺服器占出貨 27.8%,2030 年近四成。台廠都不點名客戶,客戶名字幾乎全是法人或研究機構說的。",
     ["asic"]),
    ("b2", "branch", "光通訊", "把電訊號轉成光,在機櫃與機櫃之間傳;從磊晶、雷射晶片、被動元件到光收發模組。",
     "中際旭創、新易盛、Coherent、Lumentum、博通",
     "機櫃內用銅、機櫃之間用光;速度往 800G、1.6T 走,光模組用量跟著放大。這一段整段引自系統的光通訊樹(2026-11-16 版),這次沒有重新查證,細節看光通訊樹。",
     ["opt_epi", "opt_chip", "opt_passive", "opt_module"]),
    ("b3", "branch", "機房外的電", "把高壓電網的電接進機房:變壓器、開關設備、電纜,接不上就自己蓋電廠。",
     "日立能源、西門子能源、GE Vernova、伊頓、施耐德",
     "機櫃做得出來,電接不上。美國電力變壓器平均交期 128 週(伍德麥肯茲 2025 年第二季);Google 主管說接電要四到十年;GE Vernova 的燃氣渦輪 2029、2030 兩年只剩約 10 百萬瓩可賣。台灣電纜廠的生意是台電和科技廠建廠,不是美國資料中心。電網接不上時的另一條路是在現場用燃料電池發電:Bloom Energy 對供應鏈的目標是 2026 年 1.5GW、2027 年 3.5–4GW,台廠有宏致(電纜)、高力(反應模組與熱交換器)、康舒(逆變器)。",
     ["xfmr", "swgr", "cable", "gen"]),
]
STAGE_OF_NODE = {n: st[0] for st in STAGES for n in st[6]}
STAGE_OVERRIDE = {("1504", "heat"): "b3"}          # 東元:冰水主機只是轉型方向,主體是機電與電力設備
NODE_OVERRIDE = {("B", "2357"): "rack_odm", ("B", "2360"): "test", ("B", "2059"): "rail"}
DROP_MEMBER = {("B", "2059"), ("C", "3533", "connector")}   # 同一家同一格重複的那一筆
RANK = {"A": 0, "B": 1, "C": 2}


def clean(t: str) -> str:
    t = re.sub(r"[((]清單外補充[))]|[((]補充[))]|[((]補充線索,未查證[))]。?", "", t or "")
    t = t.replace("清單掛在先進封裝,實際是測試設備", "是測試設備,不是封裝設備").replace("不在這次清單上", "這次沒有重新查證")
    t = t.replace("清單寫「GPU 多相電源晶片」,但", "").replace("清單的線索也說", "").replace("人工智慧", "AI")
    for x, y in (("清單把它掛在記憶體站", "常被歸在記憶體"), ("清單線索的", "外界說的"), ("(清單內 3711 的子公司,是封測廠不是品牌)", "(日月光投控的子公司)"),
                 ("我打開的", "實際開頁的"), ("是我的對應", "是查證時的對應"), ("是我的推論", "是查證時的推論"), ("是我自己算的", "是自己除出來的")):
        t = t.replace(x, y)
    return t.strip()


# ── 成員 ───────────────────────────────────────────────────────
mem: dict = {}          # (code, node) → dict
order: list = []
for k, d in S.items():
    for m in d["members"]:
        c = str(m["code"])
        if (k, c) in DROP_MEMBER or (k, c, m["stage_id"]) in DROP_MEMBER:
            continue
        node = NODE_OVERRIDE.get((k, c)) or NODE_OF[f"{k}:{m['stage_id']}"]
        key = (c, node)
        rec = dict(code=c, node=node, role=clean(m["role"]), flag=m["flag"], lv=m["status"], share=clean(m.get("share", "")), sl=k)
        if key in mem:
            old = mem[key]
            old["role"] = old["role"] + ";" + rec["role"]
            old["lv"] = min(old["lv"], rec["lv"], key=RANK.get)
            old["flag"] = "✓" if "✓" in (old["flag"], rec["flag"]) else "?"
            old["share"] = old["share"] or rec["share"]
        else:
            mem[key] = rec
            order.append(key)
codes_nodes: dict = {}
for c, n in order:
    codes_nodes.setdefault(c, []).append(n)
missing = [c for c in codes_nodes if c not in SL.index]
assert not missing, missing

trunk, branches = [], []
for key, kind, stage, what, glob, note, nodes in STAGES:
    ms: dict = {}
    for n in nodes:
        for c, nn in order:
            if nn != n or STAGE_OVERRIDE.get((c, n), key) != key:
                continue
            r = mem[(c, n)]
            if c in ms:
                ms[c][2] += ";" + r["role"]
                ms[c][4] = min(ms[c][4], r["lv"], key=RANK.get)
                ms[c][3] = "✓" if "✓" in (ms[c][3], r["flag"]) else "?"
                ms[c][5] = ms[c][5] or r["share"]
            else:
                ms[c] = [c, SL[c], r["role"], r["flag"], r["lv"], r["share"]]
    for (c, n), tgt in STAGE_OVERRIDE.items():       # 被搬到別段的那一筆
        if tgt == key and (c, n) in mem:
            r = mem[(c, n)]
            if c in ms:
                ms[c][2] += ";" + r["role"]
            else:
                ms[c] = [c, SL[c], r["role"], r["flag"], r["lv"], r["share"]]
    seg = dict(stage=stage, what=what)
    seg["global"] = glob
    if kind == "trunk":
        seg["note"] = note
        seg["members"] = list(ms.values())
        trunk.append(seg)
    else:
        seg["push"] = note
        seg["members"] = list(ms.values())
        branches.append(seg)

rows = [dict(name=r, nodes=[]) for r in ROWS]
for ri, nid, name, sub, _ in NODES:
    rows[ri]["nodes"].append(dict(id=nid, name=name, sub=sub, members=[c for c, n in order if n == nid]))

# ── 連結 ───────────────────────────────────────────────────────
CHAIN_KW = ["日月光", "日東紡", "博通", "Broadcom", "英特爾", "EMIB", "鴻海", "艾克爾"]
KW = [("gen", ["Bloom", "燃料電池"]), ("hvdc", ["800 伏", "高壓直流", "固態變壓器"]), ("cdu", ["冷卻液分配", "液冷"]), ("qd", ["快接頭"]), ("rail", ["滑軌"]),
      ("socket", ["插座", "插槽", "模組座", "Socket"]), ("heat", ["熱交換器", "冰水"]), ("xfmr", ["變壓器"]),
      ("coldplate", ["水冷板", "冷板"]), ("copper", ["線束", "銅纜", "電力連接"]), ("psu", ["電源"])]


def node_for(k: str, l: dict) -> str:
    c = str(l["code"])
    ns = codes_nodes[c]
    if len(ns) == 1:
        return ns[0]
    text = (l.get("customer") or "") + l["what"]
    for n, kws in KW:
        if n in ns and any(w in text for w in kws):
            return n
    mine = [NODE_OVERRIDE.get((k, c)) or NODE_OF[f"{k}:{m['stage_id']}"] for m in S[k]["members"] if str(m["code"]) == c]
    return next((n for n in mine if n in ns), ns[0])


links, seen = [], set()
for k, d in S.items():
    for l in d["links"]:
        c = str(l["code"])
        camp = l["camp"]
        cust = clean(l.get("customer") or "")
        if camp == "brand" and any(w in cust for w in CHAIN_KW):
            camp = "chain"
        if (k, c, camp) == ("B", "3533", "nvidia"):        # 公司沒點名輝達,是查證代理自己的對應 → 不掛輝達
            camp, cust = "undisclosed", "未具名(記憶體模組座;這種模組是輝達新平台用的規格,公司沒點名)"
        sig = (c, camp, (l.get("date") or "")[:7], cust[:6])
        if sig in seen and (k, c, camp) == ("C", "3533", "msft"):
            continue
        seen.add(sig)
        links.append(dict(code=c, camp=camp, customer=cust, grade=l["grade"], what=clean(l["what"]), date=l.get("date", ""), src=l.get("src", ""),
                          flag=l["flag"], node=node_for(k, l), tent=bool(l.get("tent"))))


def L(code: str, camp: str, sub: str = "") -> dict:
    for x in links:
        if x["code"] == code and x["camp"] == camp and sub in (x["customer"] + x["what"]):
            return x
    raise KeyError((code, camp, sub))


def BN(k: str, i: int) -> dict:
    return S[k]["bottlenecks"][i]


def BOM(k: str, i: int) -> dict:
    return S[k]["bom"][i]


# ── 陣營 ───────────────────────────────────────────────────────
def camp(cid, name, short, sub, color, models, status, nxt, tw, grade, ref):
    return dict(id=cid, name=name, short=short, sub=sub, color=color, models=models, status=status, next=nxt, tw_named=tw, grade=grade,
                date=ref.get("date", ""), src=ref.get("src", ""), flag=ref.get("flag", "?"))


camps = [
    camp("nvidia", "輝達", "輝達", "GPU 機櫃", "#5B9A00", "GB300(現役主力)、Vera Rubin(2026 下半年起交付)、Kyber(下一代,延到 2028 年)",
         "黃仁勳 2026-05-23 說 Vera Rubin 晶片已量產;華碩 11/17 宣布第四季放量出貨 Vera Rubin 機櫃;廣達說第三、四季 AI 機櫃櫃數略減、營收靠單價撐",
         "Vera Rubin 2027 年成為主力;800 伏電源換代;Kyber 機櫃",
         "輝達自己公開點名的:台積電、矽品(日月光投控)、京元電子、欣興、景碩,以及 800 伏夥伴名單上的台達電、貿聯-KY。其餘多半是台廠自己說「做輝達平台」,或法人點名",
         "A", L("2330", "nvidia")),
    camp("amd", "超微", "超微", "GPU 機櫃與處理器", "#D0342C", "Helios 機櫃、Venice 處理器",
         "英業達說替超微只做主機板;嘉澤說 Venice 插座滲透率低於 5%、2027 年平均 20%;力成說成為超微 AI 晶片的封裝夥伴(面板級封裝 2027 年才量產)",
         "Helios 機櫃出貨(媒體稱 2026 第四季、緯創為主要供應商,公司沒證實)",
         "英業達、嘉澤、奇鋐、勤誠、力成是公司自己提到超微;緯創是媒體說法", "A", L("3533", "amd")),
    camp("google", "Google", "Google", "自研晶片 TPU", "#2E7DD1", "TPU v8、Axion 伺服器處理器",
         "英業達自己說做 TPU 機種的主機板與托盤;研究機構指聯發科拿到 TPU v8x 設計案(聯發科只說第一顆雲端客製晶片已量產)",
         "法人估 Axion 處理器 2027 年出貨 400 萬顆;雍智科技說 TPU 專案 2027 年放量",
         "沒有台廠直接說出 Google。英業達、雍智科技只說「TPU」;聯發科、創意、台光電、奇鋐都是法人或研究機構點名", "B", L("2454", "google")),
    camp("aws", "亞馬遜", "亞馬遜", "自研晶片 Trainium", "#E08A00", "Trainium 3、4,Graviton 處理器",
         "富世達自己說 Trainium 3 機種滑軌 2026 第二季量產出貨;法人指世芯-KY 的 3 奈米加速器 5 月底起出貨(公司只說北美大客戶)",
         "法人:Trainium 3 的水冷產品第四季陸續出貨;創意 2028 年才可能接 Graviton",
         "自己說出亞馬遜機種的只有富世達。世芯-KY、智邦、奇鋐、川湖、緯穎、金像電、台燿、新盛力、AES-KY 都是法人說的", "A", L("6805", "aws")),
    camp("meta", "Meta", "Meta", "自研加速器與資料中心", "#7B5CD6", "下一代加速器(法人稱代號 Phoebe)、Hyperion 資料中心",
         "沒有一家台廠自己點名 Meta;順達、新盛力是 2025-08 投顧研報列的主要客戶",
         "法人:下一代加速器 2028 年下半年量產",
         "順達、新盛力(投顧研報);智邦(專欄作者);大同、緯穎、廣達、晟銘電都只是傳聞或搜尋摘要", "B", L("3211", "meta")),
    camp("msft", "微軟", "微軟", "自研晶片 Maia、Cobalt", "#00A4A6", "Maia 200、Maia 400,Cobalt 200 處理器",
         "嘉澤自己說微軟客製插座 2027 下半年才開始貢獻;法人估創意的 Cobalt 200 在 2027 年出貨 130 萬顆",
         "法人:Maia 400 在 2028 年下半年量產",
         "嘉澤(公司自己說);創意、AES-KY(法人);鴻海交貨給微軟只看到搜尋摘要", "A", L("3533", "msft")),
    camp("brand", "品牌伺服器廠與新興雲端", "品牌/新興雲端", "美超微、xAI、甲骨文、星際之門等", "#C2578A", "買輝達或超微機櫃的其他買家",
         "華城說部分變壓器訂單來自星際之門計畫;南俊國際說美超微約占伺服器營收二到三成(一般伺服器為主)",
         "法人:xAI 上修 GB300 訂單 1.3 萬櫃",
         "華城、南俊國際、群電、富世達(華為)是公司自己說;川湖(xAI)、緯穎(甲骨文)是法人說", "A", L("1519", "brand")),
    camp("chain", "鏈上的其他廠", "鏈上同業", "客戶是封測廠、材料母公司或晶片廠", "#8D6E63", "日月光、日東紡、博通、英特爾、鴻海、Bloom Energy",
         "日月光公告向萬潤買設備約 10.86 億元;建榮替母公司日東紡代工;南亞與日東紡合作代織",
         "力成與博通的光通訊封裝合資 2026 年底小量生產",
         "萬潤、建榮、南亞、東元有公告或公司說法;弘塑、竑騰、鈦昇、眾達-KY 是媒體敘述", "A", L("6187", "chain")),
    camp("tsmc", "台積電", "台積電", "設備與材料的買家", "#B8860B", "先進製程與 CoWoS 產線、建廠",
         "志聖 2023 年底拿過台積電優良供應商獎;大亞說晶圓大廠建廠用線訂單翻倍(沒具名)",
         "嘉義先進封裝廠的設備採購(媒體說法)",
         "台積電公開表揚過的只有志聖;中砂、均華、辛耘、上詮、亞力、台玻都是法人或媒體說法", "A", L("2467", "tsmc")),
    camp("memory", "記憶體原廠", "記憶體廠", "SK 海力士、三星、美光", "#5D7F99", "HBM4、DDR5",
         "環球晶董事會通過私募可轉債、美光是唯一應募人(還要股東會同意);中砂說在主要記憶體客戶的市占要拉到 30% 以上",
         "韓媒:HBM4 約三分之二給 SK 海力士",
         "點得出名字的只有環球晶對美光;印能科技把 SK 海力士列為潛在客戶", "A", L("6488", "memory")),
    camp("utility", "電力公司與資料中心業主", "電力/業主", "買變壓器、開關設備、機電統包", "#3E8E5A", "變電所、機房機電",
         "華城累積 AI 資料中心變壓器接單約 250 億元(總經理具名);亞力相關訂單 15 億元、已交約 10 億元",
         "德州州長當選人說 2027-01-19 就任後暫停資料中心審批",
         "華城、士電、亞力、中興電、東元是公司自己說,但買方幾乎都沒具名", "A", L("1519", "utility", "250")),
    camp("undisclosed", "沒說客戶是誰", "未具名", "公司只說有出貨或有訂單", "#8A8A8A", "—",
         "最大的一群:公司說有出貨、有訂單,但不說賣給誰",
         "", "這一格的連結只能證明「有生意」,不能證明「賣給哪一家」", "A", L("2330", "undisclosed")),
]

# ── 卡關點 ─────────────────────────────────────────────────────
MAJOR = {("A", 0), ("A", 1), ("A", 4), ("A", 8), ("A", 9), ("A", 10), ("B", 5), ("B", 6), ("C", 0), ("D", 0), ("D", 3), ("D", 4), ("D", 7), ("D", 9)}
bottlenecks = []
for k, d in S.items():
    for i, b in enumerate(d["bottlenecks"]):
        node = NODE_OF[f"{k}:{b['stage_id']}"]
        bottlenecks.append(dict(id=f"{k.lower()}{i + 1}", title=clean(b["title"]), text=clean(b["text"]), who=clean(b.get("who", "")), nodes=[node],
                                grade=b["grade"], src=b.get("src", ""), flag=b["flag"], date=b.get("date", ""), minor=(k, i) not in MAJOR))
bottlenecks.sort(key=lambda b: b["minor"])


def gate(gid, title, status, nxt, cs, ref, minor=False):
    return dict(id=gid, title=title, status=status, next=nxt, camps=cs, grade=ref["grade"], date=ref.get("date", ""), src=ref.get("src", ""), flag=ref["flag"], minor=minor)


gates = [
    gate("g1", "Vera Rubin 機櫃放量", "華碩 11/17 宣布第四季放量出貨;廣達說第四季 AI 機櫃櫃數再略減、營收靠單價撐", "各代工廠 2027 年第一季法說的櫃數;鴻海說 2027 年成為主力", ["nvidia"], L("2357", "nvidia")),
    gate("g2", "Kyber 下一代機櫃", "SemiAnalysis 7/5:因電路板中介層板製造困難,延後超過 12 個月", "2028 年", ["nvidia"], BN("B", 6)),
    gate("g3", "800 伏直流電源換代", "AES-KY 11 月法說:既有 800 伏客戶專案延到 2027 下半年甚至年底;光寶科說客戶沒有通知變更", "光寶科預計 2027 年第一季出貨 800 伏電源櫃", ["nvidia"], BN("D", 7)),
    gate("g4", "自研晶片第二波", "聯發科第二家雲端客戶已開始設計;法人估微軟 Maia 400、Meta 下一代加速器都要到 2028 下半年", "聯發科說第二家客戶 2028 年開始貢獻營收", ["google", "aws", "msft", "meta"], L("2454", "undisclosed", "第二家")),
    gate("g5", "德州暫停資料中心審批", "州長當選人表示就任後暫停所有資料中心審批,直到州議會通過保障居民的法案;華城、中興電都說沒影響", "2027-01-19 就任", ["utility"], BN("D", 5)),
    gate("g6", "低熱膨脹玻纖布新產能", "日東紡滿載、客戶要求增產;台玻說日東紡最快 2027 下半年才有新產能", "日東紡福島新廠 2027 年 7 月出貨", ["chain"], BN("A", 9), minor=True),
]

# ── 一櫃的錢 ───────────────────────────────────────────────────
BOM_PICK = [("B", 0), ("B", 1), ("B", 2), ("B", 3), ("B", 4), ("A", 5), ("B", 5), ("B", 6), ("C", 0), ("C", 1), ("C", 2), ("D", 0), ("D", 1), ("D", 3),
            ("B", 7), ("A", 4), ("B", 10), ("B", 8), ("B", 9), ("C", 3), ("C", 4), ("D", 5)]
bom = [dict(item=clean(BOM(k, i)["item"]), text=clean(BOM(k, i)["text"]), grade=BOM(k, i)["grade"], src=BOM(k, i).get("src", ""), flag=BOM(k, i)["flag"]) for k, i in BOM_PICK]

# ── 慣性 / 痛點 / 限制 ─────────────────────────────────────────
inertia = [
    dict(text="一代比一代貴:摩根士丹利估 GB300 一櫃約 400 萬美元、Vera Rubin 約 780 萬美元;多出來的錢幾乎都在記憶體(約 37 萬 → 200 萬美元)和 GPU(約 250 萬 → 400 萬美元)。", src=BOM("B", 0)["src"]),
    dict(text="擴產都以年計:台積電說蓋新廠要 2–3 年、需求可能強到 2029 或 2030 年;日東紡玻纖布新廠 2027 年 7 月才出貨;變壓器交期兩年半到四年。訂單一旦排進去就很難抽掉。", src=BN("A", 0)["src"]),
    dict(text="雲端大廠自己做晶片:TrendForce 估 2026 年用自研晶片的 AI 伺服器占出貨 27.8%、2030 年近四成,台廠的客戶從一家輝達變成四五家。", src=L("2454", "undisclosed")["src"]),
    dict(text="全面水冷:TrendForce 估水冷在 AI 晶片的滲透率 2025 年約 33%、2026 年 53%、2027 年近 60%;奇鋐說 2027 年底 GPU 與自研晶片全面水冷。", src=BN("C", 0)["src"]),
]
PAINS = [("A", 10, "長廣日本廠月產能 18 台,2027 年中拉到 28 台;新廠 2030 年初才投產;7 月起全線漲價約 20%", "長廣(7795)"),
         ("A", 9, "日東紡擴產並找台廠代織;台廠自己的低熱膨脹布陸續過認證", "富喬(1815)小量出貨;台玻(1802)過認證;建榮(5340)、南亞(1303)替日東紡代織"),
         ("A", 8, "載板廠擴產加漲價;輝達直接出面和載板廠談合作", "欣興(3037)、景碩(3189)被輝達點名;南電(8046)、臻鼎-KY(4958)"),
         ("A", 1, "台積電擴產,並把後段交給封測廠;日月光自己做整套 CoWoS", "台積電(2330)、日月光投控(3711)、京元電子(2449)"),
         ("A", 4, "原廠握定價權;一般記憶體被排擠而漲價", "南亞科(2408)、華邦電(2344)吃到的是排擠缺貨,不是高頻寬記憶體本身"),
         ("C", 0, "奇鋐 2027 年水冷產能再擴;新進者多", "奇鋐(3017)、雙鴻(3324)、健策(3653)、富世達(6805)"),
         ("D", 0, "台廠用「交期比國際大廠短」搶單,並到美國設廠", "華城(1519)、士電(1503)、亞力(1514)"),
         ("B", 5, "往自製零件、水冷整合、機櫃設計走,提高每櫃自己賺的部分", "鴻海(2317)、廣達(2382)、緯創(3231)、英業達(2356)")]
pains = [dict(pain=f"{clean(BN(k, i)['title'])}:{clean(BN(k, i)['text'])}", flag=BN(k, i)["flag"], src=BN(k, i).get("src", ""), fix=fix, who=who) for k, i, fix, who in PAINS]
LIMITS = [("D", 4, "機櫃做得再多,接不上電就開不了機;這是整條鏈上時間最長的一關", "美國各區電網的排隊時間、資料中心延期或取消的新聞"),
          ("D", 3, "電網接不上就自己蓋燃氣電廠,但渦輪也排到 2029–2030 年", "GE Vernova、西門子能源每季法說的在手訂單與剩餘產能"),
          ("D", 5, "政策可以一夕之間讓案子停下來", "2027-01-19 德州新州長就任後的實際做法;已拿到許可的案子有沒有被追溯"),
          ("B", 6, "下一代機櫃的規格還沒做得出來,換代時間會往後推", "輝達每年 3 月技術大會公布的時程;電路板廠的認證進度"),
          ("D", 7, "800 伏是電源廠下一波成長的前提,延後就是營收延後", "台達電、光寶科、AES-KY 每季法說的出貨時點"),
          ("C", 6, "少數幾家買家決定整條鏈的節奏;一家改設計或延後,供應商就同時感受到", "代工廠法說的「櫃數」而不是營收;記憶體缺料何時緩解")]
limits = [dict(limit=f"{clean(BN(k, i)['title'])}:{clean(BN(k, i)['text'])}", src=BN(k, i).get("src", ""), why=why, check=chk) for k, i, why, chk in LIMITS]

# ── 公司自己說 / 別掛錯 / 來源 ─────────────────────────────────
claims: dict = {}
for k, d in S.items():
    for c in d["claims"]:
        code = str(c["code"])
        if code not in codes_nodes:
            continue
        if code not in claims or (c.get("date") or "") > (claims[code].get("date") or ""):
            claims[code] = dict(say=clean(c["say"]), date=c.get("date", ""), flag=c["flag"], src=c.get("src", ""))
excluded = []
for k, d in S.items():
    for x in d["excluded"]:
        if str(x[0]) not in codes_nodes:
            excluded.append([str(x[0]), SL.get(str(x[0]), x[1]), clean(x[2])])
sources, su = [], set()
for k, d in S.items():
    for s in d["sources"]:
        u = s.get("url") if isinstance(s, dict) else None
        if u and u not in su:
            su.add(u)
            sources.append(dict(title=s.get("title", u), url=u, date=s.get("date", "")))
sources.sort(key=lambda s: s["date"], reverse=True)

# ── 重點(數字用算的)────────────────────────────────────────────
n_codes = len(codes_nodes)
linked = {l["code"] for l in links}
gA = [l for l in links if l["grade"] == "A"]
gA_ship = [l for l in gA if not l["tent"]]
takeaways = [
    f"{n_codes} 檔裡 {len(linked)} 檔查到客戶連結,共 {len(links)} 條。公司自己說或客戶端公告的 {len(gA)} 條裡,講到已出貨或已接單的 {len(gA_ship)} 條;這 {len(gA_ship)} 條裡 {sum(1 for l in gA_ship if l['camp'] == 'undisclosed')} 條沒說客戶是誰。",
    "錢怎麼分(摩根士丹利估 Vera Rubin 一櫃約 780 萬美元):GPU 約一半、記憶體約四分之一,這兩塊台灣只有代工、封裝、測試吃得到。電路板約 1.5%、水冷零件不到 1%、電容不到千分之一。組裝廠毛利率 4–6%。",
    "卡最久的幾乎都不在機櫃裡:載板真空壓膜機排到 2031 年、接電四到十年、電力變壓器兩年半到四年、燃氣渦輪 2029–2030 年快賣光。",
    "目前不缺的:備援電池(順達稼動率六到七成)、滑軌(法人說川湖稼動率降到六成,卡的是客戶缺記憶體)、快接頭(新進者湧入)。",
    "輝達自己公開點名的台廠只有台積電、矽品、京元電子、欣興、景碩,加上 800 伏夥伴名單的台達電、貿聯-KY。「公司說支援某平台」不等於「已供貨給那家客戶」。",
    "名字常被掛錯的:力成 2026 年暫緩高頻寬記憶體新案;凱美的 AI 營收來自電阻不是電容;晶技、希華的 AI 生意在光模組不在伺服器托盤;華新、華榮查不到資料中心訂單。",
]

# ── 手寫考題 ───────────────────────────────────────────────────
def Q(q, options, answer, why, src=""):
    return dict(q=q, options=options, answer=answer, why=why, src=src)


quiz = [
    Q("摩根士丹利估一座輝達 Vera Rubin 機櫃大約多少錢?", ["約 150 萬美元", "約 400 萬美元", "約 780 萬美元", "約 2,000 萬美元"], 2,
      "約 780 萬美元;上一代 GB300 約 400 萬美元。伯恩斯坦估得更高(約 910 萬美元),差額幾乎都在記憶體。", BOM("B", 0)["src"]),
    Q("一座 Vera Rubin 機櫃裡,哪一項占的錢最多?", ["記憶體", "GPU", "電源", "水冷"], 1,
      "72 顆 GPU 約 400 萬美元,約占整櫃一半;記憶體約 200 萬美元排第二。", BOM("B", 2)["src"]),
    Q("從 GB300 到 Vera Rubin,哪一項的金額增加最多倍?", ["GPU(約 250 萬 → 400 萬美元)", "記憶體(約 37 萬 → 200 萬美元)", "電路板(約 3.5 萬 → 11.7 萬美元)", "水冷零件(約 5 萬 → 5.6 萬美元)"], 1,
      "記憶體增加約 435%,占整櫃從 9% 跳到 26%。電路板增加 233%,GPU 增加 57%,水冷零件只增加一成多。", BOM("B", 4)["src"]),
    Q("水冷零件(冷板、分歧管、快接頭)大約占一座機櫃的多少錢?", ["約 1%", "約 10%", "約 25%", "約 40%"], 0,
      "摩根士丹利估 GB300 一櫃的水冷零件約 49,860 美元,整櫃約 400 萬美元,除起來約 1.2%(這個比例是自己除的,不是機構數字)。", BOM("C", 0)["src"]),
    Q("整櫃組裝廠(鴻海、緯創、英業達)2026 年第三季的毛利率大約落在哪裡?", ["4% 到 6%", "15% 到 20%", "30% 到 35%", "50% 以上"], 0,
      "鴻海 6.02%、緯創 5.9%、英業達 4.17%。最貴的 GPU 和記憶體只是過手,代工廠賺的是組裝與自製零件。", BN("B", 5)["src"]),
    Q("下面哪一樣東西的交期排得最久?", ["ABF 載板用的真空壓膜機", "伺服器滑軌", "備援電池模組", "水冷快接頭"], 0,
      "高盛說 ABF 真空壓膜機交期已排到 2031 年。另外三樣目前都不缺貨。", BN("A", 10)["src"]),
    Q("美國大型電力變壓器的平均交期大約多久(伍德麥肯茲 2025 年第二季調查)?", ["約 12 週", "約 44 週", "約 128 週", "約 400 週"], 2,
      "約 128 週,大概兩年半;電廠用的升壓變壓器 144 週。44 週是開關設備的平均交期。", BN("D", 0)["src"]),
    Q("下面哪一站目前「不缺貨、反而是大家在搶市占」?", ["CoWoS 先進封裝", "低熱膨脹玻纖布", "備援電池模組", "電力變壓器"], 2,
      "順達稼動率只有六到七成還在擴產,花旗說台廠市占各不到一成、松下仍主導。這一站是搶市占,不是卡產能。", BN("D", 9)["src"]),
    Q("台灣有沒有公司在量產高頻寬記憶體(HBM)?", ["有,南亞科是主要供應商", "有,力成 2026 年大量出貨", "沒有,台廠吃到的是一般記憶體被排擠而缺貨漲價", "有,華邦電的替代產品已經量產"], 2,
      "高頻寬記憶體由 SK 海力士、三星、美光三家寡占。南亞科不做主流產品;力成 2026 年暫緩新案;華邦電的替代產品要 2027 年下半年才量產。", BN("A", 5)["src"]),
    Q("輝達自己公開點名合作「載板」的台廠是哪兩家?", ["南電與臻鼎-KY", "欣興與景碩", "南電與景碩", "欣興與南電"], 1,
      "輝達 2026 年 10 月宣布與揖斐電、欣興合作,11/18 法說再宣布景碩與三星電機。南電只有公司自己說受惠 AI 需求。", L("3189", "nvidia", "三星電機")["src"]),
    Q("一家公司說「我們的產品可支援輝達 GB300 平台」,代表什麼?", ["已經直接賣給輝達", "產品規格對得上,但買的人是誰、出了多少還要另外查", "已經拿到輝達的長期合約", "是輝達的獨家供應商"], 1,
      "「支援平台」不等於「已供貨給那家客戶」。例如康舒說電源系統可支援 GB300,但實際客戶是雲端業者,不是輝達。", L("6282", "nvidia")["src"]),
    Q("AES-KY 在 2026 年 11 月法說怎麼說 800 伏電源的時程?", ["已經大量出貨", "既有客戶專案延到 2027 年下半年甚至年底", "客戶全部取消", "2026 年底前量產"], 1,
      "公司說產品已送樣,但因整個生態系的技術問題,既有客戶專案確認延後。台達電、光寶科的說法比較樂觀,兩邊有落差。", BN("D", 7)["src"]),
    Q("Google 主管說,很多市場的資料中心要接上電網得等多久?", ["三到六個月", "一年左右", "四到十年", "二十年以上"], 2,
      "很多電力公司說要四、五年,有時十年;有一家說光是研究就要 12 年。這是整條鏈上時間最長的一關,而且這一站沒有台廠。", BN("D", 4)["src"]),
    Q("輝達下一代 Kyber 機櫃延後到 2028 年,SemiAnalysis 說卡在哪裡?", ["GPU 設計出錯", "電路板(把托盤直插在一起的那塊大板)做不出來", "水冷板漏液", "滑軌專利訴訟"], 1,
      "卡在電路板中介層板的製造,延後超過 12 個月。", BN("B", 6)["src"]),
    Q("凱美(2375)的 AI 資料中心營收,主要來自哪一種產品?", ["鋁電解電容", "電阻", "石英振盪器", "電源供應器"], 1,
      "來自合金電流檢測電阻,不是它名字常被掛上的鋁電解電容。電容的前三大應用是智慧電網、不斷電系統、電競。", L("2375", "undisclosed")["src"]),
    Q("電網接不上時,資料中心會在現場用燃料電池自己發電。下面哪一組台廠供應 Bloom Energy 的燃料電池系統?",
      ["華城、士電、亞力", "宏致、高力、康舒", "奇鋐、雙鴻、健策", "順達、新盛力、AES-KY"], 1,
      "宏致做電纜、高力做高溫反應模組與熱交換器、康舒做逆變器。華城那一組是變壓器與配電盤,奇鋐那一組是水冷,順達那一組是備援電池。", L("6282", "chain")["src"]),
]

tree = dict(
    title="AI 伺服器機櫃", updated="2026-12-10",
    question="一座 AI 機櫃拆開來:錢流到哪幾站、哪一站卡最久、台廠各站在哪裡?",
    thesis="一座輝達 Vera Rubin 機櫃約 780 萬美元(摩根士丹利估),一半是 GPU、四分之一是記憶體,這兩塊台灣只有代工、封裝和測試吃得到。台廠分到的是剩下四分之一裡的載板、電路板、水冷、電源和組裝:單項金額小,但站數多。卡最久的幾乎都不在機櫃裡:載板壓膜機排到 2031 年、變壓器兩年半到四年、接電四到十年。這棵樹每一條供貨線都標了是誰說的(公司自己、法人、媒體),以及有沒有實際開頁看過。",
    trunk=trunk, branches=branches, inertia=inertia, pains=pains, limits=limits, claims=claims, excluded=excluded, quiz=quiz, sources=sources,
    map=dict(status={"A": "有出貨", "B": "開發中", "C": "只在名單"}, unit="一座 AI 機櫃", topic="AI 伺服器", camps=camps, gates=gates, rows=rows, bottlenecks=bottlenecks, links=links, bom=bom, takeaways=takeaways),
)

import industry_tree as IT
import tree_map as TM
bad = IT.validate(tree) + TM.validate_map(tree)
print("驗證:", bad or "全過")
print("成員", n_codes, "| 樹幹", [(s["stage"], len(s["members"])) for s in trunk], "| 枝葉", [(s["stage"], len(s["members"])) for s in branches])
print("連結", len(links), "| 陣營", {c["id"]: sum(1 for l in links if l["camp"] == c["id"]) for c in camps}, "| 卡關", len(bottlenecks), "主要", sum(1 for b in bottlenecks if not b["minor"]), "| 錢", len(bom), "| 自述", len(claims), "| 來源", len(sources), "| 考題", len(quiz))
print("重點:")
for t in takeaways:
    print("  -", t)
left = [(m.start(), tree_s[m.start() - 20:m.start() + 30]) for tree_s in [json.dumps(tree, ensure_ascii=False)] for m in re.finditer("清單|線索|learninvest|我的|我打開|我自己|人工智慧", tree_s)]
print("殘留字眼", len(left))
for _, s in left[:60]:
    print("   ", s.replace("\n", " "))
if "--write" in sys.argv and not bad:
    out = "data/industry_trees/ai_rack.json"
    tmp = out + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(tree, f, ensure_ascii=False, indent=1)
    os.replace(tmp, out)
    print("已寫入", out, os.path.getsize(out), "bytes")
