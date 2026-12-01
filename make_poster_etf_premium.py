# -*- coding: utf-8 -*-
"""每日掃描海報:ETF 收盤溢價 × 夜盤 — 今天哪些 ETF 溢價、照台指期夜盤推估明天的淨值、跌停時溢價還剩多少。
資料(執行當下現抓):
  證交所 mis all_etf.txt(各投信盤後預估淨值與折溢價)、getStockInfo(昨收、漲跌停價 → 有沒有漲跌幅限制)、
  期交所 mis getQuoteList(台指期夜盤)。任何一個回非 200 就停,不繞過擋爬蟲。
夜盤 05:00 才收,開盤前重跑一次數字才準:python -X utf8 make_poster_etf_premium.py
all_etf.txt 上市上櫃都有;報價先用 tse_ 問,沒回的再用 otc_ 問一次。
算法:
  明天跌停價 = 今收 ×(1−漲跌幅限制),往上取到升降單位(<50 元 0.01、≥50 元 0.05)
  推估淨值   = 今天預估淨值 ×(1 + 倍數 × 夜盤漲跌);一般 ETF 倍數 1、用「夜盤÷現貨收盤」;
               正 2 倍數 2、反 1 倍數 −1,用「夜盤÷日盤結算價」(它們持有的是期貨)
  跌停時折溢價 = 跌停價 ÷ 推估淨值 − 1;溢價歸零要跌 = 推估淨值 ÷ 今收 − 1
  一般 ETF 一律當成跟大盤同幅度(高股息通常跌得少、科技型跌得多),所以是粗估。"""
import math
import time

import pandas as pd
import requests

import ssl_trust
from poster import bignums, card, checks, row, save_poster, shell_flow, ud
from twtime import now_tw

UA = {"User-Agent": "Mozilla/5.0"}
CA = str(ssl_trust.build())
MIN_PREM = 1.0            # 溢價 ≥ 這個才進表


def get(url: str, **kw) -> requests.Response:
    r = requests.get(url, headers=UA, timeout=20, verify=CA, **kw)
    if r.status_code != 200:
        raise SystemExit(f"{url} 回 HTTP {r.status_code},停(不繞過)")
    return r


