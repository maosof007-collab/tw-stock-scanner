# -*- coding: utf-8 -*-
"""把資安的查證結果合併成樹檔 data/industry_trees/cyber.json 和故事檔 data/industry_trees/_story/cyber.json。

用法(在專案根目錄):
    python -X utf8 data/industry_trees/_src/cyber/merge_cyber.py            # 只印結果、不寫檔
    python -X utf8 data/industry_trees/_src/cyber/merge_cyber.py --write    # 驗證全過才寫檔

來源:
    research_A.json   2026-12-20 查的服務與軟體四家(中華資安、安碁資訊、奧義賽博、全景軟體):公司卡五格、賣給誰、線索對答案
    research_B.json   2026-12-20 查的代理、晶片、硬體平台(創泓、零壹、普鴻、力旺;立端、瑞祺電通、信驊、新唐、華邦電精簡版)
    research_C.json   2026-12-20 查的產業層:需求(法規、事件、預算)、後量子密碼時間表、AI、國際原廠、政策牆、利潤階梯、時間表
    research_D.json   2026-12-31 補查:走著瞧、騰雲、耕興、東擎(使用者:「資安產業研究沒走著瞧公司?」「會不會少太多」)
    research_E.json   2026-12-31 全面盤點還有誰真的有資安業務(收、不收、沒掛牌)
    格式見同資料夾的 SCHEMA.md。缺檔時照樣能跑,只是少那幾塊。
另外讀(都不改它們):
    data/theme_purity.json["資安"]            12 月初查的「資安占營收、主業、政府標案依賴」
    ../pqc/research.json                      2026-12-15 查的後量子密碼:誰發表了什麼產品、有沒有出貨
    ../ipc/research_*.json、links_B.json      網安硬體平台三家(立端、瑞祺電通、其陽)的營收組成、客戶、法說
    ../ipc/story_I1.json                      國際原廠(Fortinet、Palo Alto、Check Point)最近一季
    data/fundamentals/                        本機財報(fin_local.py 現算 2026 前三季對去年同期)
樹檔和故事檔不要手改。要補一家公司或一條說法:改來源檔或這支腳本裡的手寫區,再跑一次。
線索:2026-12-20 使用者貼的一份資安心智圖(十家公司、沒有出處)。它只當線索,每一條對過來源或本機財報才上樹;對不上的列在故事層「線索對答案」。
"""
import json
import os
import re
import sys
from urllib.parse import urlparse

import pandas as pd

sys.path.insert(0, os.getcwd())
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fin_local as FL                                     # noqa: E402

SL = pd.read_csv("data/stock_list.csv", dtype=str).set_index("code")["name"]
TODAY = "2026-12-31"


def _load(path, default):
    p = path if os.path.isabs(path) or path.startswith("data/") else os.path.join(HERE, path)
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return default


RA, RB, RC = _load("research_A.json", {}), _load("research_B.json", {}), _load("research_C.json", {})
RD, RE = _load("research_D.json", {}), _load("research_E.json", {})
NOT_CYBER = {"6870"}                                        # 查過但主業不是資安,放 excluded
CO = {str(c.get("code")): c for c in RA.get("companies", []) + RB.get("companies", []) + [x for x in RD.get("companies", []) if x["code"] not in NOT_CYBER]}
RE2 = _load("research_E2.json", {})                         # 同一天的續查(年報占比表、剩下的線索);同代號以這份為準
EX_ROW = {str(x.get("code")): dict(x, src=str(x.get("src", "")).split(" ; ")[0]) for x in RE.get("rows", []) + RE2.get("rows", [])}
for _x in EX_ROW.values():
    _x["src"] = _x["src"].split(" (")[0].strip()
PUR = _load("data/theme_purity.json", {}).get("資安", {}).get("stocks", {})
if isinstance(PUR, list):
    PUR = {str(r.get("code")): r for r in PUR}
PQC = _load(os.path.join(HERE, "..", "pqc", "research.json"), {})
PQC_CO = {str(c.get("code")): c for c in PQC.get("companies", []) if c.get("code")}
IPC = {c["code"]: c for k in "ABC" for c in _load(os.path.join(HERE, "..", "ipc", f"research_{k}.json"), {"companies": []})["companies"]}
IPC_LB = _load(os.path.join(HERE, "..", "ipc", "links_B.json"), {})
IPC_I1 = _load(os.path.join(HERE, "..", "ipc", "story_I1.json"), {})


SRC_HAND = {"3564": "https://blog.fugle.tw/post/earnings-call-3564-2026-12-18",              # 其陽 12/18 法說(富果整理),12/19 開過
            "6416": "https://www.taipeitimes.com/News/biz/archives/2026/11/28/2003868512"}    # 瑞祺電通 11/27 法說報導,12/19 開過


def ok(u) -> bool:
    return str(u or "").startswith("http")


def item(x: dict, **over) -> dict:
    """查證檔的一條 → 故事層 ITEM(只留固定欄位;flag 不是 ✓ 就當 ?)。"""
    out = {k: str(x.get(k, "") or "") for k in ("text", "by", "who", "date", "src", "flag", "note")}
    out["flag"] = "✓" if out["flag"] == "✓" and ok(out["src"]) else "?"
    if out["by"] not in ("公司", "官方", "法人", "研究機構", "媒體"):
        out["by"] = "媒體"
    out.update(over)
    return out


def rc(kind: str, kw: str) -> dict:
    """research_C 裡 kind 那一塊第一筆文字含 kw 的條目(找不到回空 dict)。"""
    for x in RC.get(kind, []):
        if kw in " ".join(str(x.get(k, "")) for k in ("text", "title", "what", "name", "headline")):
            return x
    return {}


def co_src(code: str) -> str:
    """這家公司最新說法的網址(查證檔 say → 公司卡第一條 → 純度表第一個來源)。"""
    if code in SRC_HAND:
        return SRC_HAND[code]
    c = CO.get(code, {})
    if ok((c.get("say") or {}).get("src")) and c["say"].get("flag") == "✓":
        return c["say"]["src"]
    for k in ("moat", "tech", "theme", "watch", "risk"):
        for x in (c.get("cards") or {}).get(k, []):
            if ok(x.get("src")) and x.get("flag") == "✓":
                return x["src"]
    if ok(EX_ROW.get(code, {}).get("src")):
        return EX_ROW[code]["src"]
    for s in IPC.get(code, {}).get("sources", []):
        if s.get("opened") and ok(s.get("url")):
            return s["url"]
    for s in PUR.get(code, {}).get("sources", []):
        u = s.get("url") if isinstance(s, dict) else s
        if ok(u):
            return u
    return ""


# ── 成員分段(手寫;代號都對過 data/stock_list.csv)────────────────────────────
#   lv:A=資安就是主業 B=資安是一部分 C=只是被點名(對照)
SEG = {
    "chip": ["3529"],
    "hw": ["6245", "6416", "3564", "8050", "8234"],
    "product": ["7823", "8272", "6590", "3664"],
    "fraud": ["6902"],
    "service": ["7765", "6690"],
    "cert": ["6146", "7710"],
    "dist": ["3029", "7714"],
    "si": ["6214", "2480", "6112", "6163"],
    "part": ["6811", "3704", "8099", "6614", "6183", "5212", "2337"],
    "ref": ["6697", "7767", "6865", "6752", "6148", "2468", "2471", "6751"],
    "pqc_chip": ["5274", "4919", "2344"],
}
LV = {"chip": "B", "hw": "A", "product": "A", "fraud": "B", "service": "A", "cert": "C", "dist": "B", "si": "B", "part": "C", "ref": "C", "pqc_chip": "C"}
CARD_CODES = ["7765", "6690", "7823", "8272", "6590", "3529", "6245", "6416", "3564", "3029", "7714", "6902", "6146", "7710"]   # 做公司卡的(心智圖十家 + 其陽 + 2026-12-31 補的三家)
ALL = [c for cs in SEG.values() for c in cs]
SEG_OF = {c: s for s, cs in SEG.items() for c in cs}
FIN = {c: FL.one(c) for c in ALL}

ROLE_HAND = {      # 查證檔沒給 role 時用(來自 12 月初的純度表與 12/15 工業電腦查證)
    "3564": "網安硬體平台,客戶是第二、三線的資安軟體商;外銷 99.8%、中國占三成",
    "6245": "替資安軟體商設計製造防火牆、SD-WAN 等硬體平台;外銷九成",
    "6416": "網安與 SD-WAN 硬體平台的設計製造;2026 年併入資安服務商 Network Box",
    "5274": "伺服器遠端管理晶片全球最大;另有平台信任根晶片",
    "4919": "微控制器、遠端管理晶片與安全晶片(TPM)",
    "2344": "利基型記憶體;安全快閃記憶體 TrustME 是其中一條小產品線",
}
SHARE_HAND = {     # 題材占營收(期間寫清楚);沒有的用純度表
    "6245": "網安 70%、AI 相關 15%、SD-WAN 12%(2026 前三季)", "6416": "網安 66%、SD-WAN 21%(2026 前三季);Network Box 約 6%",
    "3564": "網安 72%(2026 前三季,去年同期 86%)", "6590": "金融支付與金鑰保管設備(後量子密碼沒有單獨的營收數字)",
    "7714": "Check Point 25.6%、F5 15.3%、Tenable 13.2%、Trellix 7.5%;另有 Arista 網路設備 26.2%(2026 上半年,品牌別)",
    "3029": "網路與資安韌性 47%(2026 前三季,含網路設備,不是純資安)", "3529": "晶片指紋(PUF)安全矽智財 14.5%(2026 第三季單季)",
    "7765": "專業服務 47.4%、上網資安月租 26.3%、商品銷售 26.3%(2026 前三季)", "6690": "資安 88%(2025 年報);固定月費約六成、專案約四成",
    "8050": "網路通訊 52.4%(2025),網安沒有單獨拆", "8234": "網路通訊 33%(2026 前三季;2025 年 41.6%),網安沒有單獨拆",
    "6902": "防詐約 73%:個人用戶廣告 35%、訂閱 29%、企業與政府 9%;另有小額放款等 27%(2026 前三季)",
    "6146": "未揭露;公司 2025 年 9 月說約 6,000 萬元資安案件待做,約營收 1.3%", "7710": "未揭露;有資安認證的控制器最多落在系統產品 5.2% 之內(2026 上半年)",
    "7823": "訂閱收入九成以上(2025 年)", "8272": "安全認證 39%、科技金融 39%、物聯網安全 11%、數位轉型 10%(2026 前三季)",
    "5274": "後量子密碼是晶片的規格升級,不是獨立營收", "4919": "未揭露", "2344": "未揭露(公司說安全快閃仍小)",
}


def role(code: str) -> str:
    return (CO.get(code, {}).get("role") or ROLE_HAND.get(code) or EX_ROW.get(code, {}).get("sell") or PUR.get(code, {}).get("main_biz") or PQC_CO.get(code, {}).get("main_business", "")).strip()


def share(code: str) -> str:
    if code in SHARE_HAND:
        return SHARE_HAND[code]
    mix = CO.get(code, {}).get("mix") or []
    if mix:
        per = mix[0].get("period", "")
        return "、".join(f"{m.get('name')} {m.get('pct')}" for m in mix[:4] if m.get("name")) + (f"({per})" if per else "")
    e = EX_ROW.get(code)
    if e:
        return str(e.get("pct", "")) + (f'({e["period"]})' if e.get("period") else "")
    return str(PUR.get(code, {}).get("share", ""))


