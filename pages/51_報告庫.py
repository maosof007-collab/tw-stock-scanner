# -*- coding: utf-8 -*-
"""
pages/51_報告庫.py — 論點追蹤(每月對答案)+三層資料夾(大類 → 族群 → 個股)
=================================================================
「是否有一個機器人能夠每個月更新我寫過報告 因為營收再變 然後分成不同資料夾」(2026-12-17)。
使用者定的做法:機器人只更新數字、對事前寫下的答案,不改文字;景氣循環專刊不月更,寫過論點的個股才月更。
這頁只讀檔:對答案由 run_daily 每天呼叫 thesis_monthly.run() 做,開頁面不會觸發任何計算。
"""
import importlib
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
from ui_theme import inject_css, page_header

st.set_page_config(page_title="報告庫", page_icon="🗃️", layout="wide")
inject_css()
from gate import require_login, logout_button
require_login(); logout_button()
page_header("報告庫(論點追蹤+資料夾)", "REPORT LIBRARY", "🗃️")

import report_store as RS
import thesis_monthly as TM
RS = importlib.reload(RS)            # 長駐不重啟的 app 也吃得到更新
TM = importlib.reload(TM)

ICON = {"過": "✅ 過", "沒過": "❌ 沒過", "中間": "➖ 中間", "資料還沒到": "⏳ 資料還沒到", "待人工": "👀 待人工",
        "卡片寫錯": "🛠 卡片寫錯"}
t_card, t_tree = st.tabs(["🧾 論點追蹤", "🗂 資料夾"])

# ══════════ 論點追蹤 ══════════
with t_card:
    items = TM.load_all()
    st.caption("每檔寫過論點的股票一張卡。機器人每天對一次(排程 run_daily),只更新數字和對答案,不改文字;"
               "有一條「沒過」就標「論點要重寫」,重寫由人來做。景氣循環專刊(財經報)不在這裡月更。")
    if not items:
        st.info("還沒有論點卡。")
    else:
        rows = []
        for it in items:
            c, a = it["card"], it["answers"]
            res = a["results"] if a else []
            n = lambda s: sum(x["status"] == s for x in res)
            todo = sorted(x["due"] for x in res if x["status"] in ("資料還沒到", "待人工") and x["due"])
            rows.append({"股票": f"{c.get('name', '')} {c['code']}", "寫於": c.get("written", ""),
                         "最新資料月": (a.get("data_month") or "抓不到") if a else "還沒對過", "✅ 過": n("過"), "❌ 沒過": n("沒過"),
                         "➖ 中間": n("中間"), "⏳ 資料還沒到": n("資料還沒到"), "👀 待人工": n("待人工"),
                         "下一個到期": todo[0] if todo else "", "狀態": "論點要重寫" if a and a["rewrite"] else ("卡片寫錯,要修" if n("卡片寫錯") else "照原論點")})
        st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
        for it in items:
            c, a = it["card"], it["answers"]
            flag = " ⚠️ 論點要重寫" if a and a["rewrite"] else ""
            with st.expander(f"{c.get('name', '')} {c['code']}|寫於 {c.get('written', '')}{flag}", expanded=True):
                st.markdown(f"**論點**:{c.get('thesis', '')}")
                if c.get("watch"):
                    st.markdown(f"**要盯的**:{c['watch']}")
                if a:
                    tb = pd.DataFrame([{
                        "到期日": x["due"], "看什麼": x["what"], "過的條件": x["ok_text"], "要改判斷的條件": x["bad_text"],
                        "實際": "" if x["value"] is None else f"{x['value']:g}{x['unit']}",
                        "結果": ICON.get(x["status"], x["status"])
                        + (f"({x.get('note', '')})" if x["status"] == "卡片寫錯" else "")} for x in a["results"]])
                    st.dataframe(tb, hide_index=True, use_container_width=True)
                    if a.get("snapshot_error"):
                        st.warning(f"這張卡的每月數字這次沒記到:{a['snapshot_error']}")
                else:
                    st.info("這張卡還沒對過答案(下一次排程會對)。")
                if c.get("rewrite_when"):
                    st.markdown("**出現這些情況,論點要重寫**:" + ";".join(c["rewrite_when"]))
                if not it["months"].empty:
                    st.markdown("**每月數字**(機器人記的,一個資料月一列)")
                    st.dataframe(it["months"], hide_index=True, use_container_width=True)
                src = c.get("source", "")
                st.caption(f"論點出處:財經報 `{src}`|資料夾:`{RS.rel_to_repo(it['folder'])}`|"
                           f"個股頁:/個股?code={c['code']}")

# ══════════ 資料夾 ══════════
with t_tree:
    if RS.migrated():
        ov = pd.DataFrame(RS.overview())
        st.caption("三層資料夾:大類 → 族群 → 個股。新產生的文章、海報會自動放進對的資料夾。")
        if ov.empty:
            st.info("資料夾是空的。")
        else:
            sec = st.selectbox("大類", sorted(ov["大類"].unique(), key=lambda s: RS.ORDER.index(s) if s in RS.ORDER else 99))
            sub = ov[ov["大類"] == sec]
            st.dataframe(sub.groupby("族群")[["文章", "海報", "論點卡"]].sum().reset_index(),
                         hide_index=True, use_container_width=True)
            grp = st.selectbox("族群", sorted(sub["族群"].unique()))
            st.dataframe(sub[sub["族群"] == grp][["個股", "文章", "海報", "論點卡"]], hide_index=True,
                         use_container_width=True)
    else:
        mp = RS.TREE / "_搬移對照表.csv"
        st.warning("舊檔還沒搬進三層資料夾。下面是「搬了之後會長怎樣」的對照表;目前文章和海報仍在原本的位置,"
                   "研究文章頁、財經報頁照常使用。")
        if not mp.exists():
            st.info("還沒有對照表。跑 `python -X utf8 scripts/migrate_reports.py`(不帶參數只列表、不搬)。")
        else:
            d = pd.read_csv(mp, dtype=str, encoding="utf-8-sig").fillna("")
            col = d.columns[-1]
            d["大類"] = d[col].str.split("/").str[0].replace(".", "(根目錄)")
            d["族群"] = d[col].str.split("/").str[1].fillna("")
            st.markdown(f"共 **{len(d)}** 檔,搬進 **{d[col].nunique()}** 個資料夾。")
            pv = d.pivot_table(index="大類", columns="種類", values="檔名", aggfunc="count", fill_value=0)
            pv = pv.reindex([s for s in RS.ORDER + ["(根目錄)"] if s in pv.index]).reset_index()
            st.dataframe(pv, hide_index=True, use_container_width=True)
            sec = st.selectbox("看某個大類裡面", [s for s in RS.ORDER if s in set(d["大類"])])
            sub = d[d["大類"] == sec]
            st.dataframe(sub.groupby("族群").size().rename("檔數").reset_index(), hide_index=True,
                         use_container_width=True)
            grp = st.selectbox("看某個族群的檔案", sorted(sub["族群"].unique()))
            st.dataframe(sub[sub["族群"] == grp][["種類", "檔名", "類型", "代號", col]], hide_index=True,
                         use_container_width=True, height=420)
