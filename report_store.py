# -*- coding: utf-8 -*-
"""報告庫:三層資料夾(大類 → 族群 → 個股)的唯一入口。

    data/library/
      <大類>/<族群>/_族群專刊/            族群層級的報紙、海報、產業比較文章
      <大類>/<族群>/<代號>_<名稱>/         這檔的文章、海報、論點卡.json、每月數字.csv、對答案.json
      大盤與每日/<類型>/<YYYY-MM>/        晨報、大盤解析、資金流向、ETF 日檢、週檢視(按月)
      大盤與每日/專題/                    跨產業的專題海報
      總覽_<日期>.html                    海報總覽(掃整棵樹自動產生)

檔名不變,只換資料夾;所以「找檔」一律用檔名(find_article / find_paper),不要自己拼路徑。
搬移前(data/library/.migrated 不存在)寫入仍進舊的平放資料夾,讀取兩邊都掃——
這樣程式可以先上線,搬檔那一步再由 scripts/migrate_reports.py 做。
族群名單只有一份:theme_groups.THEME_GROUPS(這裡不另外維護)。
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).parent
DATA = ROOT / "data"
TREE = DATA / "library"          # 不能叫 data/reports:那是上傳券商報告用的,而且被 .gitignore 忽略
ART_FLAT = DATA / "research_articles"
PAPER_FLAT = DATA / "papers"
MARK = TREE / ".migrated"

DAILY = "大盤與每日"
GROUP_DIR = "_族群專刊"
NO_GROUP = "_未分族群"
SECTORS = {
    "半導體": ["晶圓代工", "封測", "IC設計", "記憶體", "矽晶圓", "功率半導體", "半導體設備", "先進封裝設備",
            "玻璃基板TGV", "電子特化"],
    "電子零組件": ["ABF載板", "載板材料設備", "被動元件", "PCB", "光學鏡頭", "面板/電子紙", "連接器線束", "石英元件",
              "工業電腦"],
    "AI伺服器與電源": ["AI伺服器", "伺服器機殼滑軌", "散熱", "電源", "備援電池BBU", "AIDC基建資服", "重電", "電線電纜"],
    "光通訊網通": ["光通訊CPO", "網通", "低軌衛星", "資安", "PQC後量子密碼"],
    "傳產與內需": ["鋼鐵", "塑化(大宗)", "機器人自動化", "軍工航太", "離岸風電", "公共工程營造", "無人機"],
    "航運": ["貨櫃航運", "散裝航運", "航空"],
    "生技": ["生技新藥", "流感檢測疫苗"],
}
ORDER = list(SECTORS) + [DAILY]
# 不在任何族群的股票,用交易所產業別決定放哪個大類(放在 <大類>/_未分族群/)
SECTOR_OF_INDUSTRY = {
    "半導體業": "半導體",
    "電子零組件業": "電子零組件", "光電業": "電子零組件", "其他電子業": "電子零組件", "電子通路業": "電子零組件",
    "電腦及週邊設備業": "電子零組件",
    "通信網路業": "光通訊網通", "資訊服務業": "光通訊網通", "數位雲端": "光通訊網通",
    "航運業": "航運", "生技醫療業": "生技",
}
# 一檔在好幾個族群時,預設放 THEME_GROUPS 裡排最前面的那個;要改就寫在這裡
PRIMARY: dict[str, str] = {"8299": "記憶體"}
# 報紙/海報的刊名 → 族群(刊名本身就是族群名的不用寫)
PAPER_GROUP = {"CPO": "光通訊CPO", "LITE": "光通訊CPO", "ASIC": "IC設計", "TGV": "玻璃基板TGV", "AIPOWER": "電源",
               "機器人": "機器人自動化", "資安ETF": "資安"}
# 每天產生的文章類型 → 按月分資料夾
DAILY_MODES = {"晨報", "大盤解析", "資金流向", "ETF日檢", "週檢視"}


def _safe(s: str) -> str:
    return re.sub(r'[\\/:*?"<>|]', "_", str(s)).strip() or "_"


def migrated() -> bool:
    return MARK.exists()


@lru_cache(maxsize=1)
def _groups() -> dict:
    import theme_groups
    return theme_groups.THEME_GROUPS


@lru_cache(maxsize=1)
def _stocks() -> dict:
    import pandas as pd
    sl = pd.read_csv(DATA / "stock_list.csv", dtype=str, encoding="utf-8-sig")
    return {c: (str(n).replace("*", ""), str(i)) for c, n, i in zip(sl["code"], sl["name"], sl["sector"])}


def sector_of_group(group: str) -> str:
    for s, gs in SECTORS.items():
        if group in gs:
            return s
    return "傳產與內需"


def group_of(code: str) -> str | None:
    if code in PRIMARY:
        return PRIMARY[code]
    for g, codes in _groups().items():
        if code in codes:
            return g
    return None


def stock_rel(code: str) -> Path:
    """個股資料夾(相對 data/library):<大類>/<族群>/<代號>_<名稱>。"""
    if TREE.exists():                                           # 這檔已經有資料夾就沿用:族群名單順序或公司名稱改了,
        had = sorted(p for p in TREE.glob(f"*/*/{code}_*") if p.is_dir()) or \
            [p for p in TREE.glob(f"*/*/{code}") if p.is_dir()]   # 新檔案也不會跑去另一個資料夾(論點卡和舊報告會被拆開)
        if had:
            return had[0].relative_to(TREE)
    name, industry = _stocks().get(code, ("", ""))
    g = group_of(code)
    if g:
        base = Path(sector_of_group(g)) / _safe(g)
    else:
        base = Path(SECTOR_OF_INDUSTRY.get(industry, "傳產與內需")) / NO_GROUP
    return base / _safe(f"{code}_{name}" if name else code)


def stock_dir(code: str) -> Path:
    return TREE / stock_rel(code)


def group_rel(group: str) -> Path:
    return Path(sector_of_group(group)) / _safe(group) / GROUP_DIR


def place_article(code: str, name: str, mode: str, ymd: str) -> Path:
    """一篇文章該放哪(相對 data/library)。ymd=檔名裡的 YYYYMMDD。"""
    code, name, mode = (code or "").strip(), (name or "").strip(), (mode or "").strip()
    if name in _groups() and (mode == "產業比較" or code not in _stocks()):
        return group_rel(name)                                  # 族群層級的文章(名稱欄就是族群名)
    if code in _stocks():
        return stock_rel(code)
    if mode in DAILY_MODES:
        return Path(DAILY) / _safe(mode) / f"{ymd[:4]}-{ymd[4:6]}"
    return Path(DAILY) / _safe(mode or "未分類")


def place_paper(stem: str) -> Path:
    """一份報紙/海報該放哪(相對 data/library)。stem=不含 .html 的檔名。"""
    head = stem.rpartition("_")[0] or stem
    if head == "總覽":
        return Path(".")
    key = head[:-2] if head.endswith("海報") else head
    m = re.match(r"(\d{4})$", key)
    if m and m.group(1) in _stocks():
        return stock_rel(m.group(1))
    g = key if key in _groups() else PAPER_GROUP.get(key)
    if g:
        return group_rel(g)
    return Path(DAILY) / "專題"


def article_dir(code: str, name: str, mode: str, ymd: str) -> Path:
    """寫文章用:回傳要寫進去的資料夾(已建立)。還沒搬移時是舊的平放資料夾。"""
    d = TREE / place_article(code, name, mode, ymd) if migrated() else ART_FLAT
    d.mkdir(parents=True, exist_ok=True)
    return d


def paper_dir(stem: str) -> Path:
    """寫報紙/海報用:回傳要寫進去的資料夾(已建立)。"""
    d = TREE / place_paper(stem) if migrated() else PAPER_FLAT
    d.mkdir(parents=True, exist_ok=True)
    return d


def _scan(flat: Path, pattern: str) -> list[Path]:
    out = list(flat.glob(pattern)) if flat.exists() else []
    if TREE.exists():
        out += [p for p in TREE.rglob(pattern) if not p.name.startswith("_")]
    return out


def articles(pattern: str = "art_*.md") -> list[Path]:
    """所有文章(平放資料夾+三層資料夾)。pattern 只比對檔名。"""
    return _scan(ART_FLAT, pattern)


def papers(pattern: str = "*.html") -> list[Path]:
    """所有報紙/海報(平放資料夾+三層資料夾)。pattern 只比對檔名。"""
    return _scan(PAPER_FLAT, pattern)


def find_article(fname: str) -> Path | None:
    p = ART_FLAT / fname
    if p.exists():
        return p
    return next(iter(TREE.rglob(fname)), None) if TREE.exists() else None


def find_paper(fname: str) -> Path | None:
    p = PAPER_FLAT / fname
    if p.exists():
        return p
    return next(iter(TREE.rglob(fname)), None) if TREE.exists() else None


def rel_to_repo(p: Path) -> str:
    return p.resolve().relative_to(ROOT.resolve()).as_posix()


def cards() -> list[Path]:
    """所有論點卡(每檔一張,放在個股資料夾)。"""
    return sorted(TREE.rglob("論點卡.json")) if TREE.exists() else []


def overview() -> list[dict]:
    """給「報告庫」頁用:每個資料夾一列 {大類, 族群, 個股, 文章, 海報, 論點卡}。只掃三層資料夾。"""
    rows = []
    if not TREE.exists():
        return rows
    for d in sorted(p for p in TREE.rglob("*") if p.is_dir()):
        files = [f for f in d.iterdir() if f.is_file()]
        if not files:
            continue
        parts = d.relative_to(TREE).parts
        rows.append({"大類": parts[0], "族群": parts[1] if len(parts) > 1 else "",
                     "個股": parts[2] if len(parts) > 2 else "",
                     "文章": sum(f.suffix == ".md" for f in files),
                     "海報": sum(f.suffix == ".html" for f in files),
                     "論點卡": int(any(f.name == "論點卡.json" for f in files)), "路徑": d})
    rows.sort(key=lambda r: (ORDER.index(r["大類"]) if r["大類"] in ORDER else 99, r["族群"], r["個股"]))
    return rows
