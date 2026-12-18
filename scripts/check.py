"""tw_backtest 守則檢查 — 把 CLAUDE.md 的鐵律變成會失敗的檢查。

用法:python scripts\\check.py
回傳碼 0 = 全過;1 = 有違規。

datetime.now() 這條採「棘輪」:既有的舊用法記在 NOW_BASELINE,只擋新增的;
修掉舊的之後把數字調低(檢查會提示),只能往下不能往上。
"""
import ast
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY_DIRS = [ROOT, ROOT / "pages", ROOT / "views", ROOT / "strategies", ROOT / "scripts"]

# 雲端(Streamlit Cloud / GitHub Action)跑在 UTC,這些呼叫會差 8 小時 → 用 twtime.now_tw()
_NOW_OWNERS = {"datetime", "date", "dt.datetime", "dt.date",
               "datetime.datetime", "datetime.date", "pd.Timestamp"}
# 2026-11-03 盤點時就存在的舊用法(檔名 → 處數)。只准減少,不准增加
NOW_BASELINE = {
    "analyze_news.py": 2, "auto_refresh.py": 2, "auto_update.py": 3,
    "backtest_news_daytrade_930.py": 1, "confidence_score.py": 1, "data_provider.py": 2,
    "disposal.py": 1, "download_all_tw_stocks.py": 1, "download_tw_stocks.py": 1,
    "news_trend.py": 1, "nova_trade.py": 1, "1_今日選股.py": 1, "6_績效追蹤.py": 5,
    "9_研究報告瀏覽器.py": 1, "portfolio.py": 5, "report_db.py": 1, "scan_signals.py": 4,
}
# public repo:這些檔案絕不能被 git 追蹤
SECRET_PATTERNS = [r"(^|/)config\.json$", r"(^|/)secrets\.toml$", r"credentials", r"\.env$"]

errors: list[str] = []
notes: list[str] = []


def _py_files():
    for d in PY_DIRS:
        if d.exists():
            yield from sorted(d.glob("*.py"))


def _parse(p: Path):
    src = p.read_text(encoding="utf-8-sig")
    try:
        return src, ast.parse(src)
    except SyntaxError as e:
        errors.append(f"[語法] {p.relative_to(ROOT)}:{e.lineno} {e.msg}")
        return src, None


def check_python():
    """語法、datetime.now() 棘輪、Styler.applymap(雲端新版 pandas 已移除)。"""
    for p in _py_files():
        src, tree = _parse(p)
        if tree is None:
            continue
        name = p.name
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute) and node.attr == "applymap":
                errors.append(f"[pandas] {p.relative_to(ROOT)}:{node.lineno} .applymap 雲端已移除 — 改用 .map")
        if name == "twtime.py":
            continue
        # 帶參數的 datetime.now(TW_TZ) 是對的,只算無參數呼叫
        calls = {id(n.func) for n in ast.walk(tree) if isinstance(n, ast.Call) and not n.args and not n.keywords}
        now_hits = [n.lineno for n in ast.walk(tree)
                    if isinstance(n, ast.Attribute) and id(n) in calls
                    and n.attr in ("now", "today") and ast.unparse(n.value) in _NOW_OWNERS]
        allowed = NOW_BASELINE.get(name, 0)
        if len(now_hits) > allowed:
            lines = ",".join(map(str, sorted(now_hits)))
            errors.append(f"[時區] {p.relative_to(ROOT)} 第 {lines} 行用了 datetime.now()/date.today()"
                          f"(基準 {allowed} 處)— 改用 twtime.now_tw(),雲端是 UTC 會差 8 小時")
        elif len(now_hits) < allowed:
            notes.append(f"[時區] {name} 已降到 {len(now_hits)} 處,把 NOW_BASELINE 改小鎖住進度")


_KEYISH = re.compile(r"^_(mtime|mt|ver|version|stamp|key|ts|tick|sig)$")


