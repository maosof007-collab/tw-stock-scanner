"""
頁面9：總體環境觀測（總經）
================================
核心指標：大盤融資維持率（推估）— 市場槓桿風險溫度計。
越低＝槓桿壓力越大、越接近追繳線(2026-11-24 起 120%,之前 130%)；越高＝籌碼安定。
疊大盤指數看背離。資料：全市場融資餘額 + 收盤（維持率為推估）。
"""
import sys
from pathlib import Path
import pandas as pd
import streamlit as st
import plotly.graph_objects as go
from plotly.subplots import make_subplots

sys.path.insert(0, str(Path(__file__).parent.parent))
from ui_common import THEME
from ui_theme import inject_css, page_header

st.set_page_config(page_title="總經", layout="wide")
inject_css()
from gate import require_login, logout_button
require_login(); logout_button()
page_header("總體環境觀測", "MACRO MONITOR", "🌐")

# ── 📐 每日大盤解析(兩把尺+裁決樹;本機盤後自動產生,git 同步) ──
try:
    import analyst_report as _arx
    if not hasattr(_arx, "list_articles"):
        import importlib as _il
        _arx = _il.reload(_arx)
    _idx_arts = [a for a in _arx.list_articles() if a.get("mode") == "大盤解析"]
    if _idx_arts:
        _a0 = _idx_arts[0]
        _today = str(_a0.get("date", ""))[:10]
        with st.expander(f"📐 大盤解析({_today})— {_a0['title']}", expanded=False):
            _pick = st.selectbox("日期", [a["date"][:10] for a in _idx_arts],
                                 key="idx_map_pick", label_visibility="collapsed") \
                if len(_idx_arts) > 1 else _today
            _sel = next(a for a in _idx_arts if a["date"][:10] == _pick)
            st.markdown(_arx.read_article(_sel["file"]))
except Exception:
    pass

import importlib
import margin_rules as _MRU
import macro as _mc
_MRU = importlib.reload(_MRU)        # 追繳線改了(CALL_LINES 加一列)不用重開 app;先載規則再載 macro
_mc = importlib.reload(_mc)
build_market_margin_series = _mc.build_market_margin_series
margin_status = _mc.margin_status
cache_is_stale = _mc.cache_is_stale


@st.cache_data(ttl=900, show_spinner="讀取大盤融資維持率快取…")
def _series():
    return build_market_margin_series(window_days=500)

c1, c2, c3 = st.columns([1.2, 1, 3])
warn = c1.selectbox("警戒線 %", [150, 180, 170, 160, 140], index=0)
if c2.button("🔄 重新彙整", help="全市場重算約 20-60 秒;每日排程會自動重算,平常不用按"):
    with st.spinner("全市場重算中（約 20-60 秒）…"):
        build_market_margin_series(rebuild=True)
    _series.clear()
    st.rerun()

s = _series()
if cache_is_stale():
    st.caption("⏳ 快取落後於最新融資資料——每日排程會自動重算;急著看最新可按「重新彙整」。")
if s.empty:
    st.warning("尚無融資資料，無法計算大盤融資維持率。請先更新融資（fetch_margin）。")
    st.stop()

last = float(s["ratio"].iloc[-1])
last_date = str(s["date"].iloc[-1].date())
txt, colkey = margin_status(last, warn)
col = THEME.get(colkey, THEME["text"])

# ── KPI ──
k1, k2, k3, k4 = st.columns(4)
k1.markdown(f"<div class='metric-card'><div class='l'>大盤融資維持率(推估)</div>"
            f"<div class='v' style='color:{col}'>{last:.1f}%</div></div>", unsafe_allow_html=True)
k2.markdown(f"<div class='metric-card'><div class='l'>狀態</div>"
            f"<div class='v' style='color:{col};font-size:1.1rem'>{txt}</div></div>", unsafe_allow_html=True)
k3.markdown(f"<div class='metric-card'><div class='l'>融資餘額(總張)</div>"
            f"<div class='v'>{s['margin_lots'].iloc[-1]:,.0f}</div></div>", unsafe_allow_html=True)
k4.markdown(f"<div class='metric-card'><div class='l'>資料日</div>"
            f"<div class='v' style='font-size:1.1rem'>{last_date}</div></div>", unsafe_allow_html=True)

# ── 圖：維持率 + 大盤指數 ──
fig = make_subplots(specs=[[{"secondary_y": True}]])
# 危險區底色（<警戒線）
fig.add_hrect(y0=100, y1=warn, fillcolor=THEME["down"], opacity=0.06, line_width=0)
# 維持率線
fig.add_trace(go.Scatter(x=s["date"], y=s["ratio"], mode="lines",
                         line=dict(color=THEME["accent"], width=2), name="融資維持率(推估)"),
              secondary_y=False)