def flag(code: str) -> str:
    if code in CO:
        return "✓" if any(x.get("flag") == "✓" for k in ("tech", "moat", "theme", "risk", "watch") for x in (CO[code].get("cards") or {}).get(k, [])) else "?"
    if code in ("6245", "6416", "3564"):
        return "✓"
    if code in EX_ROW:
        return "✓" if EX_ROW[code].get("flag") == "✓" and ok(EX_ROW[code].get("src")) else "?"
    if code in PUR:
        return "✓" if PUR[code].get("flag") in ("●", "✓") else "?"
    return "✓" if PQC_CO.get(code, {}).get("mark") == "✓" else "?"


def mem(code: str) -> list:
    return [code, SL[code], role(code), flag(code), LV[SEG_OF[code]], share(code)]



def n1(v) -> str:
    return f"{v:.1f}".replace("-", "−")


def s1(v) -> str:
    return f"{v:+.1f}".replace("-", "−")


def G(code: str, k: str):
    return FIN.get(code, {}).get(k)


def cards(code: str, key: str) -> list:
    return (CO.get(code, {}).get("cards") or {}).get(key, [])


def card1(code: str, key: str, kw: str = "") -> dict:
    return next((x for x in cards(code, key) if kw in str(x.get("text", ""))), {})


# ── 樹幹 ─────────────────────────────────────────────────────
P_ = {p.get("name", ""): p for p in RC.get("peers", [])}
TRUNK = [
    dict(stage="晶片裡的信任根(安全矽智財)", seg="chip",
         what="在晶片裡放一組它自己獨有、複製不了的「指紋」和存金鑰的地方,開機時用來確認韌體沒被動過。賣的是設計授權:簽約先收授權金,客戶的晶片量產後再照出貨量收權利金,所以從簽約到營收看得見,常常隔兩三年。",
         glob="Rambus、Synopsys、Arm(安全矽智財);開源的 Caliptra 信任根架構",
         note=f"力旺 2026 前三季毛利率 {n1(G('3529', 'gm'))}%、營益率 {n1(G('3529', 'opm'))}%(本機財報)。跟安全有關的那一類矽智財占營收一成出頭(見公司卡);主業還是嵌入式記憶體矽智財。"),
    dict(stage="國際資安原廠(寫軟體、掛品牌的那一方)", seg=None,
         what="防火牆、端點防護、雲端資安的軟體和品牌都在這一站,毛利率七到八成。台灣沒有掛牌公司在這裡跟它們正面競爭:台廠不是替它們做盒子,就是把它們的產品代理進台灣。",
         glob="Palo Alto Networks、Fortinet、CrowdStrike、Zscaler、Check Point、Cloudflare",
         note="最近一季:Fortinet 營收年增 20%,其中硬體產品年增 37%、服務約 13%;Palo Alto Networks 年增 39%(含併購);CrowdStrike 年增 28%,同一天宣布用 439 億美元換股買 Zscaler;Check Point 年減 1%(只看到摘要)。"),
    dict(stage="網安硬體平台(替原廠做盒子)", seg="hw",
         what="原廠寫軟體,盒子交給台廠設計製造,貼原廠的牌子出貨。賺的是設計製造的錢,客戶少而大、名字幾乎不公開,九成外銷,跟台灣的資安法沒有關係。",
         glob="客戶類型:Fortinet、Palo Alto Networks、Check Point 這一類資安設備商,以及雲端服務商(哪一家對哪一家,公司不公開)",
         note=(f"2026 前三季營收年增:瑞祺電通 {s1(G('6416', 'g'))}%、其陽 {s1(G('3564', 'g'))}%、立端 {s1(G('6245', 'g'))}%;毛利率 {n1(G('6416', 'gm'))}%、{n1(G('3564', 'gm'))}%、{n1(G('6245', 'gm'))}%(本機財報)。"
               "這三家同時掛在工業電腦樹上;記憶體缺料、存貨翻倍這些事看那一棵。"
               f"12/31 補廣積({s1(G('8050', 'g'))}%)、新漢({s1(G('8234', 'g'))}%):兩家只公布「網路通訊」一大項,裡面多少是網安沒有拆。")),
    dict(stage="台灣自有資安產品(軟體與密碼設備)", seg="product",
         what="自己寫軟體、自己掛牌子賣:端點防護、身分認證、硬體安全模組(銀行用來保管金鑰的機器)。毛利率最高,但市場主要在台灣,營收規模小。",
         glob="CrowdStrike、SentinelOne(端點防護);Thales、Entrust(硬體安全模組與憑證);Okta、Microsoft(身分認證)",
         note=(f"2026 前三季營收只有 {n1(G('7823', 'rev'))}、{n1(G('8272', 'rev'))}、{n1(G('6590', 'rev'))} 億元(奧義、全景、普鴻),年增 {s1(G('7823', 'g'))}%、{s1(G('8272', 'g'))}%、{s1(G('6590', 'g'))}%;"
               f"毛利率 {n1(G('7823', 'gm'))}%、{n1(G('8272', 'gm'))}%、{n1(G('6590', 'gm'))}%。奧義還在虧(營益率 {n1(G('7823', 'opm'))}%)(本機財報)。"
               "12/31 補安瑞-KY:遠端安全連線占 2025 年營收 36.7%(2024 年 8.8%)、網頁防火牆 2.8%,分流設備不算純資安;全年營收年減 24%、虧損。"
               "興櫃的鴻璟科技(7943,2026-08 登錄)也在這一站:封包檢測技術授權與訂閱 87%、防火牆設備 13%,2025 年營收 1.39 億元;系統只收上市櫃行情,所以寫在這裡、不進名單。"
               "同樣在興櫃的威睿(8298)做阻斷服務攻擊防護與流量分析,兩者沒有拆開;2025 年營收有 69% 是大數據分析設備、一家客戶就占 68.8%,那年的成長不是資安帶來的。")),
    dict(stage="防詐(跟個人收廣告和訂閱)", seg="fraud",
         what="手機上的來電辨識、簡訊與連結檢查。付錢的主要是一般人(訂閱)和廣告主,賣給銀行、政府的是另一塊小生意。跟企業買防火牆不是同一筆預算,資安法和它沒有直接關係。",
         glob="Truecaller(瑞典)、Hiya(美國)",
         note=(f"走著瞧(GOGOLOOK)2026 前三季營收 {n1(G('6902', 'rev'))} 億元、年增 {s1(G('6902', 'g'))}%,毛利率 {n1(G('6902', 'gm'))}%(本機財報)。防詐三項合計約占 73%,其中賣給企業和政府的只有 9.3%;另外 27% 是小額放款等金融業務,不是資安。"
               "2026-12-31 補上:12/20 種樹時漏掉。")),
    dict(stage="資安服務(全天候監控、檢測、顧問)", seg="service",
         what="替客戶 24 小時看警示(資安監控中心,SOC)、做弱點掃描與滲透測試、當顧問。收月費和專案費,靠人做;客戶續約率很高,但要多做營收就要多請人。",
         glob="Accenture、IBM、NTT 這類代管資安服務商;全球資安支出約三分之二是服務(Omdia)",
         note=(f"2026 前三季:中華資安營收 {n1(G('7765', 'rev'))} 億元({s1(G('7765', 'g'))}%)、毛利率 {n1(G('7765', 'gm'))}%(去年同期 {n1(G('7765', 'gm0'))}%);"
               f"安碁資訊 {n1(G('6690', 'rev'))} 億元({s1(G('6690', 'g'))}%)、毛利率 {n1(G('6690', 'gm'))}%(去年同期 {n1(G('6690', 'gm0'))}%)。兩家毛利率都比去年低(本機財報)。"
               "興櫃的數聯資安(7974,2026-12-01 登錄)也在這一站:遠傳的子公司,資安占營收 100%,2025 年營收 9.48 億元,遠傳自己占它銷貨 21.6%;系統只收上市櫃行情,所以寫在這裡、不進名單。")),
    dict(stage="代理加值(把國外原廠的產品引進台灣)", seg="dist",
         what="拿國外原廠的代理權,賣給台灣的經銷商和系統整合商,附帶導入、教育訓練和維護。營收大、毛利率一到兩成;原廠換代理或自己直銷,生意就沒了。",
         glob="原廠端:Check Point、F5、Fortinet、Palo Alto Networks 等(各家代理線見公司卡)",
         note=f"2026 前三季:零壹營收 {n1(G('3029', 'rev'))} 億元({s1(G('3029', 'g'))}%)、毛利率 {n1(G('3029', 'gm'))}%;創泓科技 {n1(G('7714', 'rev'))} 億元({s1(G('7714', 'g'))}%)、毛利率 {n1(G('7714', 'gm'))}%(本機財報)。零壹的資安只是其中一塊。"),
    dict(stage="系統整合商(資安只是標案的一部分)", seg="si",
         what="接政府、金融、製造業的大型資訊專案,資安設備和服務是專案裡的一項。常被媒體歸在資安股,但資安占營收多半不到一成或沒有揭露。",
         glob="—",
         note="資安占營收:華電網 7%、邁達特 4.9%(2025 年);精誠、敦陽科沒有揭露。這四家 2026 年的營收成長主要來自 AI 伺服器與機房建置(12 月初查證,見純度表)。"),
    dict(stage="終端客戶(誰付錢)", seg=None,
         what="政府與公營事業、金融業、電信的寬頻用戶、半導體與製造業。資安法管得到的民間對象只有四類:關鍵基礎設施提供者、公營事業、特定財團法人、受政府控制的事業;一般上市櫃公司不在這部法的罰則裡。",
         glob="—",
         note="查得到名字的買方很少:安碁資訊→台電;中華資安→母公司中華電信的寬頻通路;立端→Palo Alto Networks(媒體寫的,公司沒證實);瑞祺電通→美國大型雲端服務商(沒有具名)。其餘都只有「政府、金融」這種類型。"),
]
PQC_ROLE = {
    "3529": "子公司熵碼的後量子方案通過美國演算法驗證;公司說伺服器管理晶片供應商與部分高效能運算廠商已導入設計,沒有具名、還沒量產",
    "5274": "安全晶片 AST1080 支援後量子密碼,樣品 2026 年第三季、2027 年第一季進入量產準備;沒有講出貨或營收",
    "4919": "安全微控制器 M2354 用軟體實作後量子演算法;沒看到出貨",
    "2344": "安全快閃記憶體 W77Q 支援雜湊式簽章(LMS),不是 2024 年那三項新標準;報導稱單價是傳統產品三到四倍,沒有出貨或營收數字",
    "6590": "2026 年 10 月發表後量子硬體安控卡與金鑰管理產品線;媒體稱 4–5 家非金融客戶下單,沒看到交付與金額",
    "8272": "公司 12/15 法說:後量子安控系統已有三家半導體與科技製造業客戶上線;金額沒有揭露",
    "7765": "2026 年 12 月啟動概念驗證、2027 年第一季推出後量子網站防火牆服務;公司說目前營收是零",
}
BRANCH = [
    dict(stage="後量子密碼(換一套量子電腦破不了的加密)", codes=["8272", "6590", "3529", "7765", "5274", "4919", "2344"],
         what="現在通用的公鑰加密(RSA、橢圓曲線)會被夠大的量子電腦破解。美國 2024 年 8 月定了三項新標準,要求聯邦系統 2030–2031 年前換完。換的不只是軟體:金鑰保管的機器、晶片裡的信任根、憑證都要跟著換。",
         glob="Cloudflare、Google(連線加密已預設啟用);Thales、Entrust(硬體安全模組);Rambus、Synopsys(矽智財)",
         push="硬期限在美國:聯邦高價值資產的金鑰交換 2030 年底、數位簽章 2031 年底(2026-06-22 行政命令)。台灣金管會 2026-06-18 的文件是參考指引,建議 2035 年前完成,沒有罰則。七家裡說「已上線」的只有全景軟體(三家客戶,金額沒揭露)。"),
    dict(stage="產品要過的資安檢測與認證(門票,不是營收)", seg="cert",
         what="歐盟從 2025 年起要求連網的無線產品通過資安檢測,2027-12-11 起《網路韌性法》管到所有聯網產品。做檢測的收測試費,做設備的要拿到認證才賣得進去。",
         glob="DEKRA、SGS、TÜV(檢測認證);Moxa、Siemens(拿到工控資安認證的設備商)",
         push="耕興收檢測費:公司說網路韌性法上路後,每個機種會多 50–100 萬元,目前資安約占營收 1.3%。東擎是要去拿認證的那一方:認證是真的,但今年營收大增來自一個客製主機板專案,不是資安。"),
    dict(stage="真的有賣資安,但只是公司的一小塊", seg="part",
         what="年報或法說寫得出資安產品或服務,但占比不到一成半,或公司沒有拆出數字。資安題材熱的時候會被點名,營收主要看本業。",
         glob="—",
         push="2026-12-31 全面盤點加進來的:宏碁資訊「資安加備份備援」14.5%(2025 年);大世科說 2026 年資安低於 5%;合勤控有兆勤防火牆與黑貓檢測、資拓宏宇代理工控資安品牌、關貿做監控與紅隊演練、凌網有零信任身分鑑別系統、旺宏有加密防護的快閃記憶體,五家都沒有揭露占比。"),
    dict(stage="媒體點名的資服股(對照組)", seg="ref",
         what="報導常把這八家寫成資安股,但它們的主業是系統整合、企業軟體或流程委外,資安占營收都沒有揭露。放在這裡是為了對照:題材來的時候它們會一起動,營收不會。",
         glob="—",
         push="東捷資訊 2025 年第三季才成立資安團隊、仁大資訊 2026 年才成立資安事業部(12 月初查證)。"),
]
SEG_MEM = {seg: [mem(c) for c in cs] for seg, cs in SEG.items()}
MEMBERS = set(ALL)


