"""把 PQC 查證(research.json)寫進 data/theme_purity.json 的「PQC後量子密碼」。重跑不會動到別的族群。
用法:python -X utf8 data/industry_trees/_src/pqc/merge_purity.py
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
PUR = ROOT / "data" / "theme_purity.json"
KEY = "PQC後量子密碼"
R = json.loads((HERE / "research.json").read_text(encoding="utf-8"))
SRC = {str(c["code"]): [s["url"] for s in c.get("sources", [])] for c in R["companies"]}
MAIN = {str(c["code"]): c["main_business"] for c in R["companies"]}

# seg / role / share(=進度)/ flag:●=開過公司或原廠的原文、?=只看到媒體轉述或摘要
S = {
    "3529": ("安全 IP", "子公司熵碼的 PUF-PQC IP(ML-KEM、ML-DSA),新聞稿稱通過 NIST CAVP", "已發表產品;沒查到任何授權客戶", "●"),
    "5274": ("安全晶片", "AST1080 信任根晶片,新聞稿稱「PQC ready」", "2026-11-30 首次投片成功;沒有量產日", "●"),
    "4919": ("安全晶片", "M2354 安全 MCU 上的 ML-KEM、ML-DSA 軟體實作", "已發表;沒查到認證或客戶", "●"),
    "2344": ("安全晶片", "W77Q 安全快閃,用的是 LMS 簽章(不是 ML-KEM/ML-DSA)", "2024-03 起送樣;量產與客戶沒查到", "●"),
    "6590": ("HSM 與憑證軟體", "PQC-6000 HSM、憑證與金鑰管理、遷移盤點工具(2026-10 發表)", "媒體稱 4–5 家非金融客戶下單,沒有名稱、金額,未見出貨", "●"),
    "8272": ("HSM 與憑證軟體", "用既有 PKI、簽章軟體做 PQC 技術驗證", "開發中(公司新聞稿原文沒開到)", "?"),
    "7765": ("遷移顧問", "PQC 遷移顧問、後量子 WAF 服務;公司明講不做晶片與軟體", "2026-12 啟動 POC、2027 Q1 推出;公司說目前零營收", "●"),
}
NAME = {"3529": "力旺", "5274": "信驊", "4919": "新唐", "2344": "華邦電", "6590": "普鴻", "8272": "全景軟體", "7765": "中華資安"}

POLICY = [
    dict(item="美國 NSA 建議書(2026-12-02)", flag="?", fact="《Immediate Actions to Push Toward Post-Quantum》列六個可以馬上做的步驟(盤點、TLS 1.3 加混合金鑰交換…)。NSA 原文打不開,內容來自二手報導。", source="https://fonearena.com/blog/497942/nsa-post-quantum-cryptography-transition.html"),
    dict(item="美國政府與八家科技公司聯合聲明(2026-12-02)", flag="●", fact="ONCD、NSA、CISA 明講「目前不構成立即且廣泛的威脅」;Amazon、Apple、Google、Microsoft 等八家支持盡快採用 NIST 標準,沒有訂期限,也沒有點名任何供應商。", source="https://www.aljazeera.com/news/2026/12/3/tech-giants-urge-shift-to-post-quantum-encryption"),
    dict(item="美國時程(CNSA 2.0)", flag="?", fact="2027 起是國安系統「新採購」要符合,2030 前後汰換舊系統。不是「2027 全面強制」。(二手來源)", source="https://www.winbond.com/hq/about-winbond/news-and-events/news/2024_0327_winbond_pqc_secure"),
    dict(item="金管會金融業指引(2026-06-18)", flag="?", fact="2026–2027 建治理與密碼清冊、2027–2029 試辦、到 2035 完成高風險系統遷移。是參考指引,報導沒提罰則;中華資安說「還沒有法遵的驅動力」。", source="https://udn.com/news/story/7239/9575116"),
    dict(item="數發部遷移指引 1.0(2025-04)", flag="?", fact="給企業的參考流程(盤點加密資產、跟供應商確認),沒有訂政府機關的強制期限。(只看到摘要)", source=""),
]
FINDINGS = [
    "沒有任何一家查到「PQC 產品已出貨」。七檔裡六檔是有產品或服務的發表,一檔(全景軟體)只有媒體轉述。",
    "沒有任何一家揭露 PQC 占營收多少;這一欄寫的是進度,不是占比。",
    "媒體名單上但查不到自家 PQC 產品的,沒有收進來:旺宏、達發、瑞祺、其陽、智邦、中磊、啟碁、智易、安碁、零壹。",
    "立端(6245)後來查到公司自己的說法:2026-11-17 發表的 NCA-1253 可整合到 PQC 與 QKD 的抗量子架構(優分析 12-07 轉述,不是新聞稿)。是「硬體平台可以搭」,不是自家 PQC 產品,所以還是沒收;它在「工業電腦」和「資安」。",
    "金寶(2312)12/04 漲停是量子電腦硬體(入股 SEEQC),跟後量子密碼是兩回事。",
    "通寶(7913,興櫃)公告 PQC 主控晶片給美系客戶實測,本機沒有它的價格檔,所以沒列進成員。",
]

P = json.loads(PUR.read_text(encoding="utf-8"))
P[KEY] = dict(label="PQC 進度", updated=R.get("asof", "2026-12-15"), source="data/industry_trees/_src/pqc/research.json(2026-12-15 查證)",
              stocks={c: dict(name=NAME[c], seg=v[0], role=v[1], share=v[2], flag=v[3], main_biz=MAIN.get(c, ""), sources=SRC.get(c, [])) for c, v in S.items()},
              policy=POLICY, policy_title="政策與時程(美國、台灣)", findings=FINDINGS)
PUR.write_text(json.dumps(P, ensure_ascii=False, indent=1), encoding="utf-8")
print(KEY, len(P[KEY]["stocks"]), "檔寫入", PUR)