def check_cache_key_underscore():
    """st.cache_data 的參數若以底線開頭,Streamlit 會把它排除在快取鍵外。
    拿 `_mtime` 當「檔案更新就重讀」的鍵=完全無效,快取鎖死到 ttl 到期
    (2026-11-12:斷頭雷達/強勢資金/新面孔雷達 三頁四處,資料更新了畫面還是舊的)。"""
    for p in _py_files():
        _, tree = _parse(p)
        if tree is None:
            continue
        for fn in ast.walk(tree):
            if not isinstance(fn, ast.FunctionDef):
                continue
            if not any("cache_data" in ast.unparse(d) or "cache_resource" in ast.unparse(d)
                       for d in fn.decorator_list):
                continue
            for a in fn.args.args + fn.args.kwonlyargs:
                ann = ast.unparse(a.annotation) if a.annotation else ""
                if a.arg.startswith("_") and (_KEYISH.match(a.arg) or ann in ("float", "int", "str")):
                    errors.append(f"[快取鍵] {p.relative_to(ROOT)}:{fn.lineno} {fn.name}({a.arg}) "
                                  f"— 底線開頭的參數不會進快取鍵,檔案更新也不會重讀;把底線拿掉")


def check_bat_git_add():
    """bat 的 git add 不可用 glob pathspec:檔案沒產生時整行 fatal,其他 pattern 一起失效。"""
    for p in sorted(ROOT.glob("*.bat")):
        raw = p.read_bytes()
        text = raw.decode("utf-8", errors="ignore") if raw.startswith(b"\xef\xbb\xbf") else raw.decode("cp950", errors="ignore")
        for i, line in enumerate(text.splitlines(), 1):
            m = re.search(r"\bgit\s+add\b(.*)", line, re.I)
            if m and re.search(r"[*?]", m.group(1).split(">")[0]):
                errors.append(f"[bat] {p.name}:{i} git add 用了萬用字元 — 改用目錄層級 git add -A <dir>")
            # 沒 commit 的程式改動會讓 pull --rebase 直接停,後面的 push 天天被拒(2026-10-27 四天、2026-11-17 一週)
            if (not line.lstrip().lower().startswith("rem") and re.search(r"\bgit\s+pull\b.*--rebase", line, re.I)
                    and "--autostash" not in line):
                errors.append(f"[bat] {p.name}:{i} git pull --rebase 沒加 --autostash — 有未 commit 的改動時排程的 push 會整個卡住")


def check_gate_order():
    """登入門必須在 st.navigation 之後、nav.run() 之前;放前面會退回 pages/ 舊路由繞過登入。"""
    src = (ROOT / "app.py").read_text(encoding="utf-8-sig")
    tree = ast.parse(src)
    line = {}
    for n in ast.walk(tree):
        if isinstance(n, ast.Call):
            f = ast.unparse(n.func)
            if f in ("st.navigation", "require_login", "nav.run") and f not in line:
                line[f] = n.lineno
    if "require_login" not in line:
        errors.append("[登入門] app.py 沒有呼叫 require_login()")
    elif not (line.get("st.navigation", 0) < line["require_login"] < line.get("nav.run", 10**9)):
        errors.append(f"[登入門] app.py 的 require_login() 在第 {line['require_login']} 行,"
                      f"必須介於 st.navigation(第 {line.get('st.navigation')} 行)與 nav.run() 之間")


def check_pages_registered():
    """pages/ 每個檔案都要掛進 app.py 的 st.navigation,也要寫進 docs/FEATURE_MAP.md。"""
    app = (ROOT / "app.py").read_text(encoding="utf-8-sig")
    fmap_path = ROOT / "docs" / "FEATURE_MAP.md"
    fmap = fmap_path.read_text(encoding="utf-8-sig") if fmap_path.exists() else ""
    for p in sorted((ROOT / "pages").glob("*.py")):
        stem = p.stem
        url = stem.split("_", 1)[1] if "_" in stem and stem.split("_", 1)[0].isdigit() else stem
        if f'"{p.name}"' not in app:
            errors.append(f"[路由] pages/{p.name} 沒掛進 app.py 的 st.navigation(會變成孤兒頁)")
        if f"`/{url}`" not in fmap:
            errors.append(f"[Feature Map] /{url} 沒寫進 docs/FEATURE_MAP.md")


