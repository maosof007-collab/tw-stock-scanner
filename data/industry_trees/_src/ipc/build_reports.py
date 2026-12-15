"""工業電腦 18 檔「營收是怎麼組成的」:一家一份報告 + 把占比寫進族群頁的查證欄。
讀 research_A/B/C.json(人工查證,✓=開過原文、?=只看到摘要)+ 本機月營收 data/_rev_history.csv。
產出:
  data/research_articles/art_20261215_1900_<代號>.md   → /研究文章、/族群儀表板?g=工業電腦、/個股戰情室 都會列出來
  data/theme_purity.json 的「工業電腦」
重跑會覆寫自己產的這 18 份(檔名固定),不會動到別的文章和別的族群。
用法:python -X utf8 data/industry_trees/_src/ipc/build_reports.py
"""
import json
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
ART = ROOT / "data" / "research_articles"
PUR = ROOT / "data" / "theme_purity.json"
KEY = "工業電腦"
STAMP, DATE = "20261215_1900", "2026-12-15 19:00"
SEG = {"2395": "板卡與系統", "6414": "板卡與系統", "6166": "板卡與系統", "8234": "板卡與系統", "3022": "板卡與系統", "3088": "板卡與系統",
       "6579": "板卡與系統", "2397": "板卡與系統", "8050": "板卡與系統", "3479": "板卡與系統", "6922": "板卡與系統",
       "6245": "網安設備平台", "6416": "網安設備平台", "3564": "網安設備平台",
       "3005": "強固電腦與 POS", "3416": "強固電腦與 POS", "8114": "強固電腦與 POS", "6206": "強固電腦與 POS"}
NAME = {"2395": "研華", "6414": "樺漢", "6166": "凌華", "8234": "新漢", "3022": "威強電", "3088": "艾訊", "6579": "研揚", "2397": "友通", "8050": "廣積",
        "3479": "安勤", "6922": "宸曜", "6245": "立端", "6416": "瑞祺電通", "3564": "其陽", "3005": "神基", "3416": "融程電", "8114": "振樺電", "6206": "飛捷"}
ORDER = list(SEG)
# 族群頁「查證重點」:跨公司比較,數字都在各家報告裡有期間和來源
FINDINGS = [
    "每一檔都有一份「營收是怎麼組成的」報告,在本頁下方的文章區和 /研究文章。",
    "網安占營收:其陽 86%(2025 前三季)、立端 70%、瑞祺電通 66%(2026 前三季)。板卡系統那幾家沒有一家給網安純占比,只有「網通」:廣積 51.6%(2026 上半年)、新漢 33%、威強電 25%、艾訊約 8%,不能當網安用。",
    "AI 占營收(各家口徑不同,不能直接比):宸曜 AI 邊緣約 41–42%、研華高階邊緣 AI 24.5%(2026 前三季)、研揚 23%(2026 前 10 月)、立端 AI 相關 15%;艾訊的 15% 是 2026 年預期,不是實績。",
    "名字是工業電腦、但一大半不是的:神基約一半是機構件和航太扣件;樺漢 42.6% 是智慧工廠與廠務(帆宣);振樺電 79% 是瑞傳的嵌入式代工,POS 和 Kiosk 只有 21%(2025 前三季)。",
    "客戶集中:立端有三家客戶各超過一成、合計 37.6%(2025 年報,只有代號);研華、友通沒有單一客戶到一成。瑞祺電通、其陽的客戶集中度沒查到。",
    "PQC:立端有公司自己的說法(2026-11-17 發表的 NCA-1253 可整合到抗量子架構,我們開的是優分析的轉述,不是新聞稿);瑞祺電通、其陽還是只有媒體推論。六家都沒有 PQC 營收。",
    "來源限制:只有研華、友通、立端開到公司財報;其他多半是第三方整理的法說摘要(富果、優分析等),正式引用前要對公司簡報。其陽、振樺電的法說在 12/18,最新占比只到 2025 前三季。",
]
EMPTY = ("", "未揭露", "未查到", "無", "未查證", "None", "none", "null")


def flag(m) -> str:
    return "●" if str(m or "").strip().startswith("✓") else "?"


def cell(x) -> str:
    return str(x if x is not None else "").replace("|", "/").replace("\n", " ").strip()


