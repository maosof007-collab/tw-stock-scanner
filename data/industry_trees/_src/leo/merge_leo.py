# -*- coding: utf-8 -*-
"""把三份查證結果(slice_A 太空段、slice_B 電路板與零件、slice_C 地面設備與營運商)合併成 data/industry_trees/leo.json。

用法(在專案根目錄):
    python -X utf8 data/industry_trees/_src/leo/merge_leo.py            # 只印結果、不寫檔
    python -X utf8 data/industry_trees/_src/leo/merge_leo.py --write    # 驗證全過才寫檔

樹檔不要手改。要補一家公司或一條連結:改 slice_*.json(或新增 slice_D.json 並把 "ABC" 改成 "ABCD"),再跑一次。
"""
import json
import os
import re
import sys

import pandas as pd

sys.path.insert(0, os.getcwd())
HERE = os.path.dirname(os.path.abspath(__file__))
SL = pd.read_csv("data/stock_list.csv", dtype=str).set_index("code")["name"]
S = {k: json.load(open(os.path.join(HERE, f"slice_{k}.json"), encoding="utf-8")) for k in "ABC"}
STG = {f"{k}:{s['id']}": s for k, d in S.items() for s in d["stages"]}

# ── 節點(神經圖一格)= (列, id, 名稱, 一句話, 來源站) ─────────────────────────
ROWS = ["衛星上的射頻", "衛星上的雷射與其他零件", "電路板與板材", "屋頂上的接收器", "地面站與特殊終端", "發射與營運商(沒有台廠)"]
NODES = [
    (0, "rf_chip", "射頻晶片代工", "砷化鎵、氮化鎵的功率放大器", "A:rf_chip"),
    (0, "rf_comp", "微波元件與射頻模組", "波導管、濾波器、模組封裝", "A:rf_comp"),
    (1, "oisl", "星間雷射元件", "衛星之間用雷射傳資料", "A:oisl"),
    (1, "sat_parts", "衛星其他零件", "線束、線材、反應輪", "A:sat_parts"),
    (2, "pcb", "衛星電路板", "天上的板與接收器的板", "B:pcb"),
    (2, "ccl", "銅箔基板", "電路板的原料板", "B:ccl"),
    (3, "ut", "接收器整機", "用戶終端代工與收發機", "C:ut"),
    (3, "ant", "天線模組", "陣列天線", "C:ant"),
    (3, "mech", "機構件", "外殼、支架、沖壓件", "B:mech"),
    (3, "cable", "線材連接器", "電源線、網路線、線束", "B:cable"),
    (4, "gs", "地面站設備", "交換器、主機板、收發機", "C:gs"),
    (4, "special", "特殊終端", "海事、政府專案", "C:special"),
    (5, "launch", "火箭發射", "獵鷹 9 號與星艦", "A:launch"),
    (5, "ops", "營運商與頻率", "誰在發衛星、誰核准", "C:ops"),
]
NODE_OF = {n[4]: n[1] for n in NODES}

# ── 樹幹與枝葉 = (key, 種類, 段名, [節點]);在做什麼/全球玩家/說明直接取查證檔 ─────────
STAGES = [
    ("t1", "trunk", "射頻晶片代工(功率放大器)", ["rf_chip"]),
    ("t2", "trunk", "微波元件與射頻模組", ["rf_comp"]),
    ("t3", "trunk", "星間雷射鏈路元件", ["oisl"]),
    ("t4", "trunk", "衛星本體其他零件", ["sat_parts"]),
    ("t5", "trunk", "衛星電路板", ["pcb"]),
    ("t6", "trunk", "銅箔基板", ["ccl"]),
    ("t7", "trunk", "接收器整機與天線", ["ut", "ant"]),
    ("t8", "trunk", "接收器機構件", ["mech"]),
    ("t9", "trunk", "線材與連接器", ["cable"]),
    ("t10", "trunk", "地面站與特殊終端", ["gs", "special"]),
    ("b1", "branch", "火箭發射", ["launch"]),
    ("b2", "branch", "衛星營運商", ["ops"]),
]
# 查證時順手列進來、但只有名字沒有出貨說法的,不放進樹,改列「別掛錯」
DROP_MEMBER = {("A", "4971"): "只查到公司說低軌衛星對晶片的雜訊與耐受度要求高、自家磊晶片是上游材料,沒有出貨或客戶的說法。",
               ("A", "6588"): "只有一篇報導寫公司要深耕衛星通訊濾光片,文章沒標明是公司原話,也沒有出貨或客戶。",
               ("B", "6274"): "查不到公司自己談低軌衛星的任何說法;只在一篇報導裡和台光電並列一句。",
               ("C", "6285", "gs"): ""}          # 啟碁的地面站天線只有法人在說,公司沒確認 → 只留接收器那一格
