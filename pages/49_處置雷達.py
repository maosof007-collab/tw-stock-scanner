# -*- coding: utf-8 -*-
"""
pages/49_處置雷達.py — 處置股:今晚公告誰進關、誰差一次就處置、處置中誰符合規則、誰剛出關
=================================================================
「那這樣我不就可以抓準備處置的動手,有辦法針對處置做處理嗎」(2026-11-29)。
這頁只讀 data/_disposal_watch.json(disposal_watch.py refresh 由 daily_task.bat 每個晚間時段算好),
開頁面不會發任何請求。規則與回測數字寫在 disposal_watch.STATS;這裡列的是規則的輸出,不是買賣建議。
"""
import importlib
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
import ui_theme as T
from ui_theme import inject_css, page_header

st.set_page_config(page_title="處置雷達", page_icon="⛔", layout="wide")
inject_css()
from gate import require_login, logout_button
require_login(); logout_button()
page_header("處置雷達(進關前後)", "DISPOSAL RADAR", "⛔")

import disposal_watch as DW
DW = importlib.reload(DW)            # 迭代中的模組:長駐不重啟的 app 也吃得到更新

R = DW.load()
if not R:
    st.info("還沒有名單。先跑一次 `python -X utf8 disposal_watch.py refresh`,之後 daily_task.bat 每個晚間時段會自己更新。")
    st.stop()
S, TH = R["stats"], R["net_th"]
soon, active, near, out = R["soon"], R["active"], R["near"], R["out"]

LINE = "rgba(128,128,128,.28)"
TD = f'padding:6px 9px;border-bottom:1px solid {LINE};white-space:nowrap'


def code_link(r: dict) -> str:
    return f'<a href="/個股?code={r["code"]}" target="_self" style="font-weight:800;text-decoration:none;color:{T.CYAN}">{r["code"]}</a> {r["name"]}'


def pct(x, digits: int = 1) -> str:
    if x is None:
        return '<span style="opacity:.45">—</span>'
    c = T.RED if x > 0 else T.GREEN if x < 0 else "inherit"
    return f'<span style="color:{c};font-variant-numeric:tabular-nums">{x:+.{digits}f}%</span>'


def tag(text: str, strong: bool = False) -> str:
    bg = T.GOLD if strong else "rgba(128,128,128,.18)"
    fg = "#111" if strong else "inherit"
    return f'<span style="background:{bg};color:{fg};border-radius:4px;padding:1px 7px;font-size:.82rem;font-weight:700">{text}</span>'


def way(r: dict) -> str:
    return "漲進關" if r["dir"] == "u" else "跌進關"


def net_cell(r: dict) -> str:
    if r.get("net") is None:
        return '<span style="opacity:.45">沒查</span>' if r.get("nth") == "初犯" else '<span style="opacity:.45">—</span>'
    top = "、".join(f"{n} {p:.1f}%" for n, p in r.get("top", [])[:2])
    return f'{pct(r["net"], 2)} <span style="opacity:.6;font-size:.8rem">{top}</span>'


def table(heads: list[str], rows: list[list[str]]) -> None:
    th = "".join(f'<th style="{TD};text-align:left;opacity:.65;font-weight:600;font-size:.82rem">{h}</th>' for h in heads)
    body = "".join("<tr>" + "".join(f'<td style="{TD}">{c}</td>' for c in row) + "</tr>" for row in rows)
    st.markdown(f'<div style="overflow-x:auto"><table style="border-collapse:collapse;width:100%;font-size:.92rem"><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>',
                unsafe_allow_html=True)


def stat(s: dict) -> str:
    return f'{s["n"]} 筆、平均 {s["avg"]:+.2f}%、勝率 {s["win"]}%、賺賠比 {s["pf"]:.2f}'


st.caption(f"資料日 {R['asof']}(收盤後)|名單算於 {R['built']}|每個晚間時段自動更新;處置公告約 18 點後才出,更早的那一輪可能還沒有。"
           "這頁是規則的輸出與歷史統計,不是買賣建議。")

# ══════════════ ⓪ 濃縮層:今天規則有輸出的 ══════════════
r1_soon = [r for r in soon if r.get("r1")]
r1_hold = [r for r in active if r.get("r1")]
r2_today = [r for r in active if r.get("brk") == R["asof"]]
r2_hold = [r for r in active if r.get("brk") and r["brk"] != R["asof"]]
met = [r for r in near if r["met"]]

c = st.columns(4)
c[0].metric("下一個交易日進關", f"{len(soon)} 檔", f"符合規則① {len(r1_soon)} 檔", delta_color="off")
c[1].metric("差一次就處置", f"{len(near) - len(met)} 檔", f"另有 {len(met)} 檔達標待公告", delta_color="off")
c[2].metric("處置中", f"{len(active)} 檔", f"規則① {len(r1_hold)}|跌破首日低 {len(r2_today) + len(r2_hold)}", delta_color="off")
c[3].metric("出關 5 日內", f"{len(out)} 檔", "出關後前 15 名分點偏賣", delta_color="off")