def trunk_out():
    return [dict(stage=t["stage"], what=t["what"], **{"global": t["glob"]}, note=t["note"], members=SEG_MEM.get(t["seg"], []) if t["seg"] else []) for t in TRUNK]


def branch_out():
    out = []
    for b in BRANCH:
        ms = SEG_MEM[b["seg"]] if b.get("seg") else [[c, SL[c], PQC_ROLE[c], flag(c), LV[SEG_OF[c]], share(c)] for c in b["codes"]]
        out.append(dict(stage=b["stage"], what=b["what"], **{"global": b["glob"]}, push=b["push"], members=ms))
    return out


# ── 慣性 / 痛點 / 限制(手寫;數字來自查證檔與本機財報)──────────────────────────
U_OTP = rc("pqc", "非約定轉帳").get("src", "") or rc("demand", "刑事局").get("src", "")
U_LAW = rc("demand", "特定非公務機關").get("src", "")
U_FSC_PQC = rc("pqc", "參考指引").get("src", "")
U_EO = rc("pqc", "行政命令").get("src", "")
U_OMDIA = rc("demand", "三分之二是服務").get("src", "")
U_FTNT = rc("ladder", "Fortinet").get("src", "")
INERTIA = [
    dict(text="出了事、或新規定寫出日期,才會買。刑事局 2026-11-26 公布網路銀行被盜轉 100 多起、損失超過 1,742 萬元;11 天後金管會就宣布簡訊一次性密碼要退場。沒有日期的規定(例如金融業後量子密碼的參考指引)不會變成訂單。", src=U_OTP),
    dict(text="月費和長約很黏,但黏不等於長得快。中華資安的監控服務續約率超過九成、安碁資訊政府客戶續約率 95–98%、奧義賽博訂閱續約率超過九成;中華資安自己說監控服務的成長「應該是持平而已」。", src=co_src("7765")),
    dict(text="服務是靠人做的。全球資安支出約三分之二是服務(Omdia);要多做營收就要多請人,所以毛利率是四成多,不會變成軟體的八成。", src=U_OMDIA),
    dict(text="軟體和品牌在國外原廠手上,台廠拿到的是兩頭:替原廠做盒子(毛利率兩成半到三成),或把原廠的產品代理進台灣(一到兩成)。", src=""),
    dict(text="題材來的時候不分生意一起動;營收不會。同一個「資安」名字底下,毛利率從一成到十成都有,2026 前三季營收年增從 +2% 到 +31% 都有。讀這個族群要先問:這家是哪一種生意。", src=""),
]
PAINS = [
    dict(pain=f"營收變大、毛利率變低。中華資安商品銷售前三季年增 83%,占營收從 17% 升到 26%;毛利率第一季 49%、第三季 43%;營收年增 19%,營業淨利只年增 7%。", flag="✓", src=card1("7765", "risk", "商品銷售").get("src", co_src("7765")),
         fix="把自己的產品做大(自主研發產品前三季 3,020 萬元,只占營收約 1.7%)、往海外賣(前三季海外 4,800 萬元)", who="中華資安(7765)"),
    dict(pain=f"毛利率最高的純軟體,營收長不動。奧義賽博前 11 月營收年增 5.5%(2025 年約 23%),前三季營益率 {n1(G('7823', 'opm'))}%;全景軟體前三季營收年增 {s1(G('8272', 'g'))}%。", flag="✓", src=co_src("7823"),
         fix="奧義推生成式 AI 防火牆與反無人機、走日本通路;全景往物聯網憑證(占比從 1% 到 11%)和後量子密碼", who="奧義賽博(7823)、全景軟體(8272)"),
    dict(pain="做專案的,營收卡在預算和驗收。全景軟體勞務(專案)收入占 79.1%,2026 上半年因政府預算延後通過而專案遞延,智慧電表從 2026 年延到 2027 年量產。", flag="✓", src=co_src("8272"),
         fix="安碁資訊的做法是把六成營收做成固定月費,公司說立法院預算卡關不影響", who="全景軟體(8272);對照:安碁資訊(6690)"),
    dict(pain="後量子密碼沒有罰則。金管會的文件是參考指引、建議 2035 年前完成;中華資安法說自己講「還沒有法遵的驅動力」,目前營收是零。", flag="✓", src=U_FSC_PQC,
         fix="先賣盤點與顧問(2026–2027 是金融業的打底期);硬體和晶片要等美國 2030–2031 的期限往回推", who="中華資安(7765)、全景軟體(8272)、普鴻(6590)、力旺(3529)"),
    dict(pain="銷售集中在少數人手上。奧義賽博最大的經銷商占營收 52%;立端三家客戶各超過一成、合計 37.6%;其陽前兩大客戶占 23.2%、17.4%(都是 2025 年報,名字是代號)。", flag="?", src=co_src("6245"),
         fix="沒有解法;中華資安靠的是母公司通路,等於也集中(上網資安經中華電信賣,占營收約 26%)", who="奧義賽博(7823)、立端(6245)、其陽(3564)"),
    dict(pain="做盒子的三家,2026 年卡在記憶體與電路板缺料,存貨翻倍(其陽 9 月底存貨 15.26 億元,2025 年底 6.63 億元)。", flag="✓", src=co_src("3564"),
         fix="提前備料;細節在工業電腦樹", who="立端(6245)、瑞祺電通(6416)、其陽(3564)"),
]
LIMITS = [
    dict(limit="台灣的法規管到的對象很少。", src=U_LAW,
         why="資安法納管的民間對象只有四類,一般上市櫃公司不在罰則裡;罰鍰上限 1,000 萬元。所以「資安法上路」帶來的是政府與公營事業的預算,不是全體企業。",
         check="看 2027 年擴大稽核後有沒有開罰;看中華資安、安碁資訊的政府與公營客戶營收"),
    dict(limit="服務靠人,人不夠也不便宜。", src=co_src("6690"),
         why="監控、檢測、顧問都要資安工程師。安碁資訊前三季毛利率 40.1%(去年同期 42.4%),分析師點名的風險就是人才成本。用 AI 看警示省下的時間,會不會留在服務商手上,還沒有查核過的數字。",
         check="安碁資訊毛利率有沒有回到 42% 以上;中華資安的費用率"),
    dict(limit="品牌與軟體在國外原廠手上。", src=U_FTNT,
         why="Fortinet 毛利率 79%、Palo Alto Networks 約 68%;台灣服務商四成多、做盒子的兩成半到三成、代理一到兩成。原廠決定產品、價格和誰當代理。",
         check="原廠的硬體產品營收(Fortinet 第三季年增 37%)有沒有延續:那是做盒子三家的訂單來源"),
    dict(limit="後量子密碼的硬期限在美國,而且最容易換的那一段不用買東西。", src=U_EO,
         why="美國聯邦是 2030–2031 年;台灣金融業是建議 2035 年。連線加密這一段靠瀏覽器和雲端更新就換了(Cloudflare 說 2026 年 6 月已超過三分之二的瀏覽器流量);要花錢的是簽章、憑證、金鑰保管的機器和晶片,這些還在開發或剛發表。",
         check="誰先在財報或法說講出後量子密碼的營收金額;美國國安系統 2027 年新採購的要求有沒有落到台廠的硬體規格"),
]

# ── 公司說法 ────────────────────────────────────────────────
CLAIMS = {}
for c in ALL:
    say = CO.get(c, {}).get("say") or {}
    if say.get("text"):
        CLAIMS[c] = dict(say=say["text"], date=str(say.get("date", ""))[:10], src=say.get("src", ""), flag="✓" if say.get("flag") == "✓" and ok(say.get("src")) else "?")
for x in IPC_LB.get("claims", []):
    c = str(x.get("code"))
    if c in ("6416", "3564") and x.get("flag") == "✓" and "法說" in str(x.get("say", ""))[:12] and (c not in CLAIMS or CLAIMS[c]["flag"] != "✓" or str(x.get("date", "")) > CLAIMS[c]["date"]):
        CLAIMS[c] = dict(say=x["say"], date=x.get("date", ""), src=x.get("src", ""), flag="✓")