RANK = {"A": 0, "B": 1, "C": 2}
# 使用者 2026-12-04 因營收有疑慮把台揚移出「低軌衛星」族群;樹上留著當對照,但每一格都先講警語
WARN = {"2314": "注意:2026 年第三季淨值轉負,會計師出具繼續經營有重大不確定性的意見;已不在族群名單。"}


def clean(t: str) -> str:
    t = (t or "").replace("人工智慧", "AI")
    for x, y in (("這是我自己乘出來的", "這是照這兩個數字乘出來的"), ("這個百分比是我照它的數字除出來的", "這個百分比是照它的數字除出來的"), ("這是我的觀察", "這是查證時的觀察"),
                 ("這是我的推算", "這是推算"), ("我放了兩筆", "分成兩筆"), ("(線索名單以外,順手查到)", ""), ("線索名單以外", "原本名單以外"), ("整理者自己相除的粗估", "照這兩個數字相除的粗估"),
                 ("我打開的", "實際開頁的"), ("換算是整理者算的", "換算是自己算的"), ("(線索名單之外、查證時補進來的)", ""), ("只能當線索", "只能當參考"), ("這句是本表的推論", "這句是推論"), ("這個換算是本表自己算的", "這個換算是自己算的"), ("我自己", "自己"), ("線索給的", "原本名單給的")):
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
        node = NODE_OF[f"{k}:{m['stage_id']}"]
        mem[(c, node)] = dict(code=c, node=node, role=WARN.get(c, "") + clean(m["role"]), flag=m["flag"], lv=m["status"], share=clean(m.get("share", "")), src=m.get("src", ""), sl=k)
        order.append((c, node))
codes_nodes: dict = {}
for c, n in order:
    codes_nodes.setdefault(c, []).append(n)
missing = [c for c in codes_nodes if c not in SL.index]
assert not missing, missing

trunk, branches = [], []
for key, kind, stage, nodes in STAGES:
    st = [next(s for kk, s in STG.items() if kk.split(":")[1] == n) for n in nodes]
    ms: dict = {}
    for n in nodes:
        for c, nn in order:
            if nn != n:
                continue
            r = mem[(c, n)]
            if c in ms:
                ms[c][2] += ";" + r["role"]
                ms[c][4] = min(ms[c][4], r["lv"], key=RANK.get)
            else:
                ms[c] = [c, SL[c], r["role"], r["flag"], r["lv"], r["share"]]
    seg = dict(stage=stage, what=clean(" ".join(s["what"] for s in st)))
    seg["global"] = clean(";".join(s["global"] for s in st))
    seg["note" if kind == "trunk" else "push"] = clean(" ".join(s["note"] for s in st))
    seg["members"] = list(ms.values())
    (trunk if kind == "trunk" else branches).append(seg)

rows = [dict(name=r, nodes=[]) for r in ROWS]
for ri, nid, name, sub, _ in NODES:
    rows[ri]["nodes"].append(dict(id=nid, name=name, sub=sub, members=[c for c, n in order if n == nid]))