def short(x) -> str:
    """族群頁那一欄用的短版:拿掉括號裡的補充說明。"""
    import re
    return re.sub(r"[((][^(())]*[))]", "", cell(x)).strip()


def has(x) -> bool:
    return str(x or "").strip() not in EMPTY


def load() -> dict:
    out = {}
    for f in sorted(HERE.glob("research_*.json")):
        for c in json.loads(f.read_text(encoding="utf-8")).get("companies", []):
            out[str(c.get("code", "")).strip()] = c
    return out


def rev_block(code: str, R: pd.DataFrame) -> tuple[str, str]:
    """本機月營收:近 13 個月表 + 今年累計。回傳 (markdown, 一句話)。_rev_history 的 rev 單位是千元。"""
    x = R[R.code == code].sort_values("ym")
    if x.empty:
        return "本機沒有這一檔的月營收。", ""
    t = x.tail(13)
    lines = ["| 月份 | 營收(億元) | 年增 |", "|---|---|---|"]
    for r in t.itertuples():
        lines.append(f"| {r.ym} | {r.rev / 1e5:.2f} | {r.yoy:+.1f}% |" if pd.notna(r.yoy) else f"| {r.ym} | {r.rev / 1e5:.2f} | — |")
    last = x.ym.max()
    y, m = last[:4], last[5:]
    cur = x[(x.ym >= f"{y}-01") & (x.ym <= last)].rev.sum()
    prv = x[(x.ym >= f"{int(y) - 1}-01") & (x.ym <= f"{int(y) - 1}-{m}")].rev.sum()
    one = f"{y} 年 1–{int(m)} 月累計 {cur / 1e5:.1f} 億元" + (f",比去年同期 {(cur / prv - 1) * 100:+.1f}%" if prv > 0 else "")
    return "\n".join(lines) + f"\n\n{one}。(公司每月公告的合併營收)", one


def mix_table(rows: list, head: str) -> str:
    rows = [r for r in (rows or []) if isinstance(r, dict) and has(r.get("item"))]
    if not rows:
        return "沒查到公司揭露的數字。"
    out = [f"| {head} | 占比 | 期間 | 查證 |", "|---|---|---|---|"]
    for r in rows:
        out.append(f"| {cell(r.get('item'))} | {cell(r.get('pct')) or '未揭露'} | {cell(r.get('period'))} | {flag(r.get('mark'))} |")
    return "\n".join(out)


# 族群頁那一欄:自動挑的句子不好讀的,手寫(數字都在該檔報告裡)
SHARE_FIX = {
    "3416": ("其他(含國防) 51%、倉儲物流 20%、醫療 15%(2026 年目標,不是實績)", "●"),
    "6206": ("沒有公司口徑的產品別;地區:美洲 50%、歐非 40%、亞太 10%(2025 全年)", "?"),
}


def top_mix(c: dict) -> tuple[str, str]:
    """族群頁查證欄用的一句話:依序看產品別、應用別、地區別,先用「開過原文(✓)且有數字」的那一組;都沒有才用只看到摘要的。取前三項。"""
    code = str(c.get("code", "")).strip()
    if code in SHARE_FIX:
        return SHARE_FIX[code]
    for only_ok in (True, False):
        for k in ("product_mix", "application_mix", "region_mix"):
            rows = [r for r in (c.get(k) or []) if isinstance(r, dict) and has(r.get("item")) and has(r.get("pct")) and any(ch.isdigit() for ch in str(r.get("pct")))
                    and (flag(r.get("mark")) == "●" or not only_ok)]
            if len(rows) >= 2:
                per = cell(rows[0].get("period"))
                txt = "、".join(f"{short(r['item'])} {short(r['pct'])}" for r in rows[:3]) + (f"({short(per)})" if per else "")
                return txt[:90], "●" if only_ok else "?"
    return "占比沒查到", "?"


