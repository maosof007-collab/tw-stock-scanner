# -*- coding: utf-8 -*-
"""比較海報:低 beta × 現金殖利率 5% 以上 — 全市場篩一遍,誰可以放著等(2026-12-01)
起因:使用者「幫我找低 beta 股票、配息 5% 股票,可以耐心等待」。
門檻、算法、資料來源都在 lowbeta_yield.py 檔頭;這裡只排版。名單是機械篩選的結果,不是買賣建議。
手動重跑:python -X utf8 lowbeta_yield.py fetch → python -X utf8 make_poster_lowbeta_yield.py"""
import pandas as pd

import fin_print as FP
import lowbeta_yield as L
from poster import bignums, card, checks, row, save_poster, shell_flow, slink, ud
from twtime import now_tw

G = '<span style="color:#889">'


NW = ' style="white-space:nowrap"'


def _g(v) -> str:
    return f"{v:.2f}".rstrip("0").rstrip(".")


def _sec(x: str) -> str:
    return x.replace("工業", "").replace("業", "") if len(x) > 3 else x


def _nm(r) -> str:
    return f'{slink(r.code, r.name)} {G}{r.code}</span>'


def _pct(v, f="{:.0f}%") -> str:
    return "—" if pd.isna(v) else f.format(v)


def _years(r) -> str:
    return " / ".join(_g(float(v)) for v in r.per_year.split("/")[:-1])


def _why(r) -> str:
    out = []
    if not r.paid5:
        out.append("五年內有一年沒配現金")
    if pd.isna(r.payout):
        out.append("近四季 EPS 缺資料,配息率算不出來")
    elif r.payout > 100:
        out.append(f"配息率 {r.payout:.0f}%,配的比賺的多")
    if pd.notna(r.eps_chg) and r.eps_chg < -20:
        out.append(f"近四季 EPS 比前四季少 {abs(r.eps_chg):.0f}%")
    if r.special:
        out.append("近 12 個月配的比前三年平均多五成以上,可能是一次性")
    return ";".join(out)


def table(df: pd.DataFrame, years: list, why: bool = False) -> str:
    h = (f"<tr><th>公司</th><th>產業</th><th>收盤</th><th>beta</th>" + ("" if why else "<th>下跌日<br>beta</th>") + f"<th>現金<br>殖利率</th><th>近 12 月<br>現金股利</th>"
         f"<th>{years[0]}→{years[-2]} 每年現金股利</th><th>配息率</th><th>近四季<br>EPS 年增</th><th>高點<br>以來</th>"
         + ("<th>沒進 A 的原因</th>" if why else "<th>大跌日<br>平均</th><th>20 日均額<br>(億)</th>") + "</tr>")
    b = ""
    for r in df.itertuples():
        b += (f'<tr><td{NW}>{_nm(r)}</td><td{NW}>{_sec(r.sector)}</td><td class="n">{r.px:g}</td><td class="n">{r.beta:.2f}</td>'
              + ("" if why else f'<td class="n">{_pct(r.beta_dn, "{:.2f}")}</td>') + f'<td class="n"><b>{r.yld:.1f}%</b></td><td class="n">{_g(r.cash12)}</td><td class="n">{_years(r)}</td>'
              f'<td class="n">{_pct(r.payout)}</td><td class="n">{"—" if pd.isna(r.eps_chg) else ud(r.eps_chg, f"{r.eps_chg:+.0f}%")}</td>'
              f'<td class="n">{ud(round(r.since, 1), f"{r.since:+.1f}%")}</td>'
              + (f'<td style="text-align:left;white-space:normal">{_why(r)}</td>' if why else f'<td class="n">{r.crash_avg:+.1f}%</td><td class="n">{r.amt:.2f}</td>') + "</tr>")
    return f"<table>{h}{b}</table>"