# ── 神經圖 ───────────────────────────────────────────────────
CAMPS = [
    ("gov", "政府與公營事業", "政府", "資安法直接管得到的對象", "#2E7DD1",
     "安碁資訊自述政府委外監控市占超過六成、政府客戶續約率 95–98%;全景軟體政府占 14%(2025)、零信任導入 30 餘家機關與金融機構;中華資安公部門約兩成(2025 年媒體數字)。具名的只有安碁資訊→台電。",
     "2027 年擴大資安稽核範圍後,有沒有開出罰鍰", "6690"),
    ("fin", "金融業", "金融", "金管會的規定最多", "#0E9F6E",
     "全景軟體金融占 49%(2025);安碁資訊金融客戶近 100 家;奧義賽博說台灣銀行客戶超過 20 家;普鴻的本業是銀行支付與金鑰保管。沒有一家點名是哪一家銀行。",
     "2027-02 銀行公會的簡訊 OTP 評估報告;2027-03-31 開始退場", "8272"),
    ("telco", "電信用戶與中小企業", "電信", "跟著寬頻一起收月租", "#D97706",
     "只有中華資安:上網資安服務經母公司中華電信的寬頻通路賣,126 萬戶、2026 前三季 4.58 億元、占營收約 26%。戶數增加,但新用戶多選低價方案,這一塊營收只年增 7%。",
     "中小企業方案加購端點防護之後,每戶收的錢有沒有變多", "7765"),
    ("mfg", "半導體與製造業", "製造", "不是法規逼的,是客戶稽核逼的", "#7C3AED",
     "奧義賽博說有 100 多家半導體供應鏈客戶;全景軟體的後量子安控系統有三家半導體與科技製造業客戶上線;中華資安海外營收(半導體與金融)前三季 4,800 萬元、年增 261%。",
     "全景軟體的智慧電表與物聯網憑證 2027 年有沒有量產", "7823"),
    ("vendor", "國際資安原廠", "原廠", "替它做盒子,或代理它的產品", "#DC2626",
     "立端 2025 年三家客戶各占一成以上(13.4%、12.5%、11.6%,只給代號);其陽前兩大客戶 23.2%、17.4%;媒體點名過的只有立端與 Palo Alto Networks。原廠最近一季:Fortinet 硬體產品年增 37%。",
     "2027-02 Fortinet、Palo Alto Networks 的下一季財報:硬體有沒有延續", "6245"),
    ("csp", "雲端服務商", "雲端", "資料中心與邊緣設備", "#0891B2",
     "瑞祺電通 2026 年 11 月跟一家美國大型雲端服務商簽五年約、約 9 億元,公司說是這家客戶硬體與全球服務的唯一供應商;立端有「美國雲端大廠訂單」的說法,出自法說後的整理文。",
     "瑞祺電通這家客戶 2027 年的營收(公司估 6 億元)", "6416"),
    ("channel", "經銷商與系統整合商", "通路", "產品不直接賣給使用者", "#B45309",
     "奧義賽博的產品主要經代理商賣,最大一家占營收 52%;零壹、創泓科技本身就是代理,下游是經銷商與系統整合商,終端客戶是誰沒有占比。",
     "奧義賽博 12/21 法說:遞延收入與訂單", "3029"),
    ("chip", "晶圓廠與晶片設計公司", "晶片", "矽智財的授權對象", "#475569",
     "力旺的收入是晶圓代工廠和晶片設計公司付的授權金與權利金;後量子相關的授權客戶沒有查到名字。",
     "力旺的安全矽智財有沒有講出具名客戶或權利金數字", "3529"),
    ("other", "合作夥伴與其他", "其他", "一起賣,不是買方", "#65A30D",
     "中華資安把 CrowdStrike、SentinelOne 的端點防護放進月租方案;安碁資訊與微軟 Azure 合作;奧義賽博與群聯、日本 NTT Security 合作。這些是夥伴,不是客戶。", "", "7765"),
]
CAMP_ID = {c[0] for c in CAMPS}
NO = "沒有具名"
# (代號, 陣營, 客戶, 說了什麼, 等級, 還沒供貨?, 日期, 網址, 標記) —— 來自 12 月初的純度表與 12/15–12/19 的工業電腦查證
P_SRC = {c: next((u for u in ((s.get("url") if isinstance(s, dict) else s) for s in PUR.get(c, {}).get("sources", [])) if ok(u)), "") for c in ALL}
IPC_SRC = {c: next((s["url"] for s in IPC.get(c, {}).get("sources", []) if s.get("opened") and ok(s.get("url"))), "") for c in ("6245", "6416", "3564")}
LOCAL = [
    ("6245", "vendor", "三家客戶各超過一成(財報只給代號)", "網路安全占營收 70%(2026 前三季)。2025 年三家客戶各占 13.4%、12.5%、11.6%,合計 37.6%;名字沒有公開。", "A", False, "2026-12-04", IPC_SRC["6245"], "✓"),
    ("6416", "vendor", "全球前幾大網安軟體廠(沒有具名)", "網路安全占 66%、SD-WAN 占 21%(2026 前三季);公司不點名客戶。", "A", False, "2026-12-01", IPC_SRC["6416"], "✓"),
    ("3564", "vendor", "第二、三線的資安軟體商(沒有具名)", "網安占營收 72%(2026 前三季,去年同期 86%);美洲 53%、中國 30%。2025 年前兩大客戶占 23.24%、17.35%(年報只給代號)。", "A", False, "2026-12-18", "https://blog.fugle.tw/post/earnings-call-3564-2026-12-18", "✓"),
    ("3029", "channel", "沒有具名:經銷商與系統整合商", "資訊產品代理商,下游是經銷商與系統整合商;政府需求是透過經銷商間接進來,沒有終端客戶占比。", "A", False, "2026-12-11", P_SRC["3029"], "?"),
    ("6214", "gov", "沒有具名:政府與金融大型專案", "系統整合占營收兩成,主要接政府與金融大案;資安占比沒有揭露。", "A", False, "2026-12-11", P_SRC["6214"], "✓"),
    ("2480", "mfg", "沒有具名:半導體與高科技製造", "最大客戶群是半導體與高科技製造;政府占 15%(2026 前三季);資安占比沒有揭露。", "A", False, "2026-12-11", P_SRC["2480"], "?"),
    ("6163", "gov", "政府與公營事業標案(台電光傳輸網路、國軍營區警監系統、桃機三航廈)", "公司自述營收主要來自標案;得標多半是網路建置,不是資安(資安應用占 7%,2025 年)。", "A", False, "2026-12-11", P_SRC["6163"], "✓"),
    ("6112", "mfg", "沒有具名:金融、製造與政府單位", "資安只占營收 4.9%(2025 年);主力是 AI 運算設備的代理與加值服務。", "A", False, "2026-12-11", P_SRC["6112"], "✓"),
]
LINKS = [dict(code=c, camp=camp, customer=cust, grade=g, what=what, date=d, src=u, flag=f if ok(u) else "?", node=SEG_OF[c], tent=tent) for c, camp, cust, what, g, tent, d, u, f in LOCAL]
N_LOCAL = len(LINKS)
for x in IPC_LB.get("links", []):                           # 工業電腦查證檔裡這三家的連結(12/19)
    c = str(x.get("code"))
    if c in ("6245", "6416", "3564") and x.get("vertical") in ("netsec", "cloud") and x.get("grade") in ("A", "B", "C") and "Network Box" not in str(x.get("customer")):
        if c == "3564" and x.get("vertical") == "netsec":
            continue                                        # 跟上面手寫那一條重複
        LINKS.append(dict(code=c, camp="vendor" if x["vertical"] == "netsec" else "csp", customer=str(x.get("customer", "")).replace("未具名", "沒有具名"), grade=x["grade"], what=x.get("what", ""),
                          date=x.get("date", ""), src=x.get("src", ""), flag="✓" if x.get("flag") == "✓" and ok(x.get("src")) else "?", node=SEG_OF[c], tent=bool(x.get("tent"))))
DROPPED = []
for c, co in CO.items():
    for x in co.get("links", []):
        if c not in MEMBERS or x.get("camp") not in CAMP_ID or x.get("grade") not in ("A", "B", "C"):
            DROPPED.append(f"{c}→{x.get('camp')}:{str(x.get('customer'))[:20]}")
            continue
        partner = any(k in str(x.get("customer", "")) + str(x.get("what", "")) for k in ("合作夥伴", "不是客戶", "大股東"))
        LINKS.append(dict(code=c, camp="other" if partner and x["camp"] not in ("channel",) else x["camp"], customer=str(x.get("customer", "")), grade=x["grade"], what=str(x.get("what", "")),
                          date=str(x.get("date", "")), src=str(x.get("src", "")), flag="✓" if x.get("flag") == "✓" and ok(x.get("src")) else "?", node=SEG_OF[c], tent=bool(x.get("tent"))))
NODES = [("晶片", [("chip", "安全矽智財", "晶片裡的信任根"), ("pqc_chip", "安全晶片(後量子密碼)", "信任根晶片、安全微控制器、安全快閃")]),
         ("硬體", [("hw", "網安硬體平台", "替原廠做盒子,九成外銷")]),
         ("軟體與服務", [("product", "自有資安產品", "端點防護、身分認證、金鑰保管"), ("service", "資安服務", "監控、檢測、顧問"), ("fraud", "防詐", "跟個人收廣告和訂閱"), ("cert", "產品資安檢測與認證", "門票,不是主要營收")]),
         ("通路與整合", [("dist", "代理加值", "把原廠產品引進台灣"), ("si", "系統整合商", "資安只是標案的一部分"), ("part", "資安只是一小塊", "有產品或服務,占比小或沒拆"), ("ref", "媒體點名的資服股", "對照組,資安占比沒揭露")])]
ROWS = [dict(name=rn, nodes=[dict(id=i, name=n, sub=sb, members=SEG[i]) for i, n, sb in ns]) for rn, ns in NODES]

