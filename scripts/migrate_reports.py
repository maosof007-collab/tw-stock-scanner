# -*- coding: utf-8 -*-
"""把 data/research_articles 和 data/papers 的舊檔搬進三層資料夾 data/library。

    python -X utf8 scripts/migrate_reports.py            只列對照表(不搬),寫到 data/library/_搬移對照表.csv
    python -X utf8 scripts/migrate_reports.py --apply    真的搬(git 追蹤的用 git mv),搬完建 .migrated、重產總覽

規則全在 report_store.place_article / place_paper;這支只負責照規則搬。
檔名不變;img/ 圖檔資料夾不搬(文章裡用相對路徑 img/xxx.png 引用)。
搬完要重開 app(模組不會自動重載),而且程式要跟搬移同一個 commit 推上去,雲端才不會找不到檔。
"""
import csv
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import report_store as rs  # noqa: E402


def _meta(p: Path) -> dict:
    m = {"code": "", "name": "", "mode": ""}
    try:
        head = p.read_text(encoding="utf-8", errors="ignore")[:600]
        if head.startswith("<!--meta"):
            for ln in head.split("-->")[0].splitlines()[1:]:
                if ":" in ln:
                    k, v = ln.split(":", 1)
                    if k.strip() in m:
                        m[k.strip()] = v.strip()
    except OSError:
        pass
    return m


def plan() -> list[dict]:
    rows = []
    for p in sorted(rs.ART_FLAT.glob("art_*.md")):
        m = _meta(p)
        ymd = (re.match(r"art_(\d{8})", p.name) or [None, "00000000"])[1]
        rel = rs.place_article(m["code"], m["name"], m["mode"], ymd)
        rows.append(dict(種類="文章", 檔名=p.name, 類型=m["mode"], 代號=m["code"], 從=p, 到=rs.TREE / rel / p.name,
                         資料夾=rel.as_posix()))
    for p in sorted(rs.PAPER_FLAT.glob("*.html")):
        rel = rs.place_paper(p.stem)
        rows.append(dict(種類="海報" if "海報" in p.stem else ("總覽" if p.stem.startswith("總覽") else "報紙"),
                         檔名=p.name, 類型="", 代號=p.stem.split("_")[0], 從=p, 到=rs.TREE / rel / p.name,
                         資料夾=rel.as_posix()))
    return rows


def main() -> int:
    apply = sys.argv[1:] == ["--apply"]
    if sys.argv[1:] and not apply:
        print("只接受 --apply(真的搬)或不帶參數(只列對照表)。沒有動任何檔。")
        return 2
    rows = plan()
    names = [r["檔名"] for r in rows]
    dup = {n for n in names if names.count(n) > 1}
    clash = [r for r in rows if r["到"].exists()]
    rs.TREE.mkdir(parents=True, exist_ok=True)
    out = rs.TREE / "_搬移對照表.csv"
    with out.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["種類", "檔名", "類型", "代號", "搬到 data/library/…"])
        for r in rows:
            w.writerow([r["種類"], r["檔名"], r["類型"], r["代號"], r["資料夾"]])
    by = {}
    for r in rows:
        k = (r["資料夾"].split("/")[0], r["種類"])
        by[k] = by.get(k, 0) + 1
    print(f"共 {len(rows)} 檔;對照表:{out}")
    for (sec, kind), n in sorted(by.items()):
        print(f"  {sec:<10} {kind} {n}")
    print(f"資料夾數:{len({r['資料夾'] for r in rows})};檔名重複:{len(dup)};目的地已有同名檔:{len(clash)}")
    if dup or clash:
        print("有重複或衝突,不搬。", sorted(dup)[:5], [r["檔名"] for r in clash[:5]])
        return 1
    if not apply:
        print("(只列表,沒有搬。要搬:python -X utf8 scripts/migrate_reports.py --apply)")
        return 0
    tracked = set(subprocess.run(["git", "-c", "core.quotepath=false", "ls-files", "data/research_articles", "data/papers"],
                                 cwd=ROOT, capture_output=True, text=True, encoding="utf-8").stdout.splitlines())
    moved = 0
    for r in rows:
        src, dst = r["從"], r["到"]
        dst.parent.mkdir(parents=True, exist_ok=True)
        if rs.rel_to_repo(src) in tracked:
            g = subprocess.run(["git", "mv", rs.rel_to_repo(src), dst.relative_to(ROOT).as_posix()], cwd=ROOT,
                               capture_output=True, text=True, encoding="utf-8", errors="replace")
            if g.returncode != 0:
                print("git mv 失敗,停止:", src.name, g.stderr.strip()[:200])
                return 1
        else:
            src.rename(dst)
        moved += 1
    rs.MARK.write_text("migrated\n", encoding="utf-8")
    import make_poster_index
    print(f"已搬 {moved} 檔;總覽:{make_poster_index.build()}")
    print("下一步:重開 app;程式和這次搬移要同一個 commit 推上去。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