# 大盤指數（淡）
if s["twii"].notna().any():
    fig.add_trace(go.Scatter(x=s["date"], y=s["twii"], mode="lines",
                             line=dict(color=THEME["muted"], width=1.2, dash="dot"), name="加權指數"),
                  secondary_y=True)
# 參考線
_cl, _pl = _MRU.call_line(), _MRU.relief_line()       # 追繳線:2026-11-24 起 120%;舊制 130% 留一條淡線對照
for y, cc, lab in [(warn, THEME["ma30"], f"警戒 {warn}"),
                   (_cl, THEME["down"], f"追繳 {_cl:.0f}"),
                   *([(_pl, "#B03050", f"舊制追繳 {_pl:.0f}")] if _pl else []),
                   (166.7, THEME["muted"], "基準 166.7")]:
    fig.add_hline(y=y, line_dash="dash", line_color=cc, line_width=1,
                  annotation_text=lab, annotation_position="right",
                  annotation_font=dict(color=cc, size=10), secondary_y=False)

fig.update_layout(
    height=520, template="plotly_dark",
    paper_bgcolor=THEME["bg"], plot_bgcolor=THEME["panel"],
    font=dict(color=THEME["text"], size=12),
    margin=dict(l=10, r=10, t=30, b=10),
    legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
    hovermode="x unified")
fig.update_xaxes(showgrid=True, gridcolor=THEME["grid"])
fig.update_yaxes(title_text="融資維持率 %", gridcolor=THEME["grid"], secondary_y=False)
fig.update_yaxes(title_text="加權指數", showgrid=False, secondary_y=True)
st.plotly_chart(fig, width="stretch")

# ═══════════════ 大盤融資融券日表 + 每日結論 ═══════════════
st.markdown("### 🏦 大盤融資融券（每日結論）")
_mmt = _mc.market_margin_table(days=20)
if not _mmt.empty:
    for line in _mc.market_margin_conclusion(_mmt):
        st.markdown(f"- {line}")

    def _c_chg2(v):
        if isinstance(v, (int, float)) and not pd.isna(v):
            return f"color:{'#FF4D6D' if v > 0 else ('#2BE4A8' if v < 0 else '#647B9C')}"
        return ""
    st.dataframe(
        _mmt.style.map(_c_chg2, subset=[c for c in ["融資增減", "融券增減"] if c in _mmt.columns])
            .format({"加權指數": "{:,.0f}", "融資餘額(張)": "{:,.0f}", "融資增減": "{:+,.0f}",
                     "融券餘額(張)": "{:,.0f}", "融券增減": "{:+,.0f}",
                     "維持率(推估)%": "{:.1f}"}, na_rep="—"),
        width="stretch", hide_index=True, height=420)
    st.caption("融資融券為 TWSE 盤後約 21:00 公布（白天顯示前一日屬正常）；"
               "維持率為全市場加權推估。結算日=台指期每月第三個週三。")
else:
    st.caption("融資融券彙整資料不足。")

st.caption(
    "💡 **怎麼看**：維持率**跌破警戒線並持續走低**＝市場槓桿壓力大、追繳賣壓升高（常見於下跌段）；"
    "**高檔（>175%）**＝籌碼安定但也可能過熱。與加權指數**背離**（指數創高但維持率下滑）要留意。")
st.caption(
    f"⚠️ 維持率為**推估**（成本以 MA60 近似、融資成數 0.6）。融資資料截至 **{last_date}**，"
    "若與今日差多天，代表 fetch_margin 未跟上每日更新。")
if _MRU.note():
    st.caption(f"📌 **{_MRU.note()}**(證交所、櫃買公告;金管會沒有訂調回時間)。圖上的維持率是全市場推估值,"
               "個股和個別帳戶會更早碰到追繳線;斷頭沒有固定的線,是追繳後沒在期限內補足才會被處分。")

# ═══════════════ 利率路徑(沒有點陣圖時,看市場怎麼押)═══════════════
st.markdown("---")
st.markdown("### 🪜 利率路徑(沒有點陣圖時,看市場怎麼押)")