items = []
for r in r1_soon:
    items.append(f'{tag("規則① 進場點", True)} {code_link(r)}:{r["start"]} 開盤(第一次處置、{way(r)}、進關前主力淨買 {r["net"]:+.2f}%);出場點 {r["end"]} 收盤')
for r in r2_today:
    items.append(f'{tag("規則② 今天跌破首日低")} {code_link(r)}:今天收盤 {r["brk_px"]} 跌破首日低 {r["d0l"]};出場點=出關日({r["end"]} 的下一個交易日)收盤')
for r in r1_hold:
    left = "今天是處置最後一天,出場點是今天收盤" if r["left"] == 0 else f'出場點 {r["end"]} 收盤(還有 {r["left"]} 個交易日)'
    items.append(f'{tag("規則① 進行中")} {code_link(r)}:首日開盤 {r["d0o"]},到今天 {pct(r["ret_d0o"])};{left}')
for r in r2_hold:
    items.append(f'{tag("規則② 已跌破首日低")} {code_link(r)}:{r["brk"]} 收盤 {r["brk_px"]} 跌破,到今天 {pct(r["ret_brk"])};出場點=出關日({r["end"]} 的下一個交易日)收盤')
st.markdown("#### 🎯 今天規則有輸出的")
if items:
    st.markdown("".join(f'<div style="padding:7px 0;border-bottom:1px solid {LINE}">{x}</div>' for x in items), unsafe_allow_html=True)
    if r2_today or r2_hold:
        st.markdown(f'<div style="padding:8px 12px;margin-top:8px;border-left:3px solid {T.GOLD};background:rgba(128,128,128,.08)">注意:規則② 在舊制({stat(S["r2_old"])})有效,但 2026-08-10 新制以來是 {stat(S["r2_new"])},還不成立。上面列出來是讓你對照後續,不是進場點。</div>',
                    unsafe_allow_html=True)
else:
    st.markdown(f'<div style="padding:8px 0;opacity:.8">今天沒有。規則① 要「第一次處置+漲進關+進關前主力淨買 ≥ {TH}%」,規則② 要「再次處置+收盤跌破首日低」。</div>',
                unsafe_allow_html=True)
n_down = sum(r["dir"] == "d" for r in soon + active)
if soon + active and n_down / len(soon + active) >= 0.6:
    st.markdown(f'<div style="padding:8px 12px;margin-top:8px;border-left:3px solid {T.GOLD};background:rgba(128,128,128,.08)">白話:現在進關的 {len(soon + active)} 檔裡有 {n_down} 檔是<b>跌進關</b>(六天跌超過三成)。規則① 是從漲進關的股票統計出來的,跌進關的不適用,所以名單是空的很正常。</div>',
                unsafe_allow_html=True)

with st.expander("兩條規則是什麼、回測數字、為什麼不搶在公告前", expanded=not items):
    table(["規則", "條件", "進場點 → 出場點", f"舊制(到 2026-08-07)", "新制(2026-08-10 起)"], [
        ["① 主力先買的第一次處置", f"第一次處置、漲進關、進關前 20 日前 15 名分點淨買 ≥ 成交量 {TH}%", "處置首日開盤 → 處置最後一天收盤", stat(S["r1_old"]), stat(S["r1_new"])],
        ["(對照)其他第一次處置", "同上但主力淨買不到門檻", "同上", stat(S["r1_else_old"]), stat(S["r1_else_new"])],
        ["② 再次處置跌破首日低", "30 個營業日內再次處置、處置期間第一次收盤跌破首日低點", "那天收盤 → 出關日收盤", stat(S["r2_old"]), stat(S["r2_new"]) + "(新制還不成立)"],
    ])
    st.markdown(f'<div style="padding:10px 0 2px"><b>為什麼不搶在公告前:</b>用注意股紀錄可以重算出 {S["repro"]}% 的處置公告,「差一次就處置」的股票隔天真的進關的比例是 {S["near_hit_u"]}%(漲的)/ {S["near_hit_d"]}%(跌的)。'
                f'但在那個隔天開盤買、抱 5 天:{stat(S["near_buy5"])},是負的。所以「差一次」名單是預告(先看主力有沒有買),進場點仍是公告後的處置首日開盤。</div>'
                f'<div style="padding:4px 0;opacity:.8">那個隔天常見的走法是開高走低:開盤空、收盤補,{stat(S["near_fade"])},扣完成本很薄,而且注意股常常沒有券可以當沖。</div>'
                f'<div style="padding:4px 0;opacity:.8">限制:舊制的分點只有上市;只看前 15 名分點;進出場價用開盤/收盤價假設成交,處置股是分盤撮合,實際成交價會有落差;新制只有三個多月的樣本。回測期間到 {S["asof"]}。</div>',
                unsafe_allow_html=True)