# ── 關卡、瓶頸、利潤階梯、重點 ───────────────────────────────────────
U_FTNT_Q = next((x.get("src", "") for x in P_.get("Fortinet", {}).get("facts", []) if x.get("flag") == "✓"), "")
GATES = [
    dict(id="g1", title="簡訊一次性密碼退場,變成銀行的訂單", status="金管會 2026-12-07 宣布:網路銀行與行動銀行的非約定轉帳,簡訊一次性密碼預計 2027 年第一季底開始逐步退場。替代方式金管會講的是人臉、指紋,沒有指定任何標準或廠商。",
         next="2027-02 銀行公會的評估報告(全面取消或分步、用什麼替代);之後看全景軟體、普鴻有沒有講出訂單。", camps=["fin"], grade="B", date="2026-12-08", src=U_OTP, flag="✓", minor=False),
    dict(id="g2", title="後量子密碼有人講出營收金額", status="全景軟體說三家客戶上線(沒有金額);普鴻說 4–5 家非金融客戶下單(沒有金額);力旺第三季晶片指紋安全矽智財 1.75 億元,其中權利金只有約 1,400 萬元;中華資安說目前是零。",
         next="力旺的權利金哪一季開始變大(公司說定案的晶片 2028–2030 年量產);普鴻 2027 年有沒有認列。", camps=["chip", "fin", "mfg"], grade="A", date="2026-11-13", src=co_src("3529"), flag="✓", minor=False),
    dict(id="g3", title="資安法擴大稽核後開出罰鍰", status="修正後的資安法 2025-09-24 公布;知道出事不通報罰 30 萬到 1,000 萬元。管得到的民間對象只有四類,一般上市櫃公司不在裡面。",
         next="2027 年度擴大稽核範圍(只看到摘要)之後,有沒有第一張罰單;政府與公營事業的資安標案金額。", camps=["gov"], grade="B", date="2025-09-24", src=U_LAW, flag="✓", minor=False),
    dict(id="g4", title="國際原廠的硬體換機還在不在", status="Fortinet 2026 年第三季硬體產品營收年增 37%、服務約 13%;法人整理說漲價大約貢獻帳單金額成長裡的 10 個百分點(只看到摘要)。Check Point 營收年減 1%(摘要)。",
         next="2027-02 Fortinet 第四季財報(財測營收 21.55–22.45 億美元);做盒子三家的接單出貨比(立端超過 1.5、瑞祺電通 1.36)哪一季往 1 掉。", camps=["vendor"], grade="A", date="2026-10-28", src=U_FTNT_Q, flag="✓", minor=False),
]
BOTTLE = [
    dict(id="b1", title="服務靠加人,毛利率往下", text="中華資安毛利率 46.4% → 45.1%、安碁資訊 42.4% → 40.1%(2025 → 2026 前三季,本機財報)。分析師點名安碁的風險是資安人才成本;用 AI 看警示省下的時間,有沒有變成服務商的毛利,沒有查核過的數字。",
         who="中華資安、安碁資訊", nodes=["service"], grade="A", src=co_src("6690"), flag="✓", date="2026-11-24", minor=False),
    dict(id="b2", title="專案卡在預算與驗收", text="全景軟體 2026 上半年因政府預算延後通過而專案遞延,智慧電表從 2026 年延到 2027 年;勞務(專案)收入占 79.1%。安碁資訊把六成做成固定月費,公司說預算卡關不影響。",
         who="全景軟體;對照:安碁資訊", nodes=["product", "service", "si"], grade="A", src=co_src("8272"), flag="✓", date="2026-12-15", minor=False),
    dict(id="b3", title="記憶體與電路板缺料", text="立端說上半年缺料影響逐步降低、存貨 38.06 億元比去年同期多 117%;瑞祺電通比較擔心電路板交期;其陽 9 月底存貨 15.26 億元(2025 年底 6.63 億元)。細節在工業電腦樹。",
         who="立端、瑞祺電通、其陽", nodes=["hw"], grade="A", src=co_src("3564"), flag="✓", date="2026-12-18", minor=False),
    dict(id="b4", title="代理權與通路在別人手上", text="創泓科技前五大品牌占營收 87.8%(2026 上半年);奧義賽博最大經銷商占 52%(2025 年報);零壹接大型專案要先備貨,前三季營業活動現金流出 8.94 億元。",
         who="創泓科技、奧義賽博、零壹", nodes=["dist", "product"], grade="A", src=co_src("7714"), flag="✓", date="2026-09-02", minor=False),
]
ORDER = sorted([c for c in CARD_CODES if FIN.get(c)], key=lambda c: -FIN[c]["gm"])
BOM = [
    dict(item="毛利率的階梯(2026 前三季)", text="、".join(f"{SL[c].replace('-KY創', '')} {n1(FIN[c]['gm'])}%" for c in ORDER) + "(本機財報)。同一個「資安」名字,從 100% 到 12%。", grade="A", src="", flag="✓"),
    dict(item="國際原廠", text="Fortinet 2026 年第三季毛利率 79.0%(去年同期 80.8%,硬體比重升高);Palo Alto Networks 最近一季約 68.0%(用財報數字算的,併購攤銷會壓低)。", grade="A", src=U_FTNT, flag="✓"),
    dict(item="賣越多毛利率越低的例子", text="中華資安:商品銷售占營收從 17% 升到 26%,毛利率第一季 49% → 第三季 43%;零壹:第三季接硬體比重高的大型專案,毛利率 10.56%,低於前三季的 11.62%。", grade="A", src=co_src("7765"), flag="✓"),
]
SPECS = {
    "3529": dict(text="後量子方案(以晶片指紋為基礎)2025 年 7 月通過美國國家標準與技術研究院的演算法驗證(ML-KEM、ML-DSA),2026 年 1 月再完成 SLH-DSA 與 LMS、XMSS。演算法驗證只驗算得對不對,不是整個模組的安全認證。",
                 date=card1("3529", "tech", "後量子").get("date", ""), src=card1("3529", "tech", "後量子").get("src", ""), flag=card1("3529", "tech", "後量子").get("flag", "?")),
    "6590": dict(text="自研 13 項演算法程式通過美國演算法驗證(編號 A9146),涵蓋三個後量子標準與 AES 的三種模式;13 項裡含 AES,不全是後量子演算法。",
                 date=card1("6590", "tech", "13 項").get("date", ""), src=card1("6590", "tech", "13 項").get("src", ""), flag=card1("6590", "tech", "13 項").get("flag", "?")),
    "8272": dict(text="零信任方案通過資安院三階段驗證(身分鑑別、設備鑑別、信任推斷),2026 年初通過第三階段;免密碼登入標準 FIDO 的認證齊全。",
                 date=card1("8272", "tech", "零信任").get("date", ""), src=card1("8272", "tech", "零信任").get("src", ""), flag=card1("8272", "tech", "零信任").get("flag", "?")),
}
SPECS = {c: v for c, v in SPECS.items() if v["text"] and v["flag"] in ("✓", "?")}
GROW = sorted([c for c in CARD_CODES if FIN.get(c)], key=lambda c: -FIN[c]["g"])
TAKE = [
    f"{len(MEMBERS)} 檔、{len(LINKS)} 條連結。這不是一種生意,是六種:賣矽智財、賣自己的軟體、跟個人收防詐訂閱、賣人力與月租、替原廠做盒子、代理別人的產品。毛利率從 {n1(FIN[ORDER[0]]['gm'])}% 到 {n1(FIN[ORDER[-1]]['gm'])}%。",
    "2026 前三季營收長最快的是做盒子、代理和防詐(" + "、".join(f"{SL[c]} {s1(FIN[c]['g'])}%" for c in GROW[:4]) + "),最慢的是賣給企業的自有軟體(" + "、".join(f"{SL[c].replace('-KY創', '')} {s1(FIN[c]['g'])}%" for c in GROW[-2:]) + ")。防詐的走著瞧也是自有軟體、毛利率近九成,但錢來自個人訂閱與廣告,另有近三成是小額放款。",
    "台灣的資安法管得到的民間對象只有四類,一般上市櫃公司不在罰則裡;金融業的後量子密碼文件是參考指引、建議 2035 年前完成。有日期的只有簡訊一次性密碼退場(2027 年第一季底開始)。",
    "後量子密碼的硬期限在美國(聯邦 2030–2031 年)。台廠說已上線的只有全景軟體(三家,沒金額);力旺有金額,但第三季 1.75 億元裡權利金只有約 1,400 萬元;中華資安自己說營收是零。",
    "兩家服務商的毛利率都比去年低(中華資安 46.4% → 45.1%、安碁資訊 42.4% → 40.1%)。需求在,問題是多做的營收不是自己的服務,或是人變貴。",
    "具名的買方很少:安碁資訊→台電、中華資安→母公司中華電信通路、立端→Palo Alto Networks(媒體寫的)、創泓科技→代理 Check Point、F5 等五個品牌。其餘都只有「政府、金融」這種類型。",
]
MAP = dict(status={"A": "資安是主業", "B": "資安是一部分", "C": "只是被點名"}, unit="一套資安防護", topic="資安",
           camps=[dict(id=i, name=n, short=sh, sub=sub, color=col, status=st, next=nx, tw_named={"gov": "安碁資訊→台電", "telco": "中華資安→中華電信(母公司通路)", "vendor": "立端→Palo Alto(媒體寫的);創泓→Check Point、F5(代理)"}.get(i, ""),
                       grade="A", date=CLAIMS.get(k, {}).get("date", TODAY), src=co_src(k), flag="✓" if ok(co_src(k)) else "?")
                  for i, n, sh, sub, col, st, nx, k in CAMPS],
           gates=GATES, rows=ROWS, bottlenecks=BOTTLE, links=LINKS, specs=SPECS, bom=BOM, takeaways=TAKE)

# ── 隨堂考(手寫)───────────────────────────────────────────────
QUIZ = [
    dict(q="2026 前三季,下面哪一家的毛利率最高?", options=["中華資安", "奧義賽博", "立端", "零壹"], answer=1,
         why=f"奧義賽博 {n1(G('7823', 'gm'))}%(自有軟體訂閱),但營益率是 {n1(G('7823', 'opm'))}%、還在虧。中華資安 {n1(G('7765', 'gm'))}%、立端 {n1(G('6245', 'gm'))}%、零壹 {n1(G('3029', 'gm'))}%。", src=""),
    dict(q="2026 前三季營收年增最高的是哪一種生意?", options=["自有資安軟體(奧義、全景)", "替原廠做盒子、代理(瑞祺電通、創泓)", "資安服務(安碁)", "三種差不多"], answer=1,
         why=f"瑞祺電通 {s1(G('6416', 'g'))}%、其陽 {s1(G('3564', 'g'))}%、創泓科技 {s1(G('7714', 'g'))}%;奧義賽博 {s1(G('7823', 'g'))}%、全景軟體 {s1(G('8272', 'g'))}%。賣給企業的自有軟體長最慢。", src=""),
    dict(q="台灣《資通安全管理法》管得到的民間對象是?", options=["所有上市櫃公司", "員工 200 人以上的公司", "關鍵基礎設施提供者、公營事業等四類", "只有銀行"], answer=2,
         why="特定非公務機關只有四類:關鍵基礎設施提供者、公營事業、特定財團法人、受政府控制的事業。一般上市櫃公司不在罰則裡。", src=U_LAW),
    dict(q="金管會 2026 年 6 月的「金融業後量子密碼遷移參考指引」,性質是?", options=["強制、2027 年前換完", "強制、2030 年前換完", "參考指引、建議 2035 年前完成", "只適用外商銀行"], answer=2,
         why="2026–2027 打底(盤點)、2027–2029 試辦、建議 2035 年前完成。官員說不是要業者馬上換。", src=U_FSC_PQC),
    dict(q="美國行政命令要求聯邦高價值資產的金鑰交換,哪一天前換成後量子密碼?", options=["2027-12-31", "2030-12-31", "2035-12-31", "沒有期限"], answer=1,
         why="金鑰交換 2030-12-31、數位簽章 2031-12-31;商務部的試辦是 2027-12-31。", src=U_EO),
    dict(q="金管會宣布簡訊一次性密碼退場,範圍是?", options=["所有銀行交易", "網銀與行動銀行的非約定轉帳", "信用卡刷卡", "ATM 提款"], answer=1,
         why="2027 年第一季底開始逐步退場,只限非約定轉帳;銀行公會 2027 年 2 月提評估報告。替代方式講的是人臉、指紋。", src=U_OTP),
    dict(q="中華資安 2026 年毛利率為什麼往下?", options=["降價搶單", "商品銷售占比從 17% 升到 26%", "研發費用暴增", "海外虧損"], answer=1,
         why="商品銷售前三季年增 83%;毛利率第一季 49%、第三季 43%。營收年增 19%,營業淨利只年增 7%。", src=co_src("7765")),
    dict(q="中華資安的「126 萬戶」指的是?", options=["全公司的企業客戶數", "經中華電信通路賣的上網資安月租戶數", "政府機關數", "監控的端點數"], answer=1,
         why="是上網資安服務的戶數(114 萬 → 126 萬)。戶數增加,但新用戶多選低價方案,這一塊營收只年增 7%。", src=co_src("7765")),
    dict(q="力旺 2026 年第三季晶片指紋(PUF)安全矽智財營收約 1.75 億元,其中權利金大約多少?", options=["約 1.6 億元", "約 9,000 萬元", "約 1,400 萬元", "零"], answer=2,
         why="授權金約 1.61 億元、權利金約 1,400 萬元。公司說現在定案的晶片要 2028–2030 年才量產,權利金在那之前不會放量。", src=co_src("3529")),
    dict(q="創泓科技 2026 上半年營收占比最高的代理品牌是?", options=["Check Point", "F5", "Arista", "Tenable"], answer=2,
         why="Arista(資料中心網路設備)26.2%,Check Point 25.6%;前五大品牌合計 87.8%。", src=co_src("7714")),
    dict(q="心智圖說創泓「費用率從 12.38% 壓到 9.38%」。查到的實際口徑是?", options=["2025 對 2026 年對年", "2024 全年對 2026 上半年,隔了兩年", "單月數字", "查無此事"], answer=1,
         why=f"簡報寫 12.3% → 9.3%,是 2024 全年對 2026 上半年。年對年是 {n1(G('7714', 'opx0'))}% → {n1(G('7714', 'opx'))}%(本機前三季)。", src=co_src("7714")),
    dict(q="安碁資訊營收裡,固定月費大約占多少?", options=["約兩成", "約四成", "約六成", "幾乎全部"], answer=2,
         why="約六成是固定月費(監控、機房維運),四成是專案。所以公司說立法院預算卡關影響不大。", src=co_src("6690")),
    dict(q="奧義賽博 2026 前 11 月營收年增約多少?", options=["約 50%", "約 23%", "約 5.5%", "衰退"], answer=2,
         why="前 11 月 3.31 億元、年增 5.52%;2025 年全年約年增 23%。毛利率高,但營收變慢、還在虧。", src=co_src("7823")),
    dict(q="全球資安支出裡,服務大約占多少?", options=["一成", "三分之一", "三分之二", "九成"], answer=2,
         why="Omdia:約三分之二是服務、三分之一是技術產品。服務靠人做,成長快不等於毛利高。", src=U_OMDIA),
]