def _rate_path_block():
    import rate_path as _RPM
    _RPM = importlib.reload(_RPM)       # 迭代中:模組改了不用重開 app
    _fd = Path(_RPM.FDIR)
    if not (_fd / "DGS2.csv").exists() or not ((_fd / "DFEDTARU.csv").exists() or (_fd / "DFF.csv").exists()):
        st.caption("還沒有利率資料(data/fred)。每日排程的 rate_path.py fetch 會抓;手動:python -X utf8 rate_path.py fetch")
        return

    @st.cache_data(ttl=3600, show_spinner=False)
    def _rp_all(data_stamp: float, code_stamp: float):
        return _RPM.snapshot(), _RPM.backtest(), _RPM.hit_rates(), _RPM.history(5), _RPM.turns()

    _rs, _rbt, _rh, _rhist, _rturns = _rp_all(
        max(_f.stat().st_mtime for _f in (_fd / f"{_s}.csv" for _s in _RPM.SERIES) if _f.exists()),
        Path(_RPM.__file__).stat().st_mtime)
    _gap = _rs["gap"]
    _gcol = THEME["up"] if _rs["lean"] > 0 else (THEME["down"] if _rs["lean"] < 0 else THEME["muted"])
    _gtxt = "市場押升息" if _rs["lean"] > 0 else ("市場押降息" if _rs["lean"] < 0 else "看不出方向")
    _brow = _rbt.iloc[_rs["bucket"]]
    _has_bt = int(_brow["月數"]) > 0
    if _rs["stale_days"] > 6:
        st.warning(f"利率資料只到 {_rs['asof']:%Y/%m/%d},比今天落後 {_rs['stale_days']} 天——每日排程的 rate_path.py fetch 沒有跑到。"
                   "手動補:python -X utf8 rate_path.py fetch")
    for _w in _rs["warn"]:
        st.warning(_w)
    _rng = _rs["policy_range"]
    _q1, _q2, _q3, _q4 = st.columns(4)
    _q1.markdown("<div class='metric-card'><div class='l'>美國政策利率"
                 + ("(聯準會目標區間)" if _rng else "(有效利率)") + "</div>"
                 + (f"<div class='v'>{_rng[0]:.2f}–{_rng[1]:.2f}%</div>" if _rng else f"<div class='v'>{_rs['policy']:.2f}%</div>")
                 + "<div class='l'>" + (f"中間值 {_rs['policy']:.3f}%|" if _rng else "") + f"{_rs['asof']:%m/%d} 當天"
                 + (f"|一年前 {_rs['policy_1y']:.3f}%" if _rs["policy_1y"] is not None else "") + "</div></div>", unsafe_allow_html=True)
    _q2.markdown(f"<div class='metric-card'><div class='l'>兩年期美國公債殖利率</div>"
                 f"<div class='v'>{_rs['y2']:.2f}%</div>"
                 f"<div class='l'>資料到 {_rs['asof']:%m/%d}"
                 + (f"|一年前 {_rs['y2_1y']:.2f}%" if _rs["y2_1y"] is not None else "") + "</div></div>", unsafe_allow_html=True)
    _q3.markdown(f"<div class='metric-card'><div class='l'>差距(兩年期 − 政策利率)</div>"
                 f"<div class='v' style='color:{_gcol}'>{_gap:+.2f}</div>"
                 f"<div class='l'>{_gtxt}"
                 + (f"|一年前 {_rs['gap_1y']:+.2f}" if _rs["gap_1y"] is not None else "") + "</div></div>", unsafe_allow_html=True)
    _q4.markdown(f"<div class='metric-card'><div class='l'>歷史上差距在「{_rs['bucket_name']}」這一格</div>"
                 + (f"<div class='v' style='font-size:1.05rem'>之後 12 個月升息 {_brow['之後 12 個月升息%']:.0f}%、降息 {_brow['降息%']:.0f}%</div>"
                    f"<div class='l'>{int(_brow['月數'])} 個月|利率變化中位數 {_brow['利率變化中位數']:+.2f}</div>" if _has_bt
                    else "<div class='v' style='font-size:1.05rem'>歷史上沒出現過</div>")
                 + "</div>", unsafe_allow_html=True)

    # 幾句話:政策利率剛變、市場押的路徑、這一輪什麼時候翻的
    _lines = []
    _pd = _rs["pending"]
    if _pd:
        _pb = _rbt.iloc[_pd["bucket"]]
        _lines.append(f"**聯準會 {_pd['since']:%m/%d} 起把政策利率調到中間值 {_pd['policy']:.3f}%**,但兩年期殖利率只公布到 {_rs['asof']:%m/%d}。"
                      f"拿 {_rs['asof']:%m/%d} 的殖利率對新的政策利率粗算,差距約 **{_pd['gap']:+.2f}**,落在「{_pd['bucket_name']}」"
                      + (f"(歷史上之後 12 個月升息 {_pb['之後 12 個月升息%']:.0f}%、降息 {_pb['降息%']:.0f}%)" if int(_pb["月數"]) > 0 else "")
                      + "。上面四張卡是調整前那一天的數字,殖利率更新後會自己對上。")
    _path = " → ".join(f"{_c['name']} {_c['v']:.2f}%" for _c in _rs["curve"])
    if _path:
        _lines.append(f"各天期公債殖利率(可以讀成「到那時為止的平均利率」):政策利率 {_rs['policy']:.3f}% → {_path}。")
    if _rs["fwd"] is not None:
        _fdiff = _rs["fwd"] - _rs["policy"]
        _lines.append(f"拆開來看,市場押一年後到兩年後那一年的平均利率約 **{_rs['fwd']:.2f}%**,比 {_rs['asof']:%m/%d} 的政策利率{'高' if _fdiff > 0 else '低'} {abs(_fdiff):.2f} 個百分點"
                      f"(一碼是 0.25,相當於{_RPM.steps(_fdiff)};長天期本來就會多給一點利息,實際押的幅度比這個小)。")
    _pos = _gap > 0
    _flip = None
    for _d, _g in reversed(_rturns):
        if (_g > 0) != _pos:
            break
        _flip = _d
    if _flip is not None and _rturns and _flip != _rturns[0][0]:
        _lines.append(f"差距從 {_flip:%Y/%m} 月底起一直是{'正' if _pos else '負'}的(最近 13 個月底:"
                      + "、".join(f"{_d:%y/%m} {_g:+.2f}" for _d, _g in _rturns[-13:]) + ")。")
    for _ln in _lines:
        st.markdown(f"- {_ln}")

    # 圖:政策利率 vs 兩年期(同一個刻度)
    _rf = go.Figure()
    _rf.add_trace(go.Scatter(x=_rhist.index, y=_rhist["policy"], mode="lines", name="政策利率",
                             line=dict(color=THEME["ma30"], width=2, shape="hv"), hovertemplate="%{y:.3f}%"))
    _rf.add_trace(go.Scatter(x=_rhist.index, y=_rhist["y2"], mode="lines", name="兩年期公債殖利率",
                             line=dict(color=THEME["accent"], width=2), hovertemplate="%{y:.2f}%"))
    _rf.update_layout(height=340, template="plotly_dark", paper_bgcolor=THEME["bg"], plot_bgcolor=THEME["panel"],
                      font=dict(color=THEME["text"], size=12), margin=dict(l=10, r=10, t=30, b=10), hovermode="x unified",
                      legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0))
    _rf.update_xaxes(showgrid=True, gridcolor=THEME["grid"])
    _rf.update_yaxes(title_text="%", gridcolor=THEME["grid"])
    st.plotly_chart(_rf, width="stretch")
    st.caption("青色線(兩年期)在金色線(政策利率)上面=市場押升息,在下面=押降息;通常是青色線先動。近 5 年。")

    # 回測表:現在落在哪一格
    _rshow = _rbt.copy()
    _rcur = _rs["bucket"]
    _rshow.insert(0, "現在", ["◀ 現在" if _i == _rcur else "" for _i in range(len(_rshow))])
    st.dataframe(
        _rshow.style.apply(lambda _r: ["background-color:rgba(0,229,255,0.12)" if _r.name == _rcur else "" for _ in _r], axis=1)
              .format({"之後 12 個月升息%": "{:.0f}", "降息%": "{:.0f}", "沒什麼動%": "{:.0f}", "利率變化中位數": "{:+.2f}",
                       "最多降": "{:+.2f}", "最多升": "{:+.2f}"}, na_rep="—"),
        width="stretch", hide_index=True)
    _uh, _dh = _rh["up_hit"], _rh["dn_hit"]
    _verdict = ("**押降息比押升息準得多**——市場常常押了升息,後來沒升或反而降。" if _dh - _uh >= 15
                else ("**押升息比押降息準。**" if _uh - _dh >= 15 else "兩邊準確率差不多。"))
    st.caption(f"怎麼讀:{_rh['first']:%Y/%m} 以來每個月底({_rh['n']} 個月)照當時的差距分組,看之後 12 個月政策利率實際變多少;"
               f"變動超過 {_RPM.MOVE} 個百分點才算升或降。月份互相重疊,樣本不是各自獨立。"
               f"差距偏負(押降息)的 {_rh['dn_n']} 個月,之後真的降息 {_dh:.0f}%;偏正(押升息)的 {_rh['up_n']} 個月,之後真的升息 {_uh:.0f}%。{_verdict}"
               "政策利率=聯準會目標區間的中間值(2008 年以前是單一目標);升降息隔天生效,殖利率的資料晚一個交易日,中間那一兩天上面會另外標出來。"
               "資料:聖路易聯準銀行 FRED(DFEDTARU、DFEDTARL、DFEDTAR、DGS3MO、DGS6MO、DGS1、DGS2),"
               "每日排程抓、頁面只讀快取;算法:rate_path.py。研究筆記,非投資建議。")