# ── 連結 ───────────────────────────────────────────────────────
links = []
for k, d in S.items():
    for l in d["links"]:
        c = str(l["code"])
        if c not in codes_nodes:
            continue
        ns = codes_nodes[c]
        mine = [NODE_OF[f"{k}:{m['stage_id']}"] for m in d["members"] if str(m["code"]) == c]
        node = ns[0] if len(ns) == 1 else next((n for n in mine if n in ns), ns[0])
        links.append(dict(code=c, camp=l["camp"], customer=clean(l.get("customer") or ""), grade=l["grade"], what=clean(l["what"]), date=l.get("date", ""),
                          src=l.get("src", ""), flag=l["flag"], node=node, tent=bool(l.get("tent"))))


def L(code: str, camp: str, sub: str = "") -> dict:
    for x in links:
        if x["code"] == code and x["camp"] == camp and sub in (x["customer"] + x["what"]):
            return x
    raise KeyError((code, camp, sub))


def BN(k: str, i: int) -> dict:
    return S[k]["bottlenecks"][i]


def BOM(k: str, i: int) -> dict:
    return S[k]["bom"][i]


def OP(camp_id: str, sub: str = "") -> dict:
    return next(o for o in S["C"]["operators"] if o["camp"] == camp_id and sub in o["name"])


def M(code: str) -> dict:
    return next(v for (c, _), v in mem.items() if c == code)


# ── 陣營(營運商現況取自查證檔)───────────────────────────────────────
def camp(cid, short, sub, color, op=None, name="", models="", status="", nxt="", tw=""):
    o = op or {}
    return dict(id=cid, name=name or clean(o["name"]), short=short, sub=sub, color=color, models=models or clean(o["models"]), status=status or clean(o["status"]),
                next=nxt or clean(o["next"]), tw_named=tw or clean(o["tw_named"]), grade=o.get("grade", "A"), date=o.get("date", ""), src=o.get("src", ""), flag=o.get("flag", "✓"))


camps = [
    camp("spacex", "SpaceX", "星鏈,一家獨大", "#2E7DD1", OP("spacex"), name="SpaceX 星鏈"),
    camp("amazon", "亞馬遜", "Amazon Leo(原名 Kuiper)", "#E08A00", OP("amazon"), name="亞馬遜 Leo"),
    camp("oneweb", "OneWeb", "歐洲,賣給電信商與企業", "#7B5CD6", OP("oneweb"), name="OneWeb"),
    camp("telesat", "Telesat", "加拿大,還沒開始發射", "#00A4A6", OP("telesat"), name="Telesat"),
    camp("ast", "AST", "手機直接連衛星", "#C2578A", OP("ast"), name="AST SpaceMobile"),
    camp("defense", "美國國防", "太空發展署的軍用星座", "#5D7F99", OP("defense"), name="美國國防星座"),
    camp("tasa", "台灣政府", "國家太空中心與政府專案", "#3E8E5A", OP("tasa", "國家太空中心"), name="台灣太空中心"),
    camp("chain", "鏈上同業", "客戶是另一家零件廠或代工廠", "#8D6E63", name="鏈上的其他廠", models="電路板廠、零件廠、別的衛星業者",
         status="這一格不是營運商,是「賣給鏈上另一家廠」的連結:例如銅箔基板賣給電路板廠、網路線交給一階供應商再轉給客戶。", nxt="—",
         tw="萬泰科自己說網路線是二階供應;金寶說下半年參與台亞衛星與韓國企業的專案;其餘是媒體或法人敘述"),
    camp("undisclosed", "未具名", "公司只說有出貨或有訂單", "#8A8A8A", name="沒說客戶是誰", models="—",
         status="多數台廠以保密協議為由不點名客戶,只說「美系低軌衛星客戶」「北美兩大客戶」。", nxt="—", tw="這一格的連結只能證明「有生意」,不能證明「賣給哪一家」"),
]