# ── 樹檔 ─────────────────────────────────────────────────────
SOURCES, _seen = [], set()
for u, d in [(l["src"], l["date"]) for l in LINKS] + [(v["src"], v["date"]) for v in CLAIMS.values()] + [(U_LAW, "2025-09-24"), (U_OTP, "2026-12-08"), (U_FSC_PQC, "2026-06-18"), (U_EO, "2026-06-22"), (U_OMDIA, "2026-11-09"), (U_FTNT, "2026-10-28")]:
    if ok(u) and u not in _seen:
        _seen.add(u)
        SOURCES.append(dict(title=urlparse(u).netloc.replace("www.", ""), url=u, date=d))
EXCLUDED = [[str(x.get("code")), SL[str(x["code"])], "後量子密碼的媒體名單上有它,但查不到產品:" + str(x.get("why", "")).replace("代號依一般認知。", "").replace("代號依一般認知", "").strip()] for x in PQC.get("excluded", []) if str(x.get("code", "")) in SL.index and str(x.get("code")) not in MEMBERS][:12]
EXCLUDED = [e for e in EXCLUDED if e[0] not in EX_ROW or e[0] in MEMBERS]
EXCLUDED.append(["6870", SL["6870"], "主業是百貨、商場、連鎖品牌的收銀與會員系統(建置 63%、雲端維運 35%,2025 年報),沒有資安這個營收項目;年報寫資料安全是跟外部資安公司合作。"])
EXCLUDED += [[c, SL[c], f"{x.get('sell', '')}。{x.get('why', '')}"] for c, x in EX_ROW.items() if c not in MEMBERS and c in SL.index]
TREE = dict(
    title="資安(晶片信任根・網安硬體・自有產品・防詐・服務・代理)", updated=TODAY,
    question="「資安」這個名字底下是六種不同的生意。法規和後量子密碼逼出來的錢,會先落在哪一種?哪些公司的營收已經看得到?",
    thesis=(f"資安族群不是一種生意:賣矽智財的力旺毛利率 {n1(G('3529', 'gm'))}%、賣自有軟體的奧義賽博 {n1(G('7823', 'gm'))}%、賣人力與月租的中華資安 {n1(G('7765', 'gm'))}%、替原廠做盒子的立端 {n1(G('6245', 'gm'))}%、做代理的零壹 {n1(G('3029', 'gm'))}%。"
            f"2026 前三季營收長最快的是做盒子和代理的(瑞祺電通 {s1(G('6416', 'g'))}%、創泓科技 {s1(G('7714', 'g'))}%),長最慢的反而是賣給企業的自有軟體(奧義賽博 {s1(G('7823', 'g'))}%、全景軟體 {s1(G('8272', 'g'))}%)。"
            "原因是這一年的錢主要來自國際原廠的硬體換機和企業的大型建置專案,不是台灣的法規:資安法管得到的民間對象只有四類,金融業的後量子密碼文件是參考指引。"
            "後量子密碼的硬期限在美國(2030–2031 年),台廠目前講得出金額的只有力旺,而且九成以上是授權金。最近一個有日期、可以對答案的需求,是簡訊一次性密碼 2027 年第一季底開始退場。"),
    trunk=trunk_out(), branches=branch_out(), inertia=INERTIA, pains=PAINS, limits=LIMITS, claims=CLAIMS, excluded=EXCLUDED, quiz=QUIZ, sources=SOURCES, map=MAP)

# ── 故事檔 ───────────────────────────────────────────────────
import tree_story             # noqa: E402

SEG_LABEL = {"service": "資安服務(賣人力與月租)", "product": "自有資安產品(賣自己的軟體與設備)", "fraud": "防詐(跟個人收廣告和訂閱)", "chip": "安全矽智財", "hw": "網安硬體平台(替原廠做盒子)", "dist": "代理加值", "cert": "產品資安檢測與認證(門票)"}
FIN_DATE = "2026-11-14"


def loc(text: str, group: str = "", note: str = "") -> dict:
    d = dict(text=text, by="本機", who="本機財報", date=FIN_DATE, src="", flag="", note=note)
    if group:
        d["group"] = group
    return d


G5 = "⑤ 結果:2026 年的錢落在哪一種生意"
DEMAND = [item(x, group=x.get("group", "")) for x in RC.get("demand", [])] + [
    loc("2026 前三季營收年增(本機財報):做盒子的瑞祺電通 {}%、其陽 {}%、立端 {}%;代理的創泓科技 {}%、零壹 {}%;力旺 {}%;服務的中華資安 {}%、安碁資訊 {}%;自有產品的普鴻 {}%、奧義賽博 {}%、全景軟體 {}%。".format(
        *[s1(G(c, "g")) for c in ("6416", "3564", "6245", "7714", "3029", "3529", "7765", "6690", "6590", "7823", "8272")]), G5,
        "長最快的兩群(做盒子、代理)九成外銷或賣的是大型建置專案,跟台灣的資安法關係最小"),
    item(dict(text="零壹第三季營收 95.02 億元、年增 47%,法說整理寫主因是大型資安韌性產品專案;總經理說是高科技製造業建廠與擴充的大型專案,硬體占比高。", by="公司", who="零壹 2026-12-03 法說(富果整理)", date="2026-12-03",
              src=co_src("3029"), flag="✓", note="帳上歸在「網路與資安韌性」,實際是建廠帶出來的硬體"), group=G5),
    item(dict(text="國際原廠這一季賣得好的也是硬體:Fortinet 產品營收年增 37%、服務約 13%。做盒子的台廠接的是這一段。", by="公司", who="Fortinet 財報新聞稿", date="2026-10-28", src=U_FTNT_Q, flag="✓", note=""), group=G5),
]
PQC_TW = "⑤ 台廠走到哪(公司自己的說法)"
PQC_ITEMS = [item(x, group=x.get("group", "")) for x in RC.get("pqc", [])] + [item(x, group=PQC_TW, text=SL[c].replace("-KY創", "") + ":" + x["text"]) for c, x in (
    ("8272", card1("8272", "tech", "後量子")), ("6590", card1("6590", "theme", "非金融客戶")), ("3529", card1("3529", "theme", "1.75 億")), ("3529", card1("3529", "risk", "時間差")),
    ("7765", card1("7765", "theme", "後量子")), ("7714", card1("7714", "tech", "後量子")), ("5274", card1("5274", "theme", "AST1080")), ("2344", card1("2344", "theme", "W77Q")), ("4919", card1("4919", "theme", "M2354"))) if x]
AI_ITEMS = [item(x, group=x.get("group", "")) for x in RC.get("ai", [])] + [
    item(dict(card1("6690", "tech", "AI SOC"), text="台廠的做法(安碁資訊):" + card1("6690", "tech", "AI SOC").get("text", "")), group="③ 台廠怎麼用") if card1("6690", "tech", "AI SOC") else {},
    item(dict(card1("7823", "tech", "XecGuard"), text="台廠的做法(奧義賽博):" + card1("7823", "tech", "XecGuard").get("text", "")), group="③ 台廠怎麼用") if card1("7823", "tech", "XecGuard") else {},
]
AI_ITEMS = [x for x in AI_ITEMS if x]

# 線索對答案:心智圖十家的每一條
MIND = ["7765", "6690", "7823", "6245", "6416", "7714", "3029", "3529", "6590", "8272"]
V_GROUP = {"不對": "① 對不上", "口徑不同": "② 數字有,但講的不是同一件事", "查不到": "③ 查不到出處", "對": "④ 對得上"}
CHECK, V_CNT = [], {k: 0 for k in V_GROUP}
# 12/20 這一輪說查不到、但 12/19 工業電腦那一輪其實開過原文的,用舊結果蓋掉(兩輪查證要互相對)
CHECK_FIX = {("6245", "下半年缺電路板"): dict(verdict="對", flag="✓", src="https://blog.wistock.ai/?p=36885",
                                       found="12/19 查工業電腦時開過的法說整理文有這一句:上半年營收被記憶體、固態硬碟缺料壓住,下半年缺的變成電路板。整理文沒標明是不是公司原話;12/20 這一輪另外查到的只有「上半年缺料影響逐步降低」。")}
for c in MIND:
    for x in CO.get(c, {}).get("checked", []):
        x = dict(x, **next((fix for (cc, kw), fix in CHECK_FIX.items() if cc == c and kw in str(x.get("claim", ""))), {}))
        v = x.get("verdict") if x.get("verdict") in V_GROUP else "查不到"
        V_CNT[v] += 1
        CHECK.append(dict(group=V_GROUP[v], text=f"{SL[c].replace('-KY創', '')}|線索:「{x.get('claim', '')}」→ {x.get('found', '')}", by="公司", who="2026-12-20 查證", date="", src=str(x.get("src", "")),
                          flag="✓" if x.get("flag") == "✓" and ok(x.get("src")) else "?", note=""))
CHECK.sort(key=lambda x: x["group"])
N_CHECK = len(CHECK)

ADD_G = {"6902": "① 真的漏掉,補上", "6146": "② 有關係,但不是主要營收", "7710": "② 有關係,但不是主要營收", "6870": "③ 查過,不是資安"}


def add_group(c: str, x: dict) -> str:
    if c in MEMBERS:
        return "④ 全面盤點:這次新收"
    return "⑤ 是資安公司,但在興櫃(系統沒有行情,只寫進說明)" if x.get("verdict") in ("收", "待查") and c not in SL.index else "⑥ 看過,沒收"


ADD_ITEMS = [dict(group=ADD_G[c["code"]], text=f"{SL[c['code']]}:{x['found']}", by="公司", who="2026-12-31 查證", date="", src=str(x.get("src", "")), flag="✓" if x.get("flag") == "✓" and ok(x.get("src")) else "?", note="")
             for c in RD.get("companies", []) if c["code"] in ADD_G for x in c.get("checked", [])[:1]]
ADD_ITEMS += [dict(group=add_group(c, x), text=f"{x.get('name')}({c}):{x.get('sell', '')};資安占比:{x.get('pct', '')}。{x.get('why', '')}", by="公司" if x.get("grade") == "A" else "媒體", who="2026-12-31 查證",
                   date="", src=str(x.get("src", "")), flag="✓" if x.get("flag") == "✓" and ok(x.get("src")) else "?", note="") for c, x in EX_ROW.items()]
ADD_ITEMS.append(dict(group="⑦ 常被提到、但沒有掛牌", text="、".join(str(s).split(":")[0] for s in RE.get("not_listed", [])) + "。用公司名稱比對 2026-12-30 官方的上市、上櫃、興櫃名冊都沒有。", by="官方", who="2026-12-30 官方名冊比對", date="", src="", flag="?", note=""))
for _i in ADD_ITEMS:                                          # 查證檔裡寫給整理者看的話,不放到畫面上
    for _a, _b in (("GOGOLOOK:", "走著瞧(GOGOLOOK):"), ("要不要放進樹看門檻,因為占比查不到。", ""), ("線索說果核數位屬智冠是錯的:它是遊戲橘子集團公司", "果核數位是遊戲橘子集團公司、不是智冠的"),
                   ("(線索寫緯軟)", "(以前叫緯軟)"), ("建議改收 7974。", "7974 寫在資安服務那一站。"), ("(我用兩個不同期間的數字粗算)", "(兩個不同期間的數字粗算)"), ("若信任根那一站要放韌體廠,可再考慮。", "")):
        _i["text"] = _i["text"].replace(_a, _b)
ADD_ITEMS.sort(key=lambda x: x["group"])

TW_OF = {"Palo Alto Networks": "立端(媒體寫它是合作夥伴,公司沒證實);零壹代理它的產品(只看到摘要)", "Check Point": "創泓科技代理,占創泓 2026 上半年營收 25.6%",
         "CrowdStrike": "中華資安把它的端點防護放進中小企業月租方案", "Fortinet": "沒有查到具名的台灣代工廠", "Zscaler": ""}