def report(code: str, c: dict, R: pd.DataFrame) -> str:
    name = NAME[code]
    rev_md, rev_one = rev_block(code, R)
    share, fl = top_mix(c)
    L = [f"# {name}({code})營收是怎麼組成的", "",
         f"**一句話**:{cell(c.get('main_business')) or '主業說明沒查到'}", "",
         f"- 族群分段:{SEG[code]}(工業電腦族群,分段是我照主業歸的)",
         f"- 占比重點:{share} {fl}",
         f"- {rev_one}" if rev_one else "- 本機沒有月營收",
         "- 標記:● = 開過原文讀到的;? = 只看到搜尋摘要或媒體轉述,沒開到原文", ""]
    L += ["## 產品別", mix_table(c.get("product_mix"), "產品"), ""]
    L += ["## 應用/產業別", mix_table(c.get("application_mix"), "應用"), ""]
    L += ["## 地區別", mix_table(c.get("region_mix"), "地區"), ""]
    L += ["## 客戶", cell(c.get("customers")) if has(c.get("customers")) else "沒查到公司揭露的客戶集中度。", ""]
    th = [t for t in (c.get("theme_share") or []) if isinstance(t, dict) and has(t.get("says"))]
    L += ["## 跟題材有關的占比"]
    L += [f"- **{cell(t.get('theme'))}**:{cell(t.get('says'))}" + (f"({cell(t.get('period'))})" if has(t.get("period")) else "") + f" {flag(t.get('mark'))}" for t in th] or ["沒查到公司講過具體數字。"]
    L += ["", "## 工業電腦以外的業務", cell(c.get("non_ipc")) if has(c.get("non_ipc")) else "沒有,或沒查到。", ""]
    L += ["## 月營收(本機資料)", rev_md, ""]
    rc = [r for r in (c.get("recent") or []) if isinstance(r, dict) and has(r.get("what"))]
    L += ["## 最近的營運重點"]
    L += [f"- {cell(r.get('date'))}:{cell(r.get('what'))} {flag(r.get('mark'))}" for r in rc] or ["沒查到。"]
    nf = [cell(x) for x in (c.get("not_found") or []) if has(x)]
    L += ["", "## 沒查到的"] + ([f"- {x}" for x in nf] or ["- (查證的人沒有列)"])
    src = [s for s in (c.get("sources") or []) if isinstance(s, dict) and has(s.get("url"))]
    L += ["", "## 來源"] + [f"- {'●' if s.get('opened') else '?'} {cell(s.get('date'))} {cell(s.get('says'))} <{cell(s.get('url'))}>" for s in src]
    L += ["", "---", "這份是占比整理,不是買賣建議。數字以公司年報、法說為準;標 ? 的要再對原文。"]
    return "\n".join(L)


def main() -> None:
    C = load()
    R = pd.read_csv(ROOT / "data" / "_rev_history.csv", dtype={"code": str})
    ART.mkdir(parents=True, exist_ok=True)
    stocks, done, miss = {}, [], []
    for code in ORDER:
        c = C.get(code)
        if not c:
            miss.append(code)
            continue
        body = report(code, c, R)
        title = body.splitlines()[0].lstrip("# ")
        head = f"<!--meta\ntitle: {title}\ncode: {code}\nname: {NAME[code]}\nmode: 營收占比\ndate: {DATE}\n-->\n\n"
        (ART / f"art_{STAMP}_{code}.md").write_text(head + body, encoding="utf-8")
        share, fl = top_mix(c)
        stocks[code] = dict(name=NAME[code], seg=SEG[code], role=cell(c.get("main_business"))[:80], share=share, flag=fl,
                            main_biz=cell(c.get("main_business")), sources=[s.get("url") for s in (c.get("sources") or []) if isinstance(s, dict) and s.get("url")][:6])
        done.append(code)
    P = json.loads(PUR.read_text(encoding="utf-8"))
    old = dict(P.get(KEY, {}), findings=FINDINGS)
    P[KEY] = dict(label="營收組成(前三項)", updated="2026-12-15", source="data/industry_trees/_src/ipc/research_*.json(2026-12-15 查證);每檔有一份報告在 /研究文章",
                  stocks={**old.get("stocks", {}), **stocks}, **{k: old[k] for k in ("findings", "policy", "policy_title") if k in old})
    PUR.write_text(json.dumps(P, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"報告 {len(done)} 份:{' '.join(done)}")
    print("還沒有查證資料的:", " ".join(f"{m}{NAME[m]}" for m in miss) or "無")


if __name__ == "__main__":
    main()