try:
    _rate_path_block()
except Exception as _e:
    st.caption(f"利率路徑這一塊畫不出來:{_e}(資料在 data/fred;手動重抓:python -X utf8 rate_path.py fetch force)")

# ═══════════════ 大盤本益比河流圖(證交所官方月資料)═══════════════
st.markdown("---")
st.markdown("### 🌊 大盤本益比河流圖")
_MR = None
try:
    import pe_river as _PR
    _my = st.radio("看幾年", [5, 10, 15, 20, 30], index=3, horizontal=True, key="mkt_river_y",
                   format_func=lambda y: "全部(2002/12 起)" if y == 30 else f"{y} 年")
    _MR = _PR.market_series(_my)
except Exception as _e:
    st.caption(f"河流圖算不出來:{_e}")
if not _MR:
    st.caption("還沒有官方大盤本益比資料(data/twse_market_pe.csv)。每日排程的 fetch_twse_pe.py 會補;手動:python -X utf8 fetch_twse_pe.py")
else:
    st.plotly_chart(_PR.figure(
        _MR, title=f"加權指數 本益比河流圖(近 {_MR['years']:.0f} 年)——河道=大盤每點獲利 × 這段期間本益比的分位",
        price_name="加權指數", unit="點", eps_name="每點獲利", now_name="現在"), width="stretch")
    if (_MR["last"] - _MR["base"]).days > 75:
        st.warning(f"官方月資料只到 {_MR['base']:%Y/%m},比最新交易日落後超過兩個月——下面的「現在約幾倍」是拿舊獲利算的,不能用。"
                   "先補資料:python -X utf8 fetch_twse_pe.py")
    if _MR["gaps"]:
        st.warning(f"官方月資料還缺 {len(_MR['gaps'])} 個月({_MR['gaps'][0]} ~ {_MR['gaps'][-1]} 之間),那幾段河道是空的,"
                   "百分位也只用有資料的月份算。每日排程會慢慢補齊(證交所會擋太密的下載)。")
    _nc = _MR["nowcast"]
    _how = (f"已把 {_MR['base']:%m/%d} 之後公布的財報估進去(全體獲利 {(_nc['ratio'] - 1) * 100:+.1f}%,{_nc['n']} 檔)"
            if _nc else f"用 {_MR['base']:%m/%d} 的獲利算,之後公布的財報還沒算進去")
    st.markdown(f"{_MR['last']:%m/%d} 收 **{_MR['close']:,.0f}**|證交所公布 {_MR['base']:%Y/%m} 月底本益比 **{_MR['base_pe']:.2f} 倍**|"
                f"現在約 **{_MR['pe']:.1f} 倍**({_how}),在近 {_MR['years']:.0f} 年排第 **{_MR['rank']:.0f} 百分位**。"
                f"這段期間最低 {_MR['pe_min']:.1f} 倍({_MR['pe_min_d']:%Y/%m})、最高 {_MR['pe_max']:.1f} 倍({_MR['pe_max_d']:%Y/%m})。"
                + (f"本益比超過 {_PR.MKT_PE_CAP} 倍的 {_MR['odd_days']} 個交易日(落在 {_MR['odd']} 之間,獲利崩掉的時候)不列入分位。" if _MR["odd_days"] else ""))
    _mc1, _mc2 = st.columns(2)
    with _mc1:
        st.caption("河道對照:每一層本益比換算成指數(用現在的獲利)")
        st.dataframe(_PR.table(_MR).rename(columns={"對應股價": "對應指數", "離現價%": "離現在%"}),
                     hide_index=True, width="stretch")
    with _mc2:
        st.caption("三個官方估值指標在這段期間的位置(月底值;殖利率越低越貴)")
        st.dataframe(_PR.market_trio(_MR), hide_index=True, width="stretch")
    st.caption("怎麼讀:河道=大盤每點獲利(指數÷本益比)× 這段期間本益比的第 5/25/50/75/95 百分位,顏色越深本益比越高;黑線是加權指數。"
               "本益比是證交所官方月底值(大盤總市值÷全體上市公司近四季稅後純益),月中用上個月底的獲利去除當天指數。"
               "「對應指數」是拿**現在的**獲利去乘——獲利往下修,整條河會一起往下移;獲利在高峰時本益比看起來最便宜,要和股價淨值比一起看。"
               "獲利崩掉的年份(例如 2009)本益比會衝很高,那是分母變小,不是股價貴。資料:證交所上市公司月報,每月第 7 個營業日更新。")