PLAYERS = [dict(name=p_.get("name", ""), camp=p_.get("country", ""), stage="原廠", headline=p_.get("headline", ""), slip="", tw=TW_OF.get(p_.get("name", ""), ""), facts=[item(x) for x in p_.get("facts", [])]) for p_ in RC.get("peers", [])]
PRICES = [
    dict(item="Fortinet(國際原廠)", **{"from": "80.8%"}, to="79.0%", text="2026 年第三季。硬體產品年增 37%、服務約 13%;硬體比重升高,毛利率年減 1.8 個百分點。", by="公司", who="Fortinet 財報新聞稿", date="2026-10-28", src=U_FTNT, flag="✓" if ok(U_FTNT) else "?", note=""),
    dict(item="Palo Alto Networks(國際原廠)", **{"from": ""}, to="約 68.0%", text="2027 會計年度第一季(到 2026-10-31)。毛利 23.42 億 ÷ 營收 34.45 億美元,是用財報數字算的;併購後的攤銷會壓低這個數字。", by="公司", who="Palo Alto Networks 財報",
         date="2026-11-18", src=rc("ladder", "Palo Alto").get("src", ""), flag="✓" if ok(rc("ladder", "Palo Alto").get("src")) else "?", note=""),
] + [dict(item=f"{SL[c].replace('-KY創', '')}({SEG_LABEL[SEG_OF[c]].split('(')[0]})", **{"from": f"{n1(FIN[c]['gm0'])}%"}, to=f"{n1(FIN[c]['gm'])}%",
          text=f"營益率 {n1(FIN[c]['opm'])}%(去年同期 {n1(FIN[c]['opm0'])}%);前三季營收 {n1(FIN[c]['rev'])} 億元、年增 {s1(FIN[c]['g'])}%。", by="本機", who="本機財報", date=FIN_DATE, src="", flag="", note="") for c in ORDER]
WALLS = [dict(side=x.get("side", ""), date=x.get("date", ""), title=x.get("title", ""), text=x.get("text", ""), by=x.get("by") if x.get("by") in tree_story.BY else "官方", who=x.get("who", ""), src=x.get("src", ""),
              flag="✓" if x.get("flag") == "✓" and ok(x.get("src")) else "?", note=x.get("note", "")) for x in RC.get("walls", [])]


def gm_rng(cs) -> str:
    v = sorted(FIN[c]["gm"] for c in cs if FIN.get(c) and c in CARD_CODES)      # 12/31 補的幾家沒做公司卡,不混進區間
    return f"{v[0]:.0f}%" if len(v) == 1 or round(v[0]) == round(v[-1]) else f"{v[0]:.0f}–{v[-1]:.0f}%"


GROUPS = [
    dict(name=f"賣矽智財(毛利率 {gm_rng(SEG['chip'])})", text="簽約收授權金、量產後收權利金。後量子相關的收入目前九成以上是授權金,權利金要等客戶晶片 2028–2030 年量產。", codes=SEG["chip"]),
    dict(name=f"賣自己的軟體與密碼設備({gm_rng(SEG['product'])})", text="毛利率高,但營收都在 3–6 億元上下、長得慢。奧義賽博還在虧;全景軟體和普鴻有八成左右是專案收入或跟著銀行專案走。", codes=SEG["product"]),
    dict(name=f"跟個人收防詐訂閱與廣告({gm_rng(SEG['fraud'])})", text="走著瞧。毛利率高、營收年增兩成多,但付錢的是一般人和廣告主,賣給企業和政府的只占一成左右;另有近三成是小額放款。", codes=SEG["fraud"]),
    dict(name=f"賣人力與月租({gm_rng(SEG['service'])})", text="續約率九成以上、營收年增一到兩成。兩家毛利率都比去年低。", codes=SEG["service"]),
    dict(name=f"替原廠做盒子({gm_rng(SEG['hw'])})", text="九成外銷,客戶是國外資安軟體商與雲端服務商。2026 年長最快,跟的是原廠的硬體換機;也同時扛記憶體缺料與存貨。", codes=SEG["hw"]),
    dict(name=f"代理別人的產品({gm_rng(SEG['dist'])})", text="營收大、毛利率低。零壹的「資安」那一類含網路設備;創泓科技最大的品牌其實是資料中心網路設備。", codes=SEG["dist"]),
    dict(name="系統整合商(資安只是一小塊)", text="資安占營收不到一成或沒揭露;2026 年的成長來自 AI 伺服器與機房。", codes=SEG["si"]),
]
FOLLOW = {
    "7765": ("資安約 100%;後量子密碼目前是零", "商品銷售年增 83%(占比 17% → 26%);上網資安 126 萬戶但只年增 7%;第四季還有 4–5 億元一次性專案", "2027 年第一季推後量子網站防火牆;超過五成在手訂單延續到 2027 年"),
    "6690": ("資安 88%(2025 年報);AI 監控占多少沒揭露", "六成固定月費;檢測是近年成長最快的業務;10 月併入台中的雲智維", "2027 年目標雙位數成長;毛利率能不能回到 42% 以上"),
    "7823": ("資安約 100%;新產品(AI 防火牆、反無人機)占比沒揭露", "訂閱收入九成以上、續約率九成以上;前 11 月營收只年增 5.5%", "12/21 法說:遞延收入與訂單(上半年底 3.40 億元、年增 2.8%)"),
    "8272": ("後量子密碼:三家客戶上線,金額沒揭露", "勞務(專案)收入占 79.1%;物聯網安全從 1% 升到 11%;政府預算延後讓上半年專案遞延", "2027-02 銀行公會報告、3 月底簡訊密碼開始退場;智慧電表 2027 年量產(延過一次)"),
    "6590": ("後量子密碼沒有營收數字", "本業是銀行支付系統與金鑰保管設備;1–10 月營收約 6.27 億元、年增 14.6%", "4–5 家非金融客戶的訂單何時認列;公司規劃 2028 年後量子相關產品貢獻一半獲利"),
    "3529": ("晶片指紋安全矽智財 14.5%(2026 第三季單季)", "第三季營收 12.1 億元創新高;晶片指紋授權金年增 198%,但權利金只有約 1,400 萬元", "2 奈米 2027 年完成驗證;定案的後量子晶片 2028–2030 年量產"),
    "6245": ("網安 70%、AI 相關 15%、SD-WAN 12%(2026 前三季);後量子產品沒有營收數字", "第三季營收創近兩年單季新高;接單出貨比超過 1.5;三家客戶各超過一成", "公司說 2027 年營收雙位數成長、力拚高雙位數;存貨比去年同期多 117%"),
    "6416": ("網安 66%、SD-WAN 21%(2026 前三季);代管資安服務約 6%", "美國大型雲端服務商的新約(約 9 億元、五年期);接單出貨比 1.36", "代管資安服務占比從 6% 往 10% 走;雲端服務商合約的年限(五年或 10–15 年,兩種說法)"),
    "3564": ("網安 72%(2026 前三季,去年同期 86%)", "公司說第三季成長來自新專案、不是漲價;營業利益只有 0.44 億元", "AI 伺服器與液冷 2027 年起逐步放量;存貨 15.26 億元"),
    "3029": ("網路與資安韌性 47%(含網路設備);AI 應用 4%", "第三季年增 47%,靠高科技製造業建廠的大型專案,硬體占比高、毛利率降到 10.56%", "2027 年審慎樂觀;拿到 HPE 全產品線代理"),
    "7714": ("資安品牌合計約六成(Check Point、F5、Tenable、Trellix);反無人機沒有單獨占比", "上半年營收年增 23.3%;第一大品牌是 Arista 網路設備(26.2%)", "陸軍反無人機採購有沒有得標;「AI、無人載具相關」占比(上半年 12.2%)"),
}
FOLLOW |= {
    "6902": ("企業與政府防詐 9.3%(2026 前三季,第三季單季 11%);個人用戶的廣告與訂閱 63%", "訂閱、廣告與小額放款三塊都在長;海外占 45.6%", "企業端單季站穩 0.37 億元以上;2027 年獲利優於 2026 年(公司目標)"),
    "6146": ("資安檢測沒有單獨揭露,約 1.3%", "美國限制部分國家的實驗室帶來轉單、AI 筆電與高階無線設備", "2027-12-11 歐盟網路韌性法全面適用;年報有沒有第一次單獨列出資安檢測"),
    "7710": ("沒有揭露,最多在系統產品 5.2% 之內", "一個客製主機板專案占上半年營收 42%", "資安軟體 AiSafeguard 有沒有具名客戶;系統產品占比有沒有回升"),
}
FOLLOW_ROWS = [dict(code=c, share=a, driver=b, prog=d, by="公司", who="法說與公告", date=CLAIMS.get(c, {}).get("date", ""), src=co_src(c), flag="✓" if ok(co_src(c)) and CLAIMS.get(c, {}).get("flag", "✓") == "✓" else "?")
               for c, (a, b, d) in FOLLOW.items()]

# 公司卡:查證檔 + 三家硬體平台的手寫補充(來源是 12/15–12/19 的工業電腦查證與本機財報)
U_3564 = "https://blog.fugle.tw/post/earnings-call-3564-2026-12-18"
U_6416 = "https://www.taipeitimes.com/News/biz/archives/2026/11/28/2003868512"
U_6245_AR = "https://lannerinc.com/phocadownload/Investor/114Q4_cfs.pdf"
U_6245 = "https://blog.wistock.ai/?p=36885"


def hand(text, who, date, src, by="公司", note="", flag="✓"):
    return dict(text=text, by=by, who=who, date=date, src=src, flag=flag, note=note)


HAND_CARDS = {
    "6245": dict(
        tech=[hand("替國外資安與網通品牌設計製造防火牆、SD-WAN 等硬體平台,貼客戶的牌子出貨。2026 前三季網路安全占營收 70%、AI 相關 15%、SD-WAN 12%;美洲占 63%。", "立端 2026-12-04 法說(整理文)", "2026-12-04", U_6245)],
        moat=[hand("2025 年有三家客戶各占營收一成以上(13.4%、12.5%、11.6%),合計 37.6%,比 2024 年的兩家 25.8% 更集中。財報只給代號;媒體寫它是 Palo Alto Networks 的合作夥伴,公司沒證實。", "立端 2025 年財報附註", "2026-03-31", U_6245_AR,
                   note="客戶大而少,同時是護城河也是風險")],
        risk=[hand("整理文轉述:2026 上半年營收被記憶體、固態硬碟缺料壓住,下半年缺的變成電路板;記憶體漲價只能轉嫁一部分。", "法說後的整理文(沒標明是不是公司原話)", "2026-12-08", U_6245, by="媒體")]),
    "6416": dict(
        tech=[hand("替國外資安軟體商做防火牆、SD-WAN 這類硬體平台;2026 前三季網路安全占營收 66%、SD-WAN 21%。2026 年併入香港的代管資安服務商 Network Box(持股 70%)。", "瑞祺電通 2026-11-27 法說", "2026-11-28", U_6416)],
        moat=[hand("2026 年 11 月跟一家美國大型雲端服務商簽五年約、約 9 億元,包硬體設計製造、全球配銷與服務。總經理說瑞祺是這家客戶硬體與全球服務的唯一供應商;這家客戶今年營收約 5 億元、明年估 6 億元。", "瑞祺電通總經理洪德富", "2026-11-28", U_6416,
                   note="另一篇報導寫 10 到 15 年長約,年限對不上")],
        risk=[hand("公司說比較擔心電路板交期長,正在找第二供應商;其他美國專案還在概念驗證。", "瑞祺電通 2026-11-27 法說", "2026-11-28", U_6416)]),
    "3564": dict(
        tech=[hand("網路安全設備的硬體平台,客戶是第二、三線的資安軟體商。2026 前三季網安占營收 72%(去年同期 86%)、邊緣與伺服器 22%;美洲 53%、中國 30%。", "其陽 2026-12-18 法說(富果整理)", "2026-12-18", U_3564)],
        moat=[],
        theme=[hand("AI 伺服器已小量出貨,液冷子公司其曜科技拿到部分訂單。邊緣與伺服器占營收從 12% 升到 22%。", "其陽 2026-12-18 法說(富果整理)", "2026-12-18", U_3564)],
        risk=[hand("為了缺料提前備貨,9 月底存貨 15.26 億元(2025 年底 6.63 億元);除硬碟外,年底前備料轉保守。", "其陽 2026-12-18 法說(富果整理)", "2026-12-18", U_3564),
              dict(text=f"獲利墊很薄:2026 前三季營業利益 {FIN['3564']['op']:.2f} 億元、營益率 {n1(FIN['3564']['opm'])}%(去年同期 {n1(FIN['3564']['opm0'])}%)。", by="本機", who="本機財報", date=FIN_DATE, src="", flag="", note="")],
        watch=[hand("公司說 AI 伺服器與液冷 2027 年起逐步放量;對 2027 年審慎樂觀。", "其陽 2026-12-18 法說(富果整理)", "2026-12-18", U_3564)]),
}
CARD_ROWS = []
for c in CARD_CODES:
    co = dict(CO.get(c, {"code": c}))
    cd = {k: list((co.get("cards") or {}).get(k, [])) for k, _ in tree_story.CARD_KEYS}
    for k, its in HAND_CARDS.get(c, {}).items():
        cd[k] = its + cd[k]                                 # 手寫補充排前面
    co["cards"], co["code"] = cd, c
    row = tree_story.card_row(co, seg=SEG_LABEL[SEG_OF[c]], fin=FL.line(FIN[c]), mix=share(c), role=role(c))
    for k, _ in tree_story.CARD_KEYS:                       # by=本機 的手寫條目:card_row 會把沒網址的降成 ?,這裡還原成不標
        for x in row[k]:
            if x["by"] == "本機":
                x["flag"] = ""
    CARD_ROWS.append(row)