def main() -> str:
    U = L.universe()
    S = L.screen(U)
    at = U.attrs
    yrs = at["years"]
    A, B, C = S[S.tier == "A"], S[S.tier == "B"], S[S.core].sort_values("beta")
    liquid = int((U.amt >= 0.2).sum())
    d = lambda x: f"{int(x[5:7])}/{int(x[8:10])}"
    cm, cn = float(U.crash_mkt.iloc[0]), int(U.crash_n.iloc[0])
    sec = S.sector.value_counts()
    fp = FP.table()
    ocf = fp.set_index("code")["ocf_ni"] if len(fp) else pd.Series(dtype=float)       # 財報指紋:近四季營業現金流÷淨利(有抓到的才有)
    low_cf = [f"{r.name}({ocf[r.code]:.1f} 倍)" for r in C.itertuples() if r.code in ocf.index and pd.notna(ocf[r.code]) and ocf[r.code] < 0.6]
    hi_th = 7.0
    hi = S[S.yld >= hi_th]
    hs = hi.sector.value_counts()
    hi_sec, hi_n = "、".join(_sec(k) for k in hs.index[:2]), int(hs.iloc[:2].sum())

    t = ("<table><tr><th>公司</th><th>beta</th><th>現金<br>殖利率</th><th>" + f"{yrs[0]}→{yrs[-2]} 每年現金股利" + "</th><th>近 12 月</th><th>配息率</th><th>現金流<br>÷淨利</th><th>高點<br>以來</th></tr>"
         + "".join(f'<tr><td{NW}>{_nm(r)}</td><td class="n">{r.beta:.2f}</td><td class="n"><b>{r.yld:.1f}%</b></td><td class="n">{_years(r)}</td>'
                   f'<td class="n">{_g(r.cash12)}</td><td class="n">{_pct(r.payout)}</td><td class="n">{_pct(ocf.get(r.code, float("nan")), "{:.1f} 倍")}</td>'
                   f'<td class="n">{ud(round(r.since, 1), f"{r.since:+.1f}%")}</td></tr>' for r in C.itertuples())
         + "</table>")
    c_core = card(f"🎯 最嚴格的 {len(C)} 檔", t
                  + f'<div class="note">A 級之外再加三個條件:beta ≤ 0.35、{yrs[0]}~{yrs[-2]} 沒有哪一年的現金股利比前一年少兩成以上(近 12 個月也沒有)、'
                    f'這一波跌幅不到大盤的一半。照 beta 由低到高排。點公司名稱開個股頁。</div>'
                  + checks([
                      ("ok", f"<b>最嚴格的不是殖利率最高的</b>:這 {len(C)} 檔殖利率 {C.yld.min():.1f}%~{C.yld.max():.1f}%。殖利率 {hi_th:g}% 以上的 {len(hi)} 檔裡,"
                             f"{hi_sec} 就占 {hi_n} 檔,多半被「股利不能縮水兩成」這一條刷掉"),
                      ("ok", "<b>沒有一檔是電子股</b>:" + "、".join(f"{r.name}({_sec(r.sector)})" for r in C.itertuples())),
                      ("wn" if low_cf else "ok", "<b>現金流÷淨利</b>=近四季營業現金流是淨利的幾倍(個股頁「財報指紋」)。"
                       + (f"明顯偏低的:{'、'.join(low_cf)},帳上獲利沒有等額的現金進來,要看原因" if low_cf else "這幾檔都在 0.6 倍以上")),
                      ("wn", f"<b>成交不大</b>:{len(C)} 檔的 20 日均成交值 {C.amt.min():.2f}~{C.amt.max():.2f} 億,只有 {int((C.amt >= 1).sum())} 檔超過 1 億")]),
                  "●系統日線+證交所/櫃買除權息表")
    c_sum = card("📍 一句話", bignums([
        ("通過門檻", f"{len(S)} 檔", f"母體 {liquid:,} 檔(均額 ≥0.2 億)"),
        ("A 級", f"{len(A)} 檔", "五年都配、配息沒超過獲利"),
        ("最嚴格", f"{len(C)} 檔", "股利五年沒縮水、beta ≤0.35"),
        (f"A 級 {d(at['peak'])} 高點以來", f"{A.since.mean():+.1f}%", f"大盤 {at['mkt_since']:+.1f}%")])
        + checks([
            ("ok", f"<b>低 beta 這一波有用</b>:A 級 {len(A)} 檔從 {d(at['peak'])} 高點到 {d(at['last'])} 平均 {A.since.mean():+.1f}%(中位數 {A.since.median():+.1f}%),大盤 {at['mkt_since']:+.1f}%。"
                   f"近兩年大盤單日跌 2% 以上的 {cn} 天,A 級平均 {A.crash_avg.mean():+.1f}%,大盤 {cm:+.1f}%"),
            ("wn", "<b>殖利率是回頭看</b>:近 12 個月已經除息的現金股利 ÷ 現在股價。明年配多少看今年賺多少,所以旁邊列了配息率和 EPS 年增"),
            ("wn", f"<b>產業很集中</b>:{len(S)} 檔裡{sec.index[0]} {sec.iloc[0]} 檔最多。營建股交屋那一年獲利才認列,股利一年多一年少"),
            ("wn", f"<b>B 級 {len(B)} 檔卡在哪</b>:近 12 個月配得特別多(可能一次性){int(B.special.sum())} 檔、近四季 EPS 比前四季少兩成以上 {int((B.eps_chg < -20).sum())} 檔、"
                   f"配息率超過 100% {int((B.payout > 100).sum())} 檔、配息率算不出來 {int(B.payout.isna().sum())} 檔、五年內有一年沒配 {int((~B.paid5).sum())} 檔(一檔可能不只一項)"),
            ("wn", "這是篩選結果,不是買賣建議;殖利率是稅前")]), "●")

    c_def = card("📐 門檻和算法", checks([
        ("ok", f"<b>beta ≤ 0.5</b>:個股日報酬對加權指數,近 {at['win']} 個交易日(約兩年)。全市場中位數 {U.beta.median():.2f},因為指數被台積電帶著走,多數股票 beta 本來就不到 1"),
        ("ok", "<b>現金殖利率 ≥ 5%</b>:近 12 個月已除息的現金股利合計 ÷ 最新收盤;股票股利不算"),
        ("ok", "<b>20 日均成交值 ≥ 0.2 億</b>:成交太少的股票常常整天沒成交,beta 會假性偏低"),
        ("ok", f"<b>A 級</b>:{yrs[0]}~{yrs[-2]} 每年都有配現金、配息率 ≤ 100%、近四季 EPS 沒有比前四季少兩成以上、近 12 個月配的沒有比前三年平均多五成以上"),
        ("ok", "<b>下跌日 beta</b>:只拿大盤下跌的那些天算。比一般 beta 高很多的,代表漲的時候不跟、跌的時候會跟"),
        ("ok", "<b>大跌日平均</b>:近兩年大盤單日跌 2% 以上那些天,這檔的平均漲跌"),
        ("wn", "處置中的股票、ETF、特別股不列;上市滿約兩年才算得出 beta")]), "●")
    st = pd.DataFrame({"通過": sec, "A 級": A.sector.value_counts(), "最嚴格": C.sector.value_counts()}).fillna(0).astype(int).sort_values("通過", ascending=False)
    c_sec = card("🏭 通過的是哪些產業", "<table><tr><th>產業</th><th>通過</th><th>A 級</th><th>最嚴格</th></tr>"
                 + "".join(f'<tr><td>{k}</td><td class="n">{r["通過"]}</td><td class="n">{r["A 級"]}</td><td class="n">{r["最嚴格"] or ""}</td></tr>' for k, r in st.iterrows())
                 + "</table>", "●")
    hi_dn = A[A.beta_dn >= A.beta + 0.25].sort_values("beta_dn", ascending=False)
    c_trap = card("⚠️ 這張名單的限制", checks([
        ("wn", "<b>低 beta 不等於不會跌</b>:beta 量的是「跟不跟大盤」。公司自己出事(獲利衰退、砍股利)照樣跌,而且那時候不會有大盤反彈幫忙"),
        ("wn", "<b>殖利率高有兩種</b>:股利多,或股價跌。近四季 EPS 年增是負的那幾檔,要看股利撐不撐得住"),
        ("wn", f"<b>下跌日 beta 明顯比較高的 A 級有 {len(hi_dn)} 檔</b>" + (":" + "、".join(f"{r.name}({r.beta:.2f}→{r.beta_dn:.2f})" for r in hi_dn.head(8).itertuples()) if len(hi_dn) else "")),
        ("wn", "除息當天股價會扣掉股利,要漲回來(填息)才算真的領到;這張表沒有算填息花了幾天"),
        ("wn", "beta 是過去兩年的數字,而這兩年大盤主要是 AI 股在動;換一種行情(例如內需股自己出問題)數字會不一樣"),
        ("wn", "近四季 EPS 用的是全市場季報檔;金融業和 EPS 被系統標成可疑的公司算不出配息率,一律放 B"),
        ("wn", "寶雅這類做過股票分割的,分割前的股利已經照比例換算")]), extra_cls="risk")
    c_watch = card("🔍 放著等的時候看什麼", checks([
        ("ok", "<b>每月 10 日前的營收</b>:連續幾個月年減,隔年股利通常跟著少。個股頁「營收」卡"),
        ("ok", "<b>每季財報的 EPS</b>:近四季 EPS 掉到比現金股利還少,就是配息率超過 100%。個股頁「財務摘要」卡"),
        ("ok", "<b>賺的錢有沒有收進來</b>:個股頁「財報指紋」的營業現金流÷淨利;長期低於 1 的,股利靠的是借錢或老本"),
        ("ok", "<b>2~5 月的股利公告</b>:董事會決議的每股現金股利,拿來重算殖利率"),
        ("wn", "這張海報不會自動更新:重跑兩行指令(見頁尾)")]), "●")

    date = f"{now_tw():%Y%m%d}"
    html = shell_flow(
        title_html="<b>低 beta × 殖利率 5%</b>:誰可以放著等",
        subtitle=(f"全市場篩出 {len(S)} 檔(beta ≤ 0.5、現金殖利率 ≥ 5%),其中 {len(A)} 檔五年年年配現金、配的沒超過賺的;再收緊到最嚴格只剩 {len(C)} 檔。"
                  f"A 級從 {d(at['peak'])} 高點以來平均 {A.since.mean():+.1f}%,大盤 {at['mkt_since']:+.1f}%"),
        brand="低波高息",
        blocks=[("wide", row([c_core, c_sum], "21")),
                ("wide", card(f"🅰 A 級 {len(A)} 檔:五年年年配現金、配息率不超過 100%", table(A, yrs)
                              + f'<div class="note">照現金殖利率由高到低。高點以來={d(at["peak"])}(大盤近一年最高收盤)到 {d(at["last"])} 的還原報酬;'
                                f'每年現金股利照除息日歸年,{yrs[-1]} 年看「近 12 月」那一欄。</div>', "●系統日線+證交所/櫃買除權息表+全市場季報")),
                ("wide", card(f"🅱 B 級 {len(B)} 檔:門檻有過,但有一項要留意", table(B, yrs, why=True), "●")),
                c_def, c_sec, c_watch, c_trap],
        footer=(f"{date[:4]}/{date[4:6]}/{date[6:]} · 股價到 {d(at['last'])} 收盤;除息紀錄={yrs[0]} 年起證交所、櫃買「除權除息計算結果表」,同日又除權又除息的現金股利查 FinMind 股利政策表;"
                "重跑:python -X utf8 lowbeta_yield.py fetch → python -X utf8 make_poster_lowbeta_yield.py · ●=原始數據 · 機械篩選,非投資建議"),
        kind="compare")
    p = save_poster("低波高息", date, html)
    print(f"通過 {len(S)}|A {len(A)}|最嚴格 {len(C)}:{'、'.join(C.name)}|A 高點以來 {A.since.mean():+.1f}%|大盤 {at['mkt_since']:+.1f}%")
    return str(p)


if __name__ == "__main__":
    print(main())