# ── 卡關點 ─────────────────────────────────────────────────────
MAJOR = {("A", 0), ("A", 4), ("A", 5), ("A", 7), ("B", 0), ("B", 3), ("B", 4), ("C", 0), ("C", 1), ("C", 2), ("C", 3), ("C", 5)}
bottlenecks = []
for k, d in S.items():
    for i, b in enumerate(d["bottlenecks"]):
        bottlenecks.append(dict(id=f"{k.lower()}{i + 1}", title=clean(b["title"]), text=clean(b["text"]), who=clean(b.get("who", "")), nodes=[NODE_OF[f"{k}:{b['stage_id']}"]],
                                grade=b["grade"], src=b.get("src", ""), flag=b["flag"], date=b.get("date", ""), minor=(k, i) not in MAJOR))
bottlenecks.sort(key=lambda b: b["minor"])


def gate(gid, title, status, nxt, cs, ref, minor=False):
    return dict(id=gid, title=title, status=status, next=nxt, camps=cs, grade=ref["grade"], date=ref.get("date", ""), src=ref.get("src", ""), flag=ref["flag"], minor=minor)


gates = [
    gate("g1", "星艦把第三代衛星送上去", "9/28 第 14 次試飛第一次入軌、放出 26 顆;11/14 第 15 次再放 26 顆。在軌 52 顆,還沒有一顆正式服務(麥道威爾 12/8 統計)",
         "一次載到 60 顆、發射頻率拉高;研究機構 ABI 的樂觀情境是 2027 年一週一次", ["spacex"], BN("C", 1)),
    gate("g2", "亞馬遜補到執照的一半", "累計發射 474 顆、運作 383 顆,執照是 3,232 顆。主管機關 6/5 豁免年中期限,但之後才部署的衛星暫時失去頻率優先順位",
         "2027-10-30 或 2028-03-30 前補到一半;2029-07-30 全部到位", ["amazon"], BN("C", 2)),
    gate("g3", "Telesat 開始發射", "到 2026 年底一顆正式衛星都還沒發射;執行長 10/29 說兩顆先導衛星延到 2027 年 6 月前後", "2027 年 6 月前後先導衛星發射;2028 年第二季底全球服務", ["telesat"], OP("telesat")),
    gate("g4", "美國國防星座第 1 批發完", "154 顆只有 63 顆在軌(署長 9/15 的說法);雷射通訊終端與紅外線感測晶片的產量和品質是瓶頸", "目標 2027 年春末發完", ["defense"], BN("C", 8)),
    gate("g5", "台灣第一顆自主低軌通訊衛星", "1A 原訂 2026 年,招標文件改成 2027 年,通訊酬載向美國廠商外購;1B 已從 2028 年寫成 2030 年", "2027 年 1A 發射", ["tasa"], BN("C", 10)),
    gate("g6", "接收器第四代換第五代", "萬泰科 11/26 法說:客戶倉庫庫存偏高,原先預期 2027 年第一季訂單翻倍的情況可能不會發生", "萬泰科、乙盛-KY、信錦 2027 年第一季的營收", ["spacex"], BN("B", 9), minor=True),
    gate("g7", "太空資料中心", "美國主管機關 11/25 核准 SpaceX 最多 100 萬顆的星座;沒有任何台廠說拿到訂單", "核准條件:2033-11 前發射第一顆、2035-11 前一成", ["spacex"], BN("A", 9), minor=True),
]

# ── 錢 ─────────────────────────────────────────────────────────
BOM_PICK = [("C", 0), ("A", 0), ("A", 1), ("A", 2), ("A", 3), ("B", 6), ("B", 7), ("A", 4), ("C", 2), ("C", 3), ("C", 4),
            ("B", 0), ("C", 1), ("B", 3), ("B", 4), ("B", 5), ("C", 5)]
bom = [dict(item=clean(BOM(k, i)["item"]), text=clean(BOM(k, i)["text"]), grade=BOM(k, i)["grade"], src=BOM(k, i).get("src", ""), flag=BOM(k, i)["flag"]) for k, i in BOM_PICK]