# ═══════════════ 半導體庫存循環燈(台積電的客戶有沒有在堆貨)═══════════════
st.markdown("---")
st.markdown("### 🏭 半導體庫存循環燈(台積電的客戶有沒有在堆貨)")
_CR = {}
try:
    import chip_cycle as _CC
    _CR = _CC.load_raw()
except Exception as _e:
    st.caption(f"庫存循環燈算不出來:{_e}")
if not _CR:
    st.caption("還沒有資料(data/chip_cycle.json)。每日排程會跑;手動:python -X utf8 chip_cycle.py fetch")
else:
    @st.cache_data(ttl=3600, show_spinner=False)
    def _cc_panel(made: str):
        return _CC.panel(_CC.load_raw())

    _CP = _cc_panel(_CR.get("made", ""))
    _cn = int(_CP.core.iloc[-1])
    _cb = _CC.backtest(_CR, _CP)
    _cb0 = _cb[_cb["客戶端亮燈"] == f"{_cn} 顆"]
    _cz = _cb[_cb["客戶端亮燈"] == "0 顆"]
    _hist = (f"2013 年以來亮 {_cn} 顆的月份有 {int(_cb0['月數'].iloc[0])} 個月,台積電之後 6 個月中位數 "
             f"{_cb0['之後 6 個月中位數%'].iloc[0]:+.1f}%、下跌的比例 {_cb0['6 個月下跌的比例%'].iloc[0]:.0f}%"
             f"(一顆都沒亮時是 {_cz['之後 6 個月中位數%'].iloc[0]:+.1f}%、{_cz['6 個月下跌的比例%'].iloc[0]:.0f}%)。" if len(_cb0) and len(_cz) else "")
    _lit = [n for k, n, *_ in _CC.LIGHTS if k in _CC.CORE and bool(_CP[k].iloc[-1])]
    st.markdown(f"客戶端三顆燈現在亮 **{_cn} 顆**" + (f"({'、'.join(_lit)})" if _lit else "") + f"。{_hist}"
                f"台積電 {_CP.index[-1]:%m/%d} 收 {_CP.close.iloc[-1]:,.0f}|資料建立 {_CR.get('made', '')}")
    st.plotly_chart(_CC.figure(_CR, _CP), width="stretch")
    _ct = st.tabs(["現在的燈", "回測:亮幾顆之後怎樣", "歷次修正的亮燈順序", "IC 設計每一檔", "系統組裝每一檔", "美國大客戶", "川湖・銅(測過不採用)"])
    with _ct[0]:
        st.dataframe(_CC.now(_CR, _CP), hide_index=True, width="stretch")
        st.caption("「降溫」= 近 3 個月營收年增率比近 12 個月高點掉四成以上、而且比 3 個月前低(或已轉負還在往下);年增率回頭往上燈就熄。"
                   "「存貨堆高」= 存貨年增率比營收年增率多出門檻以上。月營收每月 10 日更新;季報 3/31、5/15、8/14、11/14 更新。"
                   "年增率在幾百趴的時候(記憶體)之後會被去年基期拉下來,所以多列一個「近 3 月比前 3 月」。")
    with _ct[1]:
        st.caption("每個月底依客戶端三顆燈亮幾顆分組,看台積電之後的報酬(未還原股價、不含股息;月份互相重疊,樣本不獨立)")
        st.dataframe(_cb, hide_index=True, width="stretch")
        st.caption("每顆燈單獨看:亮著的月份和沒亮的月份比。④ 沒有差別;⑤⑥ 亮的時候之後反而比較好——它們是落後指標,亮了股價多半已經跌完。")
        st.dataframe(_CC.each_light(_CR, _CP), hide_index=True, width="stretch")
    with _ct[2]:
        st.caption("台積電每一次從歷史高點跌超過兩成:高點之前最後一個月底哪些燈已經亮、沒亮的在高點後多久才亮。"
                   "2020/01(疫情)、2024/07(日圓套利平倉)高點前一顆都沒亮——事件型的急跌,這組燈看不到。")
        st.dataframe(_CC.episodes(_CR, _CP).set_index("股價高點").T, width="stretch")
    with _ct[3]:
        st.caption("IC 設計 11 檔全部列出,依「存貨年增 − 營收年增」由大到小。存貨天數 = 期末存貨 ÷ 單季銷貨成本 × 91。")
        st.dataframe(_CC.members(_CR, "design"), hide_index=True, width="stretch")
    with _ct[4]:
        st.caption("系統組裝 8 檔全部列出(伺服器/PC 代工與品牌)。")
        st.dataframe(_CC.members(_CR, "system"), hide_index=True, width="stretch")
    with _ct[5]:
        st.caption("台積電的美國大客戶(yfinance 只給近 5 季,沒有長歷史可以回測,所以只列現況、不亮燈)。")
        _ut = _CC.us_table(_CR)
        if len(_ut):
            st.dataframe(_ut, hide_index=True, width="stretch")
        else:
            st.caption("這次沒抓到美股資料。")
    with _ct[6]:
        st.caption("有人拿川湖(伺服器滑軌)股價和銅價當訊號。回測:川湖常比台積電早見高,但「台積電在高點附近、川湖沒跟上」的月份,"
                   "之後 6 個月台積電的報酬和平常一樣;銅背離時只弱一點。所以兩個都只列出來,不亮燈。")
        _o1, _o2 = _CC.others_peaks(_CR, _CP), _CC.others_backtest(_CR)
        if len(_o1):
            st.dataframe(_o1.set_index("台積電高點").T, width="stretch")
            st.dataframe(_o2, hide_index=True, width="stretch")
        else:
            st.caption("還沒有川湖/銅的資料(下次排程會補)。")
    st.caption("怎麼讀:台積電自己的營收和存貨是最後才轉弱的(2022 年股價 1 月見高,它的營收年增到 2023/04 才轉負),先動的是下游客戶,所以燈看的是客戶。"
               "門檻是看過歷史之後定的,真正的庫存修正只有 2015、2022 兩次——這是「歷史上長這樣」,不是保證;"
               "亮燈之後 12 個月的中位數報酬仍然是正的。算法:chip_cycle.py;資料:FinMind 月營收與季報(2012 年起)。研究筆記,非投資建議。")

