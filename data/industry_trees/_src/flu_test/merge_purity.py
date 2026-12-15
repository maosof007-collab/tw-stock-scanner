"""把流感檢測查證(research.json)寫進 data/theme_purity.json 的「流感檢測疫苗」。重跑不會動到別的族群。
用法:python -X utf8 data/industry_trees/_src/flu_test/merge_purity.py
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
PUR = ROOT / "data" / "theme_purity.json"
KEY = "流感檢測疫苗"
R = json.loads((HERE / "research.json").read_text(encoding="utf-8"))
SRC = {str(c["code"]): [s["url"] for s in c.get("sources", [])] for c in R["companies"] if c["code"]}

# flag:●=開過原文、?=只看到摘要或查不到流感品項
S = {
    "1760": ("寶齡富錦", "檢測", "自有品牌「飛確」:專業用流感 A+B、三合一;家用流感+新冠三合一(公司稱台灣首張,2026-05 起藥局自費賣)", "診斷沒有單列,推估不到 15%", "●"),
    "6598": ("ABC-KY", "檢測", "瑞磁:20 項呼吸道分子檢測,2026-05 取得美國 FDA 許可;客戶是美國實驗室,吃美國流感季", "未揭露(面板含不含流感,原文沒列)", "●"),
    "4736": ("泰博", "檢測", "只確認有新冠快篩許可;流感快篩許可證或產品頁都沒查到", "血糖機與試片占 77.5%(2026 前三季,摘要)", "?"),
    "4142": ("國光生", "疫苗", "2026 公費流感疫苗最大供應商:315.8 萬劑,占 47.5%", "沒查占比", "●"),
    "4105": ("東洋", "疫苗", "2026 公費流感疫苗 60.7 萬劑(9.1%)+加強型 10.2 萬劑;是否自製沒查", "沒查占比", "●"),
    "6547": ("高端疫苗", "疫苗", "2026 公費流感疫苗 38.8 萬劑(5.8%);是否自製沒查", "沒查占比", "●"),
}
POLICY = [
    dict(item="目前疫情(疾管署,2026-12-15)", flag="●", fact="本季 8/30 那週就進入流行期、10 月初高峰(單週約 13.9 萬人次),12/1 宣布脫離流行期。最新第 49 週 88,122 人次、週減 4.8%。現在是秋季波結束、春節波(2027 春節 2/6)還沒起來的空檔。", source="https://www.mirrormedia.mg/story/20261215edi053"),
    dict(item="家用流感快篩開放", flag="●", fact="第一張家用流感+新冠三合一許可證是寶齡富錦(2025-12 公告),2026-05 月底起藥局自費販售。這是唯一正面的政策變化。", source="https://www.moneydj.com/kmdj/news/newsviewer.aspx?a=eb24da6e-e05e-4fd4-af74-c38e0aada6ea"),
    dict(item="快篩沒有公費,也沒有缺貨", flag="?", fact="沒查到流感快篩公費、健保給付或缺貨的消息;公費抗病毒藥對符合條件的人「不需快篩即可開立」,對診所快篩用量是不利的。(摘要)", source=""),
    dict(item="公費流感疫苗", flag="●", fact="2026 年採購 705 萬劑,首度納入加強型;2027-01-05 起加強型擴大到全國沒打過的 65 歲以上長者。", source="https://www.mirrormedia.mg/story/20261215edi053"),
    dict(item="海外", flag="?", fact="美國 CDC:流感活動持續上升、H1N1 為主(摘要)。疾管署說日韓已進入流感季、比往年早。瑞磁看的是美國這一邊。", source=""),
]
FINDINGS = [
    "上市櫃裡確認「真的有流感快篩」的只有寶齡富錦一家;診斷是它的小部門。",
    "寶齡富錦月營收每逢 2、5、8、11 月跳到 2.3–2.5 億,其他月 1.2–1.5 億,四年都一樣。這是每季入帳一次的節奏,不是流感;流感高峰的 9–10 月、1 月沒有比較高(2023–2026 本機月營收)。",
    "泰博被當成流感快篩股的根據很薄:只有新冠快篩許可,營收近八成是血糖機。",
    "媒體名單多半沿用新冠時期:瑞基講的是禽流感(動物用)、亞諾法只查到 2020 年新冠抗體、長興聚和台嘉碩查不到流感產品,都沒收。",
    "過去四次「疾管署宣布進入流行期」(2023-09、2024-12、2025-09、2026-09)前後,這六檔對 0050 的相對表現:宣布前 20 天平均輸 4.7 個百分點,宣布後 20 天平均 −0.5、只有 39% 贏 0050;寶齡富錦四次的後 20 天平均輸 6.0。樣本只有 23 筆。",
    "台塑生醫有流感快篩、也拿到日本許可,但沒有上市櫃。",
]
P = json.loads(PUR.read_text(encoding="utf-8"))
P[KEY] = dict(label="流感相關產品", updated=R.get("asof", "2026-12-15"), source="data/industry_trees/_src/flu_test/research.json(2026-12-15 查證)",
              stocks={c: dict(name=v[0], seg=v[1], role=v[2], share=v[3], flag=v[4], sources=SRC.get(c, [])) for c, v in S.items()},
              policy=POLICY, policy_title="疫情與政策現況", findings=FINDINGS)
PUR.write_text(json.dumps(P, ensure_ascii=False, indent=1), encoding="utf-8")
print(KEY, len(P[KEY]["stocks"]), "檔寫入", PUR)