# ── 慣性 / 痛點 / 限制 ─────────────────────────────────────────
inertia = [
    dict(text="最大的客戶什麼都想自己做:SpaceX 的德州廠從塑膠粒、鋁料做到整套接收器,還把電路板、晶片封裝、雷射終端往廠內收。台廠拿到的是它做不完或不想做的那一段。", src=BN("C", 3).get("src", "")),
    dict(text="客戶不點名、也不下長單:多數台廠以保密協議為由只說「美系客戶」;昇達科說客戶每 4 到 6 週下一次單,衛星一換代,營收就空一兩季。", src=BN("A", 0).get("src", "")),
    dict(text="產地要在中國以外,有的連台灣都不行:燿華、聯茂、萬泰科拿單靠的都是泰國廠,泰國廠的認證與爬坡速度就是出貨速度。", src=BN("B", 3).get("src", "")),
    dict(text="換代就空窗:衛星從第二代換第三代、接收器從第四代換第五代,過渡期客戶先消化庫存,零件廠的訂單往後遞延。", src=BN("B", 9).get("src", "")),
]
PAINS = [("B", 0, "華通 2026、2027 年各花超過 200 億元擴產,新產能 2026 年第四季到 2027 年第二季陸續開出", "華通(2313)、燿華(2367)"),
         ("A", 7, "泰國廠 2027 年第二到第三季小量出貨,2028 年才有明顯貢獻", "萊德光電-KY(7717)"),
         ("B", 1, "華通說第二季起逐步緩解;燿華已向客戶調價", "台光電(2383);聯茂(6213)還在認證"),
         ("A", 1, "高雄橋頭新廠 2028 年完工;昇達科第四季起在台灣、越南、美國擴廠", "昇達科(3491)"),
         ("C", 6, "MACOM 的衛星通訊產能 2027 會計年度才放大;新產能認證要 12 到 24 個月", "穩懋(3105)有氮化鎵代工,但公司沒說接到這類訂單")]
pains = [dict(pain=f"{clean(BN(k, i)['title'])}:{clean(BN(k, i)['text'])}", flag=BN(k, i)["flag"], src=BN(k, i).get("src", ""), fix=fix, who=who) for k, i, fix, who in PAINS]
LIMITS = [("C", 1, "第三代衛星才是零件用量翻倍的那一代;星艦發不上去,整條鏈的放量時間都往後", "星艦每次放幾顆、多久飛一次;第三代衛星什麼時候開始服務"),
          ("C", 0, "SpaceX 以外的營運商都在排隊等火箭,它們的台廠訂單跟著發射進度走", "亞馬遜每個月發射幾顆;Telesat 2027 年 6 月的先導衛星"),
          ("C", 2, "頻率和落地許可是主管機關說了算,沒趕上期限會失去頻率優先權", "美國聯邦通訊委員會的命令;亞馬遜、星鏈在台灣落地的進度"),
          ("C", 3, "客戶把一段收回去自己做,那一段的台廠訂單就沒了", "德州巴斯特羅普廠的擴建與封裝廠投產消息"),
          ("C", 5, "接收器越賣越便宜、每戶月收入在掉;目前查不到任何供應商說被砍價,但壓力在那裡", "星鏈每戶每月平均收入;機構件、線材廠的毛利率"),
          ("C", 7, "軌道越來越擠,閃避次數倍增,主管機關對新星座的核准條件會越來越嚴", "碰撞閃避次數、衛星降軌與新星座的核准條件")]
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
excluded = [[c[1], SL.get(c[1], ""), why] for c, why in DROP_MEMBER.items() if why]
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
            sources.append(dict(title=clean(s.get("title", u)), url=u, date=s.get("date", "")))
sources.sort(key=lambda s: s["date"], reverse=True)