# ═══════════════ 失土收復率(大跌週期的收復廣度)═══════════════
st.markdown("---")
st.markdown("### 🧭 失土收復率（大跌週期的收復廣度）")

import recovery_rate as _rr
if not hasattr(_rr, "build_text"):
    _rr = importlib.reload(_rr)
_D = Path(__file__).parent.parent / "data"

_rb1, _rb2 = st.columns([1.2, 4])
if _rb1.button("🔄 重算收復率", help="逐檔掃全市場約 1-2 分鐘;每日排程 17:00 後會自動算"):
    with st.spinner("逐檔掃描全市場（約 1-2 分鐘）…"):
        _rr.compute()
    st.rerun()

if not (_D / "recovery_rate.csv").exists():
    st.info("尚無收復率資料——按「重算收復率」產生第一筆（或等每日排程）。")
else:
    _rh = pd.read_csv(_D / "recovery_rate.csv")
    _cur = _rh.iloc[-1]
    _delta = float(_cur["full_pct"]) - float(_rh["full_pct"].iloc[-2]) if len(_rh) > 1 else None
    _stage = _rr._stage(float(_cur["full_pct"]), float(_cur["twii_pos"]), _delta)
    _ref_md = str(_cur["ref_date"])[5:].replace("-", "/")

    r1, r2, r3, r4 = st.columns(4)
    _sub1 = f"較前日 {_delta:+.1f}pp" if _delta is not None else f"樣本 {int(_cur['n'])} 檔"
    r1.markdown(f"<div class='metric-card'><div class='l'>全收復（站回 {_ref_md} 前高）</div><div class='v'>{_cur['full_pct']:.1f}%</div><div class='l'>{_sub1}</div></div>", unsafe_allow_html=True)
    r2.markdown(f"<div class='metric-card'><div class='l'>收復過半（自低點回升 >50%）</div><div class='v'>{_cur['half_pct']:.1f}%</div><div class='l'>樣本 {int(_cur['n'])} 檔</div></div>", unsafe_allow_html=True)
    r3.markdown(f"<div class='metric-card'><div class='l'>大盤自身回升</div><div class='v'>{_cur['twii_pos']:.1f}%</div><div class='l'>週期 {str(_cur['ref_date'])[5:]} 高 → {str(_cur['bot_date'])[5:]} 底（{_cur['twii_dd']:.1f}%）</div></div>", unsafe_allow_html=True)
    r4.markdown(f"<div class='metric-card'><div class='l'>情緒階段判讀（經驗映射）</div><div class='v' style='font-size:1.05rem'>{_stage}</div></div>", unsafe_allow_html=True)

    # 結論行:營收分組差距(=資金挑不挑基本面)+今日新收復
    if pd.notna(_cur.get("rev30_pct")) and pd.notna(_cur.get("revneg_pct")):
        _sp = float(_cur["rev30_pct"]) - float(_cur["revneg_pct"])
        st.markdown(f"- 營收>30% 組收復 **{_cur['rev30_pct']:.1f}%** vs 負成長組 **{_cur['revneg_pct']:.1f}%**（差距 {_sp:+.1f}pp）"
                    f"——7/30 研究裡快彈的乾淨因子是營收;**差距拉開=資金開始挑基本面=第 8 階段確認訊號**")
    _nf = [c for c in str(_cur.get("new_full", "")).split(",") if c and c != "nan"]
    if _nf:
        from data_provider import stock_name as _sn
        st.markdown("- 本日新收復:" + "、".join(f"{c} {_sn(c)}" for c in _nf[:10])
                    + (f" …共 {len(_nf)} 檔" if len(_nf) > 10 else ""))

    # 歷史曲線(逐日累積;剛上線時只有少數點)
    if len(_rh) > 1:
        _fg = go.Figure()
        for _col, _lab, _cc in [("full_pct", "全收復%", THEME["accent"]),
                                ("half_pct", "過半%", THEME["ma30"]),
                                ("twii_pos", "大盤回升%", THEME["muted"])]:
            _fg.add_trace(go.Scatter(x=_rh["asof"], y=_rh[_col], mode="lines+markers",
                                     name=_lab, line=dict(color=_cc, width=2)))
        _fg.update_layout(height=300, template="plotly_dark", paper_bgcolor=THEME["bg"],
                          plot_bgcolor=THEME["panel"], font=dict(color=THEME["text"], size=12),
                          margin=dict(l=10, r=10, t=10, b=10), hovermode="x unified",
                          legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0))
        _fg.update_yaxes(title_text="%", range=[0, 105], gridcolor=THEME["grid"])
        st.plotly_chart(_fg, width="stretch")

    with st.expander("📋 逐檔明細:最接近失土線的候補(未收復、回升幅度前 20)"):
        try:
            _rd = pd.read_csv(_D / "recovery_detail.csv", dtype={"code": str})
            from data_provider import stock_name as _sn2
            _cand = _rd[~_rd["full"]].sort_values("retrace", ascending=False).head(20).copy()
            _cand["名稱"] = _cand["code"].map(_sn2)
            _cand["距失土線%"] = (_cand["last"] / _cand["ref"] - 1) * 100
            _show = _cand.rename(columns={"code": "代碼", "ref": "失土線", "bot": "週期低點",
                                          "last": "收盤", "retrace": "回升幅度", "turn": "日均額(億)"})
            st.dataframe(_show[["代碼", "名稱", "失土線", "週期低點", "收盤", "距失土線%", "回升幅度", "日均額(億)"]]
                         .style.format({"距失土線%": "{:+.1f}", "回升幅度": "{:.0%}"}),
                         width="stretch", hide_index=True, height=420)
            st.caption("回升幅度=自週期低點回升占跌幅比例(100%=收復失土)。全明細在 data/recovery_detail.csv。")
        except Exception as _e:
            st.caption(f"明細讀取失敗:{_e}")

    st.caption(f"💡 **怎麼看**:大盤回升 {_cur['twii_pos']:.0f}% 但全收復只有 {_cur['full_pct']:.1f}%"
               "=指數的 V 是權值股撐的、多數股票還在水下(寬度不足);兩者收斂才是健康回升。"
               "資料日=" + str(_cur["asof"]) + ";每日 17:00 後排程自動更新+推播一則。")