def check_tree_codes():
    """產業樹(data/industry_trees/*.json)的代號與名稱要跟 stock_list.csv 一致(家規:代號必先查證)。"""
    tdir, sl_path = ROOT / "data" / "industry_trees", ROOT / "data" / "stock_list.csv"
    if not tdir.exists() or not sl_path.exists():
        return
    import csv
    import json
    with open(sl_path, encoding="utf-8-sig", newline="") as fh:
        names = {r["code"]: r["name"] for r in csv.DictReader(fh)}
    for p in sorted(tdir.glob("*.json")):
        try:
            t = json.loads(p.read_text(encoding="utf-8"))
        except ValueError as e:
            errors.append(f"[產業樹] {p.name} 不是合法 JSON:{e}")
            continue
        for key in ("trunk", "branches"):
            for seg in t.get(key, []):
                for m in seg.get("members", []):
                    code, name = str(m[0]), m[1]
                    if code not in names:
                        errors.append(f"[產業樹] {p.name}:{code} {name} 不在 stock_list.csv")
                    elif names[code] != name:
                        errors.append(f"[產業樹] {p.name}:{code} 寫成「{name}」,股票清單是「{names[code]}」")
                    if len(m) < 4 or m[3] not in ("✓", "?"):
                        errors.append(f"[產業樹] {p.name}:{code} {name} 沒標 ✓ 或 ?(查證狀態必填)")
        mp = t.get("map")
        if mp:      # 神經圖(tree_map.py):每條客戶連結都要指到樹上的成員與存在的陣營,並標等級與查證狀態
            mem = {str(m[0]) for key in ("trunk", "branches") for seg in t.get(key, []) for m in seg.get("members", [])}
            camps = {c.get("id") for c in mp.get("camps", [])}
            placed = {str(c) for r in mp.get("rows", []) for n in r.get("nodes", []) for c in n.get("members", [])}
            for c in sorted(placed - mem):
                errors.append(f"[神經圖] {p.name}:節點裡的 {c} 不在樹幹成員裡")
            for c in sorted(mem - placed):
                errors.append(f"[神經圖] {p.name}:{c} 沒有放進任何節點(圖上會看不到)")
            for i, l in enumerate(mp.get("links", []), 1):
                if str(l.get("code")) not in mem or l.get("camp") not in camps:
                    errors.append(f"[神經圖] {p.name}:連結 #{i} {l.get('code')}→{l.get('camp')} 指到不存在的成員或陣營")
                if l.get("grade") not in ("A", "B", "C") or l.get("flag") not in ("✓", "?"):
                    errors.append(f"[神經圖] {p.name}:連結 #{i} {l.get('code')}→{l.get('camp')} 沒標等級(A/B/C)或查證狀態(✓/?)")


def check_no_secrets_tracked():
    """public repo:金鑰檔不可被 git 追蹤。"""
    try:
        out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True,
                             text=True, encoding="utf-8", check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        notes.append("[金鑰] 無法執行 git ls-files,略過")
        return
    for f in out.splitlines():
        if f.endswith(".example.json"):
            continue
        if any(re.search(pat, f, re.I) for pat in SECRET_PATTERNS):
            errors.append(f"[金鑰] {f} 被 git 追蹤了 — public repo,立刻 git rm --cached 並換金鑰")


def check_poster_index():
    """總覽要跟 data/papers 同步:資料夾裡每一份海報/報紙都要在最新的總覽裡有連結。
    (2026-11-16:總覽靠手寫清單,新海報沒列進去,使用者以為東西不見了。)"""
    sys.path.insert(0, str(ROOT))
    import report_store
    allp = report_store.papers()                       # 平放資料夾+三層資料夾 data/library
    idx = sorted((p for p in allp if p.name.startswith("總覽_")), key=lambda p: p.name)
    if not idx:
        return
    if len(idx) > 1:
        errors.append(f"[海報總覽] 有 {len(idx)} 份總覽,只能留最新一份")
    from urllib.parse import unquote
    links = set(re.findall(r'href="\./([^"]+)"', idx[-1].read_text(encoding="utf-8", errors="ignore")))
    linked = {unquote(h).split("/")[-1] for h in links}
    miss = [f.name for f in allp if not f.name.startswith("總覽") and f.name not in linked]
    if miss:
        errors.append(f"[海報總覽] {len(miss)} 份不在總覽裡(例:{miss[0]})— 跑 python -X utf8 make_poster_index.py")
    # 連結要點得開(2026-11-16:總覽的連結在 app 裡點下去是 Page not found,我只看了「有畫出來」沒去點)
    dead = sorted({unquote(h) for h in links if not (idx[-1].parent / unquote(h)).exists()})
    if dead:
        errors.append(f"[海報總覽] {len(dead)} 個連結指到不存在的檔案(例:{dead[0]})")
    page = (ROOT / "pages" / "33_財經報.py").read_text(encoding="utf-8")
    if "_with_links(" not in page or "_pv_back" not in page:
        errors.append("[海報總覽] pages/33_財經報.py 沒有把相對連結接起來(_with_links)——"
                      "srcdoc iframe 裡的 ./xxx.html 會被當成 app 網址,點了是 Page not found")