# ── 重點(數字用算的)────────────────────────────────────────────
n_codes = len(codes_nodes)
linked = {l["code"] for l in links}
gA = [l for l in links if l["grade"] == "A"]
gA_ship = [l for l in gA if not l["tent"]]
sx_self = sorted({l["code"] for l in gA_ship if l["camp"] == "spacex"})
takeaways = [
    f"{n_codes} 檔裡 {len(linked)} 檔查到客戶連結,共 {len(links)} 條。公司自己說的 {len(gA)} 條裡,講到已出貨或已接單的 {len(gA_ship)} 條;這 {len(gA_ship)} 條裡 {sum(1 for l in gA_ship if l['camp'] == 'undisclosed')} 條沒說客戶是誰。",
    "這條鏈其實是一家客戶的鏈:星鏈在軌 11,171 顆、用戶 1,360 萬;亞馬遜累計才發射 474 顆、OneWeb 692 顆。研究機構 ABI 估星鏈占衛星寬頻用戶 2026 年底超過 91%。",
    f"SpaceX 官方沒有點名過任何台廠。公司自己說供貨給 SpaceX 的只有 {len(sx_self)} 家:{'、'.join(SL[c] for c in sx_self)};其餘掛在 SpaceX 底下的都是法人或記者的說法。",
    "真正靠衛星吃飯的台廠不多:昇達科衛星占營收 77%(2026 上半年)、萊德光電-KY 57%(第三季)、華通 22%(第三季)、燿華約 20%(上半年)。其餘有數字的多在一成上下或更低。",
    "下一波放量綁在第三代星鏈衛星,而它只能靠星艦發射:星艦到 9/28 才第一次把衛星送進軌道,兩次各放 26 顆(一次目標 60 顆),在軌 52 顆還沒開始服務。",
    "最大的風險是客戶自己做:SpaceX 德州廠一年做四、五百萬台接收器,並把電路板、晶片封裝往廠內收;雷射終端它本來就自己做,台廠只做到裡面的元件。",
    "太空資料中心還在很遠的地方:美國主管機關 11/25 核准 SpaceX 的新星座,但第一顆的期限是 2033 年 11 月;沒有任何台廠說拿到訂單。",
    "名字常被掛錯的:波若威、聯亞、華星光、光環查不到衛星雷射產品;中磊、正文、建漢、明泰查不到 2026 年的低軌出貨;統新法說沒提衛星;台揚以高軌為主,第三季淨值轉負。",
]


# ── 手寫考題 ───────────────────────────────────────────────────
def Q(q, options, answer, why, src=""):
    return dict(q=q, options=options, answer=answer, why=why, src=src)