# ═══════════════ 季節性窗口（七月前10日 + 八月後7日）═══════════════
st.markdown("---")
st.markdown("### 📅 季節性窗口（七月前10日 ＋ 八月後7日）")

from macro import seasonal_window
sw = seasonal_window()
if sw is None:
    st.caption("大盤指數資料不足，無法計算季節性。")
else:
    ctext, ckey, chint = sw["current"]
    ccol = THEME.get(ckey, THEME["text"])
    s = sw["stats"]
    c0, c1, c2, c3 = st.columns([1.5, 1, 1, 1])
    c0.markdown(f"<div class='metric-card'><div class='l'>目前位置（{sw['as_of']}）</div>"
                f"<div class='v' style='color:{ccol};font-size:1.15rem'>{ctext}</div>"
                f"<div class='l' style='margin-top:2px'>{chint}</div></div>", unsafe_allow_html=True)
    c1.markdown(f"<div class='metric-card'><div class='l'>七月前10日</div>"
                f"<div class='v' style='color:{THEME['up']}'>{s['jul']['avg']:+.2f}%</div>"
                f"<div class='l'>勝率 {s['jul']['win']:.0f}%</div></div>", unsafe_allow_html=True)
    c2.markdown(f"<div class='metric-card'><div class='l'>八月後7日</div>"
                f"<div class='v' style='color:{THEME['up']}'>{s['aug']['avg']:+.2f}%</div>"
                f"<div class='l'>勝率 {s['aug']['win']:.0f}%</div></div>", unsafe_allow_html=True)
    c3.markdown(f"<div class='metric-card'><div class='l'>合併(17天)</div>"
                f"<div class='v' style='color:{THEME['up']}'>{s['combo']['avg']:+.2f}%</div>"
                f"<div class='l'>勝率 {s['combo']['win']:.0f}% · 最慘 {s['combo']['worst']:+.1f}%</div></div>",
                unsafe_allow_html=True)

    with st.expander("歷年逐年報酬（TWII 實測）"):
        st.dataframe(sw["table"], width="stretch", hide_index=True,
                     column_config={
                         "七月前10日%": st.column_config.NumberColumn(format="%+.2f%%"),
                         "八月後7日%": st.column_config.NumberColumn(format="%+.2f%%"),
                         "合併%": st.column_config.NumberColumn(format="%+.2f%%"),
                     })
    st.caption("💡 FinLab 提出的日曆效應：七月漲幅多集中在**前 10 個交易日**、八月強勢在**最後 7 個交易日**。"
               "本區用我們的大盤指數(TWII)實測——僅為統計現象，**過去成立不保證未來**，仍須配合大盤/籌碼判斷。")