CARD_ROWS.sort(key=lambda r: list(SEG_LABEL.values()).index(r["seg"]))

TL = [
    dict(when="2027-01-10", what="12 月營收:做盒子與代理的幾家(瑞祺電通、其陽、創泓科技、零壹)有沒有維持年增兩成以上;奧義賽博第四季有沒有反映「主權 AI 方案下半年出貨」", who="月營收公告", by="本機", src="", flag="", slipped=""),
    dict(when="2027-03-31", what="第四季財報:中華資安的商品銷售占比與毛利率(第三季 43%);安碁資訊毛利率有沒有回到 42%;力旺的晶片指紋權利金(第三季約 1,400 萬元)", who="財報", by="本機", src="", flag="", slipped=""),
]
SKIP_TL = ("OTP", "網路韌性法", "已發生")
for c in CARD_CODES + ["5274", "2344"]:
    for t in CO.get(c, {}).get("timeline", []):
        if str(t.get("when", "")) < "2026-12" or any(k in str(t.get("what", "")) for k in SKIP_TL):
            continue
        TL.append(dict(when=t["when"], what=f"{SL[c].replace('-KY創', '')}:{t.get('what', '')}", who=str(t.get("who", "")), by=t.get("by") if t.get("by") in tree_story.BY else "公司", src=str(t.get("src", "")),
                       flag="✓" if t.get("flag") == "✓" and ok(t.get("src")) else "?", slipped=str(t.get("slipped", "")) if "延" in str(t.get("slipped", "")) else ""))
for t in RC.get("timeline", []):
    extra = str(t.get("slipped", "") or "")
    TL.append(dict(when=t.get("when", ""), what=str(t.get("what", "")) + (f"({extra.rstrip('。')})" if extra else ""), who=str(t.get("who", "")), by=t.get("by") if t.get("by") in tree_story.BY else "官方", src=str(t.get("src", "")),
                   flag="✓" if t.get("flag") == "✓" and ok(t.get("src")) else "?", slipped=""))
VIEW = [
    "先分生意,再看題材。同一個「資安」底下,毛利率從 12% 到 100%,2026 前三季營收年增從 +2% 到 +31%。把它們當成一群來看,會把代理商的營收成長算到資安軟體頭上。",
    "2026 年營收長最快的是做盒子和代理的,接著是跟個人收錢的防詐。我的判斷是這一年的錢主要來自國際原廠的硬體換機(Fortinet 硬體年增 37%)和企業建廠帶出來的大型專案,不是台灣的資安法。這兩個來源都跟景氣和缺料有關,要拿原廠下一季的硬體營收和接單出貨比來對。",
    "台灣的法規推力比想像的小:資安法管得到的民間對象只有四類,金融業的後量子密碼是參考指引。有日期的是簡訊一次性密碼退場(2027-02 報告、3 月底開始)。金管會講的替代方式是人臉、指紋,沒有指定標準;這件事會不會變成全景軟體、普鴻的訂單,現在沒有證據。",
    "後量子密碼要分兩段看。連線加密靠瀏覽器和雲端更新就換了,不太需要另外買東西;要花錢的是簽章、憑證、金鑰保管的機器和晶片裡的信任根。晶片這一段從定案到量產要兩三年,所以力旺的授權金先動、權利金要到 2028–2030 年。台灣金融業 2026–2027 年花的主要是盤點與顧問的錢。",
    "兩家服務商的問題是毛利率,不是需求。中華資安多出來的營收是商品銷售;安碁資訊是人變貴。用 AI 看警示可以省時間,但省下來的錢留在服務商手上,還是被原廠的授權費或客戶的砍價拿走,目前沒有查核過的數字。",
    "奧義賽博是「台灣自有資安軟體能不能長大」的樣本:毛利率八成、續約率九成,但前 11 月營收只年增 5.5%,最大經銷商占一半。12/21 的法說要看遞延收入與訂單有沒有回升。",
]
STORY = dict(
    updated=TODAY, stages=["原廠"], players_title="國際原廠最近一季",
    players_note="台廠不是替這些原廠做盒子,就是代理它們的產品。看它們的硬體與服務哪一個長得快,就知道錢往哪一段流。",
    prices_title="利潤階梯", prices_heads=["公司(生意類型)", "去年同期毛利率", "最近毛利率", "營益率與營收", "出處"],
    demand=dict(title="資安的錢,是非買不可,還是題材?", big=dict(num="4 類", label="資安法管得到的民間對象只有四類:關鍵基礎設施提供者、公營事業、特定財團法人、受政府控制的事業。一般上市櫃公司不在罰則裡"), items=DEMAND,
                note="法規、事件、預算都指向「會買」,但管得到的對象少、多數文件沒有罰則。2026 年實際長最快的,是跟台灣法規關係最小的兩群。"),
    extra=[
        dict(tab="後量子密碼", title="硬期限在美國(2030–2031 年),台灣是建議(2035 年)", items=PQC_ITEMS,
             note="台廠裡說「已上線」的只有全景軟體(三家客戶、沒有金額);力旺有金額,但九成以上是授權金。沒有一家公布後量子密碼的權利金以外的出貨量。"),
        dict(tab="AI 是幫手還是對手", title="AI 找漏洞變快:資安公司先被當成輸家,後來又變成夥伴", items=AI_ITEMS,
             note="國外的資安股 2026 年被 AI 消息來回打了幾次。對台灣服務商,要看的是 AI 省下的人力會不會留在自己手上。"),
        dict(tab="線索對答案", title=f"12/20 貼進來的那張資安心智圖 {N_CHECK} 條線索,逐條對過", big=dict(num=f"{V_CNT['對']}/{N_CHECK}", label=f"對得上來源的條數。口徑不同 {V_CNT['口徑不同']} 條、查不到出處 {V_CNT['查不到']} 條、判「不對」{V_CNT['不對']} 條"),
             items=CHECK, note="「對得上」是指查到的來源有同樣的說法,多半是公司自己在法說講的,不等於第三方驗證過。口徑不同的幾條,差在期間(例如隔兩年比)或對象(例如只講政府客戶)。"),
        dict(tab="12/31 補查", title="漏了誰?走著瞧是真的漏掉;名字像的不一定是", items=ADD_ITEMS,
             note="判斷標準:公司自己揭露有在賣資安產品或服務,才進樹幹;只是產品要過認證的放枝葉;查不到的不收,理由寫在樹最下面的「別掛錯題材」。"),
    ],
    players=PLAYERS, prices=PRICES, walls=WALLS,
    positions=dict(title="同一個「資安」,七種位置", axis="照「錢是怎麼賺的」分。括號裡是 2026 前三季毛利率(本機財報)。", groups=GROUPS,
                   note="毛利率高不代表長得快:2026 年長最快的,多半在毛利率最低的兩群(做盒子、代理);例外是走著瞧,毛利率近九成、營收也長兩成多。分法是我照主業歸的;中華資安也賣商品、瑞祺電通也開始賣服務,一家公司可能兩邊都沾。"),
    follow=dict(title="被叫做資安股的公司,營收靠什麼撐", rows=FOLLOW_ROWS, note="「題材占營收」各家口徑不同(產品別、品牌別、單季或全年),不能橫向相加。後量子密碼那一欄,只有力旺給得出金額。"),
    cards=dict(title="公司卡:核心技術、護城河、市場題材、未來風險、明年要盯", rows=CARD_ROWS,
               note="格式參考12/20 貼進來的那張資安心智圖,內容全部重查:每一條都標是誰說的、哪一天、有沒有開過原文。護城河多半是公司自己的說法,要拿續約率、客戶數這類數字去對。"),
    timeline=TL, view=VIEW)

# ── 檢查與輸出 ─────────────────────────────────────────────────
import industry_tree as it    # noqa: E402
import tree_map               # noqa: E402

bad = it.validate(TREE) + tree_map.validate_map(TREE) + tree_story.validate(STORY, TREE)
for m in (m for ms in SEG_MEM.values() for m in ms):
    if m[3] not in ("✓", "?"):
        bad.append(f"{m[0]} {m[1]} 沒標 ✓ 或 ?")
sm, ss = tree_map.summary(TREE), tree_story.summary(STORY)
print(f"成員 {len(MEMBERS)} 檔;樹幹 {len(TREE['trunk'])} 段、枝葉 {len(TREE['branches'])} 段;說法 {len(CLAIMS)} 家;考題 {len(QUIZ)} 題;來源 {len(SOURCES)} 個")
print(f"連結 {sm['links']} 條(手寫 {N_LOCAL});A {sm['grade']['A']} B {sm['grade']['B']} C {sm['grade']['C']};開過原文 {sm['opened']};還沒供貨 {sm['tent']};沒連結的 {sm['unlinked']} 檔")
if DROPPED:
    print("沒收進來的連結:", ";".join(DROPPED))
print("故事層:", json.dumps(ss, ensure_ascii=False))
print(f"線索對答案 {N_CHECK} 條:", json.dumps(V_CNT, ensure_ascii=False))
print("公司卡:", "、".join(f"{SL[r['code']]}({sum(len(r[k]) for k, _ in tree_story.CARD_KEYS)} 條" + (",缺 " + "/".join(r["missing"]) if r["missing"] else "") + ")" for r in CARD_ROWS))
print("缺的來源檔:", "、".join(n for n, x in (("research_A", RA), ("research_B", RB), ("research_C", RC), ("research_D", RD), ("research_E", RE)) if not x) or "沒有")
print("查核:", "全過" if not bad else "\n  " + "\n  ".join(bad))
if "--write" in sys.argv and not bad:
    os.makedirs("data/industry_trees/_story", exist_ok=True)
    json.dump(TREE, open("data/industry_trees/cyber.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(STORY, open("data/industry_trees/_story/cyber.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("已寫出 data/industry_trees/cyber.json 與 data/industry_trees/_story/cyber.json")
elif "--write" in sys.argv:
    print("查核沒過,沒有寫檔")