def check_report_sectors():
    """報告庫:theme_groups 的每個族群都要列進 report_store.SECTORS(哪個大類)。
    沒列的會被悄悄歸到「傳產與內需」,報告寫進錯的資料夾、當晚就被 git add -A data 帶上去。"""
    try:
        sys.path.insert(0, str(ROOT))
        import report_store
        import theme_groups
        listed = {g for gs in report_store.SECTORS.values() for g in gs}
        miss = [g for g in theme_groups.THEME_GROUPS if g not in listed]
        if miss:
            errors.append(f"[報告庫] {len(miss)} 個族群沒列進 report_store.SECTORS(會被歸到傳產與內需):{'、'.join(miss)}")
    except Exception as e:
        errors.append(f"[報告庫] 大類檢查跑不起來:{e!r}")


def check_trailing_stop():
    """移動停利要真的會觸發:100 漲到 150 再跌回 105,停損必須已抬高、105 必須算跌破。
    (2026-11-17:停損每天用當日收盤重算,賺過又跌回來永遠不觸發,我的ETF 16 次出場 0 次停利。)"""
    try:
        import pandas as pd
        sys.path.insert(0, str(ROOT))
        import weekly_review as wr
        c = [100] * 20 + [100 + i * 2.5 for i in range(1, 21)] + [150 - i * 1.5 for i in range(1, 31)] + [105] * 10
        idx = pd.bdate_range("2026-01-01", periods=len(c))
        px = pd.DataFrame({"High": [x + 1 for x in c], "Low": [x - 1 for x in c], "Close": c}, index=idx)
        old, wr._px = wr._px, (lambda code: px)
        try:
            s = wr.stop_suggestion("X", 100.0, str(idx[19].date()))
        finally:
            wr._px = old
        if not s.get("建議") or s["建議"] <= 105:
            errors.append(f"[移動停利] 漲 50% 跌回 +5% 仍未觸發(停損 {s.get('建議')})— weekly_review.stop_suggestion 要從進場日逐日走")
    except Exception as e:
        errors.append(f"[移動停利] 檢查跑不起來:{e!r}")
    try:                                   # 進場日不能比改組日誌的「連續持有起點」晚(被重選洗掉)
        import my_etf
        d = my_etf.load()
        late = [c["code"] for c in d.get("constituents", []) if c.get("code") not in (None, "CASH")
                and (my_etf._held_since(c["code"], d.get("log", [])) or "") < str(c.get("entry_date") or "")
                and my_etf._held_since(c["code"], d.get("log", []))]
        if late:
            errors.append(f"[移動停利] 我的ETF 進場日晚於日誌的實際進場日:{late}— 跑 python -X utf8 -c \"import my_etf;my_etf.backfill_entries()\"")
    except Exception as e:
        errors.append(f"[移動停利] 進場日檢查跑不起來:{e!r}")
    src = (ROOT / "my_etf.py").read_text(encoding="utf-8")
    if 'c.get("entry_date"))' not in src:
        errors.append("[移動停利] my_etf.positions_table 沒把進場日傳給 stop_suggestion,停利會退回不會觸發的舊算法")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    check_python()
    check_cache_key_underscore()
    check_bat_git_add()
    check_gate_order()
    check_pages_registered()
    check_tree_codes()
    check_no_secrets_tracked()
    check_poster_index()
    check_report_sectors()
    check_trailing_stop()
    for n in notes:
        print("  · " + n)
    if errors:
        print("✗ 守則檢查失敗:")
        for e in dict.fromkeys(errors):
            print("  " + e)
        return 1
    print("✓ 守則檢查通過")
    return 0


if __name__ == "__main__":
    sys.exit(main())