# ══════════════ ① 下一個交易日進關 ══════════════
st.markdown(f"#### 🚪 下一個交易日進關({len(soon)} 檔)")
if soon:
    table(["股票", "市場", "第幾次", "方向", "條款", "處置期間", "收盤", "今天", "進關前 20 日主力淨買", "規則"], [
        [code_link(r), r["market"], "第一次" if r["nth"] == "初犯" else "再次" if r["nth"] == "累犯" else r["nth"], way(r), r["cond"] + ("+當沖" if r["dt"] else ""),
         f'{r["start"][5:]} ~ {r["end"][5:]}', f'{r["close"]:.2f}', pct(r["chg"]), net_cell(r),
         tag("① 明天開盤", True) if r.get("r1") else ("—" if r["nth"] == "初犯" else "看有沒有跌破首日低")] for r in soon])
else:
    st.caption("今天沒有新公告(或公告還沒出)。")

# ══════════════ ② 差一次就處置 ══════════════
st.markdown(f"#### ⏳ 差一次就處置({len(near)} 檔)")
st.caption(f"歷史上連續兩天第一款注意的股票,隔天真的進關的比例:漲的 {S['near_hit_u']}%、跌的 {S['near_hit_d']}%({S['near_n']} 次)。"
           "「達標待公告」=注意次數已經夠(歷史上 2,020 次有 2,018 次當天公告),只是這一輪還沒抓到公告。門檻價是用六日累積漲跌 32% 估的,實際還要比大盤和類股,只當參考。")
if near:
    table(["股票", "市場", "狀態", "還差哪一條", "進關後算", "方向", "收盤", "今天", "近 5 日", "明天收盤到這裡大概會中", "到今天 20 日主力淨買"], [
        [code_link(r), r["market"], tag("達標待公告", True) if r["met"] else "差一次", "、".join(r["why"]), "第一次" if r["nth"] == "初犯" else "再次",
         "漲" if r["dir"] == "u" else "跌", f'{r["close"]:.2f}', pct(r["chg"]), pct(r["g5"]),
         (f'{r["thr"]:.2f}({r["need"]:+.1f}%)' + ("" if r["reach"] else " 漲跌停也到不了")) if "連續 3 日" in r["why"] else '<span style="opacity:.45">看注意次數,不看價格</span>',
         net_cell(r) if r.get("net") is not None else '<span style="opacity:.45">—</span>'] for r in near])
else:
    st.caption("今天沒有。")

# ══════════════ ③ 處置中 ══════════════
st.markdown(f"#### ⛔ 處置中({len(active)} 檔)")
if active:
    table(["股票", "市場", "第幾次", "方向", "第幾天", "到哪天", "收盤", "今天", "首日開盤以來", "首日低", "進關前主力淨買", "規則"], [
        [code_link(r), r["market"], "第一次" if r["nth"] == "初犯" else "再次" if r["nth"] == "累犯" else r["nth"], way(r), f'第 {r["day"]} 天',
         r["end"][5:] + ("(今天)" if r["left"] == 0 else ""), f'{r["close"]:.2f}', pct(r["chg"]), pct(r["ret_d0o"]), f'{r["d0l"]:.2f}', net_cell(r),
         tag("① 進行中", True) if r.get("r1") else tag(f'② {r["brk"][5:]} 跌破 {r["ret_brk"]:+.1f}%') if r.get("brk")
         else ("還沒跌破首日低" if r["nth"] == "累犯" else "—")] for r in active])

# ══════════════ ④ 剛出關 ══════════════
st.markdown(f"#### 🔓 出關 5 個交易日內({len(out)} 檔)")
st.caption("回測裡出關後 5 日,前 15 名分點合計是淨賣(約成交量的 3%),進關前買最多的 5 個分點有 2 個出現在賣超榜。")
if out:
    table(["股票", "市場", "第幾次", "方向", "處置到", "出關第幾天", "收盤", "今天", "處置最後一天收盤以來"], [
        [code_link(r), r["market"], "第一次" if r["nth"] == "初犯" else "再次" if r["nth"] == "累犯" else r["nth"], way(r), r["end"][5:], f'第 {r["since"]} 天',
         f'{r["close"]:.2f}', pct(r["chg"]), pct(r["ret_out"])] for r in out])
_stale = [r["name"] for r in soon + active if r.get("stale")] if isinstance(soon, list) and isinstance(active, list) else []
if _stale:
    st.caption("今天沒有成交資料、價格欄用最後一筆代替的:" + "、".join(_stale) + "(仍列在名單裡,掃描照樣剔除)。")
if R.get("branch_fail"):
    st.warning(f"這一輪有 {R['branch_fail']} 次分點查詢失敗,「主力淨買」顯示「沒查」的要等下一輪。")