quiz = [
    Q("到 2026 年 12 月初,星鏈還在軌道上的衛星大約有幾顆?", ["約 1,100 顆", "約 4,400 顆", "約 11,000 顆", "約 42,000 顆"], 2,
      "天文學家麥道威爾 12/8 統計:累計發射 13,122 顆、在軌 11,171 顆、就定位服務 9,278 顆。同一天亞馬遜累計 474 顆、OneWeb 692 顆。", OP("spacex").get("src", "")),
    Q("下面哪一家台廠,衛星占營收的比重最高?", ["華通", "昇達科", "啟碁", "台光電"], 1,
      "昇達科 2026 上半年低軌衛星占營收 77%(公司法說)。華通第三季約 22%;啟碁公司沒揭露,法人估 15% 到 20%;台光電換算只有 4% 到 12%。", M("3491")["src"]),
    Q("萊德光電-KY 在衛星雷射通訊裡做的是哪一段?", ["整顆衛星", "整組雷射通訊終端", "終端裡光放大器用的被動元件", "發射衛星的火箭"], 2,
      "它做合束器、隔離器、耦合器這些光纖被動元件,公司明說不做衛星、雷射或整套終端。最大的終端買家 SpaceX 是自己做終端。", M("7717")["src"]),
    Q("星鏈現役衛星一顆大約裝幾個雷射通訊終端?", ["1 個", "3 到 4 個", "20 個", "100 個"], 1,
      "3 到 4 個(Space Ambition 的整理,萊德光電-KY 執行長 12/1 受訪也這樣說)。第三代「6 組」的說法沒有看到 SpaceX 官方規格。", STG["A:oisl"].get("src", "")),
    Q("第三代星鏈衛星(V3)為什麼遲遲放不了量?", ["衛星做不出來", "只能靠星艦發射,而星艦到 2026 年 9 月才第一次入軌", "美國政府不准發射", "台廠零件缺貨"], 1,
      "V3 一顆約 2 噸,獵鷹 9 號載不了。星艦 9/28 第 14 次試飛才第一次把 26 顆送進軌道,11/14 再放 26 顆,一次目標是 60 顆。", BN("C", 1).get("src", "")),
    Q("SpaceX 官方公開點名過哪些台灣供應商?", ["華通與昇達科", "啟碁與台光電", "萬泰科與宣德", "沒有查到任何一家"], 3,
      "沒有查到 SpaceX 官方點名任何台廠。名字都來自另一邊:台廠自己說(例如友訊、萬泰科),或法人、記者的說法。", OP("spacex").get("src", "")),
    Q("萬泰科在星鏈接收器的線材裡是什麼位置(公司 11/26 法說)?", ["電源線一階、市占八成以上;網路線二階、約三成", "電源線與網路線都是獨家", "只做網路線", "還在送樣"], 0,
      "電源線直接交貨、市占八成以上;網路線要交給別家再轉給客戶,市占約三成,目標 2027 年第二季改成直接供貨。", L("6190", "spacex")["src"]),
    Q("燿華、聯茂、萬泰科的衛星訂單,為什麼都由泰國廠出貨?", ["泰國工資最低", "客戶要求產地不能在中國(有的連台灣也不行)", "泰國離發射場近", "泰國政府補貼"], 1,
      "低軌衛星被當成美國國防航太的供應鏈,客戶要求產地在中國以外。泰國廠的認證與爬坡速度,就是這幾家的出貨速度。", BN("B", 3).get("src", "")),
    Q("亞馬遜的低軌星座執照是 3,232 顆,到 2026 年 12 月初累計發射了多少?", ["約 470 顆", "約 1,600 顆", "約 3,000 顆", "已全部到位"], 0,
      "麥道威爾 12/8 統計累計 474 顆、運作 383 顆。它沒趕上年中發射一半的期限,主管機關放寬,但之後部署的衛星暫時失去頻率優先順位。", OP("amazon").get("src", "")),
    Q("美國主管機關 11/25 核准 SpaceX 的太空資料中心星座,要求第一顆衛星最晚什麼時候發射?", ["2027 年", "2029 年", "2033 年 11 月", "沒有期限"], 2,
      "2033 年 11 月前第一顆、2035 年 11 月前一成、2040 年 11 月前全部。這是很遠的事,目前沒有任何台廠說拿到訂單。", BN("A", 9).get("src", "")),
    Q("高盛拜訪華通後說,華通連兩年各花超過 200 億元擴產,到 2027 年能滿足客戶多少需求?", ["約三成", "約六到七成", "剛好全部", "會過剩"], 1,
      "仍只能滿足六到七成(這個缺口同時包含光通訊模組用板與衛星板)。新產能 2026 年第四季到 2027 年第二季陸續開出。", BN("B", 0).get("src", "")),
    Q("昇達科 2026 年第二、三季營收偏弱,公司說的原因是什麼?", ["客戶衛星換代", "工廠失火", "被客戶換掉", "匯率"], 0,
      "董事長在 8/6 法說說是客戶衛星改代。客戶不下長單,每 4 到 6 週下一次,所以一換代營收就空一兩季。", BN("A", 0).get("src", "")),
    Q("星鏈每戶每月平均收入,從 2023 年到 2026 年第一季怎麼變?", ["99 美元 → 66 美元", "66 美元 → 99 美元", "一直維持 120 美元", "50 美元 → 150 美元"], 0,
      "用戶衝到一千多萬,但每戶收入一路掉:2023 年 99 美元、2025 年第一季 86 美元、2026 年第一季 66 美元。接收器也一路降價。", BN("C", 5).get("src", "")),
    Q("下面哪一家,查得到公司自己說有衛星雷射通訊產品?", ["波若威", "聯亞", "萊德光電-KY", "華星光"], 2,
      "只有萊德光電-KY。波若威、聯亞、華星光、光環都查不到公司自己的說法,只是光通訊股一起被點名。", M("7717")["src"]),
    Q("金寶 2026 年的低軌衛星業務發生了什麼事?", ["大量出貨給 SpaceX", "1 月說策略性暫停,9 月說重啟,但對象變成台亞衛星與韓國企業", "被 SpaceX 併購", "全年沒有任何消息"], 1,
      "總經理 1 月說市場還在建設初期、回收期長,先暫停;技術長 9/15 法說說下半年重啟。被視為 SpaceX 供應鏈只是市場說法。", L("2312", "chain")["src"]),
    Q("加拿大 Telesat 的低軌星座,到 2026 年底發射了幾顆正式衛星?", ["0 顆", "約 200 顆", "約 700 顆", "約 3,000 顆"], 0,
      "一顆都還沒有。先導衛星從 2026 年底延到 2027 年 6 月前後。台揚 2025 年 4 月公告的是交貨給它的接收器收發機。", OP("telesat").get("src", "")),
]