def fetch_prem() -> pd.DataFrame:
    j = get("https://mis.twse.com.tw/stock/data/all_etf.txt", params={"_": int(time.time() * 1000)}).json()
    rows = [m for blk in j["a1"] for m in blk.get("msgArray", [])]
    d = pd.DataFrame(rows).rename(columns={"a": "code", "b": "name", "e": "px", "f": "nav", "g": "prem",
                                           "h": "nav_prev", "i": "date", "j": "time"})
    for c in ("px", "nav", "prem", "nav_prev"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["name"] = d["name"].str.split("(").str[0]
    for junk in ("證券投資信託基金", "期貨信託基金", "指數股票型", "ETF基金", "主動式", "ETF"):
        d["name"] = d["name"].str.replace(junk, "", regex=False)
    return d.dropna(subset=["px", "nav", "prem"])[["code", "name", "px", "nav", "prem", "nav_prev", "date", "time"]]


def fetch_quote(codes: list[str]) -> pd.DataFrame:
    out, todo = [], list(codes)
    for ex in ("tse", "otc"):                                    # 上櫃的 ETF 用 tse_ 問會回空的
        for i in range(0, len(todo), 60):
            ch = "|".join(f"{ex}_{c}.tw" for c in todo[i:i + 60])
            j = get("https://mis.twse.com.tw/stock/api/getStockInfo.jsp", params={"ex_ch": ch, "json": "1", "delay": "0"}).json()
            out += [{"code": m.get("c"), "y": m.get("y"), "u": m.get("u"), "vol": m.get("v")}
                    for m in j.get("msgArray", []) if m.get("c") and m.get("y")]
            time.sleep(1.2)
        todo = [c for c in codes if c not in {o["code"] for o in out}]
    if todo:
        print(f"[warn] {len(todo)} 檔查不到報價,不列入:{todo[:10]}")
    q = pd.DataFrame(out)
    for c in ("y", "u", "vol"):
        q[c] = pd.to_numeric(q[c], errors="coerce")
    return q


def fetch_night() -> dict:
    r = requests.post("https://mis.taifex.com.tw/futures/api/getQuoteList", headers={**UA, "Content-Type": "application/json"},
                      json={"MarketType": "1", "SymbolType": "F", "KindID": "1", "CID": "TXF", "ExpireMonth": "", "RowSize": "全部",
                            "PageNo": "", "SortColumn": "", "AscDesc": "A"}, timeout=20, verify=CA)
    if r.status_code != 200:
        raise SystemExit(f"期交所夜盤報價回 HTTP {r.status_code},停")
    q = pd.DataFrame(r.json()["RtData"]["QuoteList"])
    spot = float(q[q.SymbolID == "TXF-P"].CRefPrice.iloc[0])
    f = q[q.SymbolID.str.startswith("TXF") & (q.SymbolID != "TXF-P")].copy()
    for c in ("CLastPrice", "CRefPrice", "CTotalVolume"):
        f[c] = pd.to_numeric(f[c], errors="coerce")
    f = f.dropna(subset=["CLastPrice"]).sort_values("CTotalVolume", ascending=False)
    if f.empty:
        raise SystemExit("夜盤還沒有成交(15:00 以前執行?),沒辦法推估")
    x = f.iloc[0]
    t = str(x.CTime).zfill(6)
    d = pd.Timestamp(str(x.CDate)) + pd.Timedelta(days=1 if int(t[:2]) < 8 else 0)      # CDate 是交易日;過了半夜的那幾個小時是隔天
    return dict(last=float(x.CLastPrice), settle=float(x.CRefPrice), spot=spot, name=x.DispCName,
                when=f"{d:%m/%d} {t[:2]}:{t[2:4]}",
                r_spot=float(x.CLastPrice) / spot - 1, r_fut=float(x.CLastPrice) / float(x.CRefPrice) - 1)


def tick_up(p: float) -> float:
    t = 0.01 if p < 50 else 0.05
    return round(math.ceil(round(p / t, 6)) * t, 2)


def market_of(name: str, code: str = "") -> str:
    if code.endswith("U") or any(k in name for k in ("黃金", "白銀", "原油", "黃豆", "銅")):
        return "商品期貨"
    for keys, m in ((("NASDAQ", "費城", "標普", "S&P", "美", "道瓊", "FANG", "尖牙"), "美股"), (("日本", "日經", "東證"), "日股"),
                    (("中國", "深", "上証", "上證", "滬", "A50", "恒", "香港", "港"), "陸港股"), (("台日韓", "臺韓", "台韓"), "台股+日韓"),
                    (("越南",), "越股"), (("印度",), "印度股"), (("全球", "台美", "亞"), "跨國")):
        if any(k in name for k in keys):
            return m
    return "海外"


N = fetch_night()
P = fetch_prem()
D = P.merge(fetch_quote(P.code.tolist()), on="code", how="inner")
DATE = D.date.mode().iloc[0]
MD = f"{int(DATE[4:6])}/{int(DATE[6:])}"
D = D[D.date == DATE].copy()
D["chg"] = (D.px / D.y - 1) * 100
D["navchg"] = (D.nav / D.nav_prev - 1) * 100
D["nolimit"] = D.u > 9000                                      # 含國外成分的 ETF 沒有漲跌幅限制(漲停價欄是 9999.95)
D["lev"] = D.code.str[-1].map({"L": 2, "R": -1}).fillna(1)
D["lim"] = D.lev.abs().clip(lower=1) * 0.10
D["nav_t"] = D.nav * (1 + D.lev * D.lev.map(lambda k: N["r_spot"] if k == 1 else N["r_fut"]))
D["ld"] = (D.px * (1 - D.lim)).map(tick_up)
D["prem_ld"] = (D.ld / D.nav_t - 1) * 100
D["need"] = (D.nav_t / D.px - 1) * 100
D["need0"] = (D.nav / D.px - 1) * 100                           # 淨值不動時,價格回到淨值要跌多少

LIM = D[~D.nolimit]
A = LIM[(LIM.prem >= MIN_PREM) & (LIM.lev == 1)].sort_values("prem", ascending=False)
LV = LIM[LIM.lev != 1].sort_values(["lev", "prem"], ascending=False)
NL = D[D.nolimit & (D.prem >= MIN_PREM)].sort_values("prem", ascending=False)
BIG = LIM[(LIM.lev == 1) & (LIM.prem < MIN_PREM)].sort_values("vol", ascending=False).head(8)
n_up = int(((LIM.px >= LIM.u - 1e-6)).sum())
RS, RF = N["r_spot"] * 100, N["r_fut"] * 100


def pc(x: float, d: int = 1) -> str:
    return f"{x:+.{d}f}%"


def tb_lim(df: pd.DataFrame) -> str:
    out = ('<table><tr><th>ETF</th><th>今收</th><th>溢價</th><th>明天<br>跌停價</th><th>跌停時<br>折溢價</th><th>溢價歸零<br>要跌</th></tr>')
    for _, x in df.iterrows():
        tip = f"預估淨值 {x.nav:g} → 夜盤推估 {x.nav_t:.2f};今天淨值 {x.navchg:+.1f}%"
        out += (f'<tr title="{tip}"><td><b>{x["name"]}</b> {x.code}</td>'
                f'<td class="n">{x.px:g}<br><small>{x.chg:+.1f}%</small></td>'
                f'<td class="n"><b>{pc(x.prem, 2)}</b></td><td class="n">{x.ld:g}</td>'
                f'<td class="n">{ud(round(x.prem_ld, 1), pc(x.prem_ld))}</td><td class="n">{pc(x.need)}</td></tr>')
    return out + "</table>"


half = (len(A) + 1) // 2
hero = row([
    card(f"有跌停限制的台股 ETF:溢價 ≥{MIN_PREM:g}% 共 {len(A)} 檔(一)", tb_lim(A.iloc[:half]), f"{MD} 盤後預估淨值"),
    card(f"(二)照溢價由大到小接續", tb_lim(A.iloc[half:])
         + f'<div class="note">「跌停時折溢價」▼=折價(跌停價已經低於推估淨值),▲=還有溢價。'
           f'推估淨值=今天預估淨值 × (1{RS:+.1f}%);滑鼠移到列上看每檔的淨值。</div>', "跌幅限制 10%"),
])

c_num = card(f"夜盤({N['when']})", bignums([
    (N["name"], f"{N['last']:,.0f}", f"比日盤結算 {N['settle']:,.0f} {pc(RF, 2)}"),
    ("換算成現貨", pc(RS, 1), f"{MD} 加權收 {N['spot']:,.2f}"),
    (f"{MD} 漲停的 ETF", f"{n_up} 檔", f"有漲跌幅限制的共 {len(LIM)} 檔"),
]) + '<div class="note">夜盤 05:00 才收,這是執行當下的最後一筆;開盤前重跑一次這支腳本,數字才是最後的。</div>')

mx = A.iloc[0] if len(A) else None
concl = []
if mx is not None:
    n_still = int((A.prem_ld > 0).sum())
    concl.append(("ok" if n_still == 0 else "wn",
                  f"<b>真的跌停的話,溢價不會剩</b>:{len(A)} 檔裡跌停價還高於推估淨值的有 <b>{n_still} 檔</b>;"
                  f"跌停時折溢價落在 {pc(A.prem_ld.min())} ~ {pc(A.prem_ld.max())}"))
    concl.append(("wn", f"<b>溢價歸零不用到跌停</b>:推估淨值比今天收盤價低 {abs(A.need.max()):.1f}% ~ {abs(A.need.min()):.1f}%"
                        f"(夜盤跌幅 {abs(RS):.1f}% 加上今天的溢價),價格跌到這個幅度就等於淨值"))
    if mx.chg >= 9.5:                                  # 這句原本照 11/24(漲停日)寫死,11/25 下跌日重跑就說錯了
        concl.append(("wn", f"溢價最大的是 <b>{mx['name']} {mx.code}</b>({pc(mx.prem, 2)}):今天漲停 {mx.px:g}、淨值只漲 {mx.navchg:+.1f}%。"
                            "今天溢價的來源大多是這個:ETF 漲停鎖住,成分股沒有全部漲停"))
    else:
        concl.append(("wn", f"溢價最大的是 <b>{mx['name']} {mx.code}</b>({pc(mx.prem, 2)}):今天價格 {pc(mx.chg)}、淨值 {pc(mx.navchg)},"
                            "價格跌得比淨值少,所以還留著溢價"))
    concl.append(("wn", "例外情況:成分股也全部跌停(淨值 −10%),那跌停價對淨值的溢價會維持在今天的數字附近"))
if len(NL):
    w = NL.iloc[0]
    concl.append(("xx", f"<b>沒有跌停可以擋的是另外 {len(NL)} 檔</b>(含國外成分,無漲跌幅限制)。最大的是 "
                        f"<b>{w['name']} {w.code}</b>:今天 {pc(w.chg)}、淨值 {pc(w.navchg)},溢價 <b>{pc(w.prem, 1)}</b>;"
                        f"淨值不動,價格也要跌 {abs(w.need0):.1f}% 才回到淨值"))
c_concl = card("結論", checks(concl), extra_cls="grow")

tb_nl = '<table><tr><th>ETF</th><th>今收</th><th>預估淨值</th><th>溢價</th><th>回到淨值<br>要跌</th><th>淨值看</th></tr>'
for _, x in NL.iterrows():
    tb_nl += (f'<tr><td><b>{x["name"]}</b> {x.code}</td><td class="n">{x.px:g}<br><small>{x.chg:+.1f}%</small></td>'
              f'<td class="n">{x.nav:g}<br><small>{x.navchg:+.1f}%</small></td><td class="n"><b>{pc(x.prem, 2)}</b></td>'
              f'<td class="n">{pc(x.need0)}</td><td><small>{market_of(x["name"], x.code)}</small></td></tr>')
c_nl = card(f"沒有漲跌幅限制的 ETF:溢價 ≥{MIN_PREM:g}% 共 {len(NL)} 檔", tb_nl + "</table>"
            + '<div class="note">這些沒有跌停價,所以沒有「跌停時還剩多少」可算;「回到淨值要跌」是淨值不動的情況。'
              '海外 ETF 的預估淨值是用前一個海外交易日的收盤估的,溢價裡有一部分只是時差,明天的淨值要看今晚海外收盤,不能用台指期推。</div>',
            "含國外成分")

tb_lv = '<table><tr><th>ETF</th><th>今收</th><th>溢價</th><th>推估淨值</th><th>明天<br>跌停價</th><th>跌停時<br>折溢價</th></tr>'
for _, x in LV.iterrows():
    tail = (f'<td class="n">{x.ld:g}</td><td class="n">{ud(round(x.prem_ld, 1), pc(x.prem_ld))}</td>' if x.lev > 0
            else '<td class="n">—</td><td class="n">—</td>')              # 夜盤跌,反 1 是漲的,不算跌停
    tb_lv += (f'<tr><td><b>{x["name"]}</b> {x.code}</td><td class="n">{x.px:g}<br><small>{x.chg:+.1f}%</small></td>'
              f'<td class="n">{pc(x.prem, 2)}</td><td class="n">{x.nav_t:.2f}<br><small>{(x.nav_t / x.nav - 1) * 100:+.1f}%</small></td>'
              + tail + "</tr>")
c_lv = card("台股正 2 / 反 1", tb_lv + "</table>"
            + f'<div class="note">正 2 跌幅限制 20%、淨值照期貨 {pc(RF, 2)} 的兩倍估;反 1 限制 10%、淨值往上 {abs(RF):.1f}%。'
              "夜盤跌的時候反 1 是漲的,所以不算跌停。</div>", "用日盤結算價算")

tb_big = '<table><tr><th>ETF</th><th>今收</th><th>溢價</th><th>明天<br>跌停價</th><th>跌停時<br>折溢價</th><th>溢價歸零<br>要跌</th></tr>'
for _, x in BIG.iterrows():
    tb_big += (f'<tr><td><b>{x["name"]}</b> {x.code}</td><td class="n">{x.px:g}<br><small>{x.chg:+.1f}%</small></td>'
               f'<td class="n">{pc(x.prem, 2)}</td><td class="n">{x.ld:g}</td>'
               f'<td class="n">{ud(round(x.prem_ld, 1), pc(x.prem_ld))}</td><td class="n">{pc(x.need)}</td></tr>')
c_big = card(f"溢價不到 {MIN_PREM:g}% 但成交量最大的 8 檔", tb_big + "</table>", "對照用")

c_read = card("讀這張表要注意", checks([
    ("wn", "一般 ETF 一律當成跟大盤跌一樣多。高股息型通常跌得比大盤少、科技型跌得多,所以每一檔的實際數字會偏一點"),
    ("wn", "預估淨值是各投信盤後公布的估計值,不是最後的正式淨值;漲停鎖住的成分股是用漲停價算的"),
    ("wn", "夜盤不等於明天開盤。美股收盤、05:00 夜盤收盤都還會變,這張表只回答「照現在的夜盤算」"),
    ("ok", "折溢價會自己收斂是因為有申購買回套利,但套利需要成分股買得到、賣得掉;成分股鎖漲跌停的日子,折溢價可以拖比較久"),
]), extra_cls="risk")

sub = (f"{MD} 收盤溢價 ≥{MIN_PREM:g}% 的有 {len(A) + len(NL) + int((LV.prem >= MIN_PREM).sum())} 檔;台指期夜盤換算現貨 {pc(RS)},"
       f"有跌停限制的照這個跌幅推估,跌停時全部變折價" if mx is not None and int((A.prem_ld > 0).sum()) == 0
       else f"{MD} 收盤溢價 ≥{MIN_PREM:g}% 的 ETF,照台指期夜盤 {pc(RS)} 推估明天")
html = shell_flow(
    title_html=f"ETF 溢價 × 夜盤:<b>{MD} 收盤溢價,明天跌停還剩多少</b>",
    subtitle=sub,
    brand="ETF 折溢價",
    blocks=[("wide", hero), c_num, c_concl, c_nl, c_lv, c_big, c_read],
    footer=(f"素材:證交所 mis 盤後 ETF 預估淨值({MD})、期交所 mis 夜盤報價({N['when']}) · 上市上櫃 ETF · "
            f"產生於 {now_tw():%Y/%m/%d %H:%M} · 本海報為研究筆記非投資建議"),
    kind="scan")
print("saved:", save_poster("ETF溢價", DATE, html))
print(f"night {N['name']} {N['last']:.0f} @ {N['when']}  vs spot {RS:+.2f}%  vs settle {RF:+.2f}%  | limit-up ETFs {n_up}")
print(A[["code", "name", "px", "nav", "prem", "ld", "nav_t", "prem_ld", "need"]].round(2).head(12).to_string(index=False))
print(LV[["code", "name", "px", "nav", "prem", "lim", "ld", "nav_t", "prem_ld"]].round(2).to_string(index=False))
print(NL[["code", "name", "px", "nav", "prem", "chg", "navchg", "need0"]].round(2).to_string(index=False))