tree = dict(
    title="低軌衛星", updated="2026-12-11",
    question="低軌衛星從天上到地面拆開來:台廠各站在哪、誰真的靠它賺錢、下一波放量卡在哪?",
    thesis="低軌衛星這條鏈,其實是一家客戶的鏈:星鏈在軌一萬一千多顆、用戶 1,360 萬,研究機構估它占衛星寬頻用戶九成以上,而且接收器、晶片封裝、電路板、雷射終端都往自己廠裡收。台廠真正靠衛星吃飯的只有少數幾家(昇達科近八成、萊德光電-KY 近六成、華通與燿華兩成上下),其餘多半在一成上下或更低。下一波放量綁在第三代衛星,而第三代衛星只能靠星艦發射。SpaceX 官方沒有點名過任何台廠;這棵樹每一條供貨線都標了是誰說的(公司自己、法人、媒體),以及有沒有實際開頁看過。",
    trunk=trunk, branches=branches, inertia=inertia, pains=pains, limits=limits, claims=claims, excluded=excluded, quiz=quiz, sources=sources,
    map=dict(status={"A": "有出貨", "B": "開發中", "C": "只在名單"}, unit="一顆衛星、一台接收器", topic="低軌衛星", camps=camps, gates=gates, rows=rows, bottlenecks=bottlenecks,
             links=links, bom=bom, takeaways=takeaways),
)

import industry_tree as IT
import tree_map as TM
bad = IT.validate(tree) + TM.validate_map(tree)
print("驗證:", bad or "全過")
print("成員", n_codes, "| 樹幹", [(s["stage"], len(s["members"])) for s in trunk], "| 枝葉", [(s["stage"], len(s["members"])) for s in branches])
print("連結", len(links), "| 陣營", {c["id"]: sum(1 for l in links if l["camp"] == c["id"]) for c in camps}, "| 卡關", len(bottlenecks), "主要", sum(1 for b in bottlenecks if not b["minor"]),
      "| 錢", len(bom), "| 自述", len(claims), "| 別掛錯", len(excluded), "| 來源", len(sources), "| 考題", len(quiz))
print("自己說供貨 SpaceX:", [(c, SL[c]) for c in sx_self])
print("重點:")
for t in takeaways:
    print("  -", t)
tree_s = json.dumps(tree, ensure_ascii=False)
left = [tree_s[m.start() - 25:m.start() + 30] for m in re.finditer("清單|線索|learninvest|我|本表|整理者|人工智慧", tree_s)]
print("殘留字眼", len(left))
for s in left[:60]:
    print("   ", s.replace("\n", " "))
if "--write" in sys.argv and not bad:
    out = "data/industry_trees/leo.json"
    tmp = out + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(tree, f, ensure_ascii=False, indent=1)
    os.replace(tmp, out)
    print("已寫入", out, os.path.getsize(out), "bytes")
