"""
run_daily.py  ── 每日一鍵執行腳本（最終整合版）

執行順序：
  Step 1  股價 CSV 增量更新            (updater.py)
  Step 2  三大法人買賣超               (fetch_institutional.py)
  Step 2.5 融資融券餘額                (fetch_margin.py)       ← 新增
  Step 3  外資持股比例                 (fetch_fi_holding.py)   ← 新增
  Step 4  集保股權分散表（週四才跑）    (fetch_tdcc.py)         ← 新增
  Step 5  掃描所有策略買入訊號
  Step 6  Line / Email 推播通知

排程建議（Mac/Linux crontab -e）：
  30 18 * * 1-5  cd /你的路徑 && python run_daily.py >> logs/daily.log 2>&1

Windows Task Scheduler：
  程式：python  引數：run_daily.py  起始目錄：/你的路徑
"""

import sys, logging, glob
from pathlib import Path
from datetime import datetime
from twtime import now_tw
from itertools import groupby

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

sys.path.insert(0, str(Path(__file__).parent))

import pandas as pd
import numpy as np

# ── 資料更新模組 ────────────────────────
from updater             import update_all,              DATA_DIR
from fetch_institutional import update_institutional,    INST_DIR
from fetch_margin         import update_margin,           DATA_DIR as MARGIN_DIR
from fetch_fi_holding    import update_all_fi_holding,   DATA_DIR as FI_DIR
from fetch_tdcc          import update_all_tdcc,         DATA_DIR as TDCC_DIR
from notifier            import notify_signals, notify_update_done, load_config

# ════════════════════════════════════════
# 日誌設定
# ════════════════════════════════════════
Path("logs").mkdir(exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(
            f"logs/daily_{now_tw().strftime('%Y%m%d')}.log",
            encoding="utf-8"
        ),
        logging.StreamHandler(sys.stdout),
    ],
)
log = logging.getLogger(__name__)


# ════════════════════════════════════════
# 工具：掃描所有股票代碼
# ════════════════════════════════════════
def get_tickers() -> list[str]:
    """從 data/*.TW.csv + *.TWO.csv 取得股票清單"""
    tw  = sorted(glob.glob("data/*.TW.csv"))
    two = sorted(glob.glob("data/*.TWO.csv"))
    return [Path(f).stem for f in tw + two]

def get_stocks_map() -> dict[str, str]:
    tw  = sorted(glob.glob("data/*.TW.csv"))
    two = sorted(glob.glob("data/*.TWO.csv"))
    return {Path(f).stem: f for f in tw + two}

def load_benchmark() -> pd.Series:
    p = Path("data/benchmark_TWII.csv")
    if not p.exists():
        return pd.Series(dtype=float)
    df = pd.read_csv(p, index_col=0, parse_dates=True)
    idx = pd.to_datetime(df.index)
    df.index = idx.tz_convert(None) if idx.tz is not None else idx
    return df.iloc[:, 0]


# ════════════════════════════════════════
# 工具：計算指標（供掃描用）
# ════════════════════════════════════════
def calc_indicators(df: pd.DataFrame, bm_close: pd.Series) -> pd.DataFrame:
    df = df.copy()
    h, l, c = df["High"], df["Low"], df["Close"]
    tr = pd.concat([(h-l), (h-c.shift()).abs(), (l-c.shift()).abs()],
                   axis=1).max(axis=1)
    df["ATR"]    = tr.rolling(14).mean()
    df["Vol_MA"] = df["Volume"].rolling(20).mean()
    bm = bm_close.reindex(df.index).ffill()
    df["RS"]     = (c / c.shift(60)) / (bm / bm.shift(60)).replace(0, np.nan)
    df["RS_MA"]  = df["RS"].rolling(10).mean()
    return df


# ════════════════════════════════════════
# 工具：訊號掃描
# ════════════════════════════════════════
def scan_signals(strategies_map: dict,
                 stocks_map: dict,
                 bm_eq: pd.Series) -> list[dict]:
    """
    對所有股票 × 所有策略掃描最新一根 K 棒的買入訊號
    回傳清單，每項包含：strategy / ticker / close / stop_loss /
                         rs / state / signal_grade / date
    """
    all_signals = []

    for strategy_name, strategy in strategies_map.items():
        # 使用各策略的預設參數掃描
        params = {k: v["default"] for k, v in strategy.get_params().items()}

        for ticker, csv_path in stocks_map.items():
            try:
                df = pd.read_csv(csv_path, index_col=0, parse_dates=True)
                idx = pd.to_datetime(df.index)
                df.index = idx.tz_convert(None) if idx.tz is not None else idx
                for col in df.columns:
                    df[col] = pd.to_numeric(df[col], errors="coerce")
                df = df.dropna(subset=["Close"])
                if len(df) < 50:
                    continue

                df.attrs["ticker"] = ticker
                bm_s = bm_eq if not bm_eq.empty else pd.Series(1.0, index=df.index)
                df   = calc_indicators(df, bm_s)
                df   = strategy.generate_signals(df, params)

                if "signal" not in df.columns:
                    continue

                last  = df.iloc[-1]
                grade = str(last.get("signal_grade", ""))
                sig   = str(last["signal"])

                # BUY 才推播；PRE-DEF / PRE / SETUP 也記錄但不推播
                if sig == "buy" or grade in ("PRE-DEF", "PRE", "SETUP", "BUY"):
                    sl    = float(last["stop_loss"]) if "stop_loss" in last.index \
                            and not pd.isna(last["stop_loss"]) else 0.0
                    rs    = round(float(last["RS"]), 2) if "RS" in last.index \
                            and not pd.isna(last["RS"]) else 0.0
                    risk  = abs((last["Close"] - sl) / last["Close"] * 100) \
                            if last["Close"] and sl else 0.0
                    all_signals.append({
                        "strategy":     strategy_name,
                        "ticker":       ticker,
                        "close":        round(float(last["Close"]), 1),
                        "stop_loss":    round(sl, 1),
                        "rs":           rs,
                        "risk_pct":     round(risk, 1),
                        "state":        str(last.get("state", "")),
                        "signal_grade": grade if grade else ("BUY" if sig == "buy" else ""),
                        "date":         str(df.index[-1].date()),
                    })
            except Exception as e:
                log.debug(f"  {strategy_name}/{ticker} 掃描失敗: {e}")

    # BUY 等級排最前
    grade_order = {"BUY": 0, "SETUP": 1, "PRE": 2, "PRE-DEF": 3}
    all_signals.sort(key=lambda x: (
        grade_order.get(x["signal_grade"], 9),
        -x["rs"]
    ))
    return all_signals


# ════════════════════════════════════════
# 主流程
# ════════════════════════════════════════
def main():
    today     = now_tw()
    is_thursday = today.weekday() == 3   # 週四才跑集保

    log.info("=" * 60)
    log.info(f"  每日更新流程  {today.strftime('%Y-%m-%d %H:%M (%A)')}")
    log.info("=" * 60)

    tickers = get_tickers()
    if not tickers:
        log.error("找不到 data/*.TW.csv，請先執行 download_tw_stocks.py")
        return

    log.info(f"  共 {len(tickers)} 檔股票")

    # ── Step 1：股價更新 ──────────────────
    log.info("\n[Step 1/6] 股價增量更新...")
    try:
        price_log = update_all(DATA_DIR)
        ok  = (price_log["status"] == "OK").sum()   if price_log is not None and not price_log.empty else 0
        err = (price_log["status"] == "ERROR").sum() if price_log is not None and not price_log.empty else 0
        log.info(f"  ✅ 成功 {ok}  ❌ 失敗 {err}")
    except Exception as e:
        ok = err = 0
        log.error(f"  股價更新失敗: {e}")

    # ── Step 2：三大法人買賣超 ────────────
    log.info("\n[Step 2/6] 三大法人買賣超...")
    try:
        update_institutional(INST_DIR)
        log.info("  ✅ 完成")
    except Exception as e:
        log.warning(f"  ⚠️  失敗（不影響其他功能）: {e}")

    # ── Step 2.5：融資融券餘額 ────────────
    log.info("\n[Step 2.5/6] 融資融券餘額...")
    try:
        update_margin(MARGIN_DIR)
        log.info("  ✅ 完成")
    except Exception as e:
        log.warning(f"  ⚠️  失敗（不影響其他功能）: {e}")

    # ── Step 3：外資持股比例 ──────────────
    log.info("\n[Step 3/6] 外資持股比例...")
    try:
        update_all_fi_holding(tickers)
        log.info("  ✅ 完成")
    except Exception as e:
        log.warning(f"  ⚠️  失敗: {e}")

    # ── Step 4：集保股權分散表（本地落後 >6 天就補，不看星期幾）──
    # 2026-10-06 教案：原「週四限定」錯過一次就整週舊資料；改成每天檢查新鮮度
    _tdcc_stale = True
    try:
        import pandas as _tpd
        _tf = TDCC_DIR / "2330_tdcc.csv"
        if _tf.exists():
            _last = _tpd.to_datetime(_tpd.read_csv(_tf)["date"]).max()
            _tdcc_stale = (_tpd.Timestamp(today) - _last).days > 6
    except Exception:
        pass
    if _tdcc_stale:
        log.info("\n[Step 4/6] 集保股權分散表（本地已逾一週，補抓）...")
        try:
            update_all_tdcc(tickers)
            log.info("  ✅ 完成")
        except Exception as e:
            log.warning(f"  ⚠️  失敗: {e}")
    else:
        log.info("\n[Step 4/6] 集保資料：本地已是最新週，跳過")

    # ── Step 4.4：大盤融資維持率快取重算（總經頁秒開的關鍵）──
    log.info("\n[Step 4.4/6] 大盤融資維持率彙整...")
    try:
        from macro import build_market_margin_series
        s = build_market_margin_series(rebuild=True)
        log.info(f"  ✅ 完成（至 {s['date'].iloc[-1].date() if not s.empty else '無資料'}）")
    except Exception as e:
        log.warning(f"  ⚠️  失敗: {e}")

    # ── Step 4.5：產業新聞掃描（產業趨勢雷達）──
    log.info("\n[Step 4.5/6] 產業新聞掃描...")
    try:
        from fetch_news import fetch_sector_news
        fetch_sector_news(days=2)
        log.info("  ✅ 完成")
    except Exception as e:
        log.warning(f"  ⚠️  失敗: {e}")

    # ── Step 4.55:大戶籌碼 panel(TDCC 有新週時重建)──
    try:
        from big_holder import build_panel
        build_panel()
    except Exception as e:
        log.warning(f"  ⚠️ 大戶panel: {e}")

    # ── Step 4.56:產業樹擴產查核(季報資料;7 天內建過就跳過)──
    try:
        from industry_tree import build_capex
        _cx = build_capex()
        log.info(f"  ✅ 產業樹擴產查核:{len(_cx)} 檔")
    except Exception as e:
        log.warning(f"  ⚠️ 產業樹擴產查核: {e}")

    # ── Step 4.58:權證資金流(當日 call/put 聚合;非交易日自動跳過)──
    try:
        from warrant_flow import fetch_warrant_day, whale_today
        from twtime import now_tw as _nt
        _r = fetch_warrant_day(f"{_nt():%Y%m%d}")
        log.info(f"  ✅ 權證資金流:{'非交易日跳過' if _r is None else f'{len(_r)} 檔標的'}")
        if _r is not None:
            _w = whale_today()
            if len(_w):
                log.info(f"  🐋 鯨魚訊號:{'、'.join(_w['ucode'].head(8))}")
            from warrant_flow import board_log
            log.info(f"  📋 榜單快照:{board_log()} 檔(新進榜追蹤)")
    except Exception as e:
        log.warning(f"  ⚠️ 權證資金流: {e}")

    # ── Step 4.585:ETF 持倉快照 + 我的ETF日檢 ──
    try:
        from etf_holdings import save_daily as _ehs, ETFS as _ETFS
        for _e in _ETFS:
            log.info(f"  📦 {_ehs(_e)}")
        from my_etf import daily_review, refresh_00981a
        refresh_00981a()
        _fn = daily_review()
        if _fn:
            log.info(f"  ✅ 我的ETF日檢:{_fn}")
        from my_etf import enforce_stops
        log.info(f"  🛑 ETF停損執行:{enforce_stops()}")
        from my_etf import autopilot_run
        _ap = autopilot_run()
        if _ap.startswith("rebalanced"):
            log.info(f"  🤖 ETF自動駕駛改組:{_ap}")
    except Exception as e:
        log.warning(f"  ⚠️ ETF追蹤: {e}")

    # ── Step 4.5851:高股息 58 檔快取增量(/我的ETF「🧪 高股息58檔考卷」只讀快取,靠這步補到最新)──
    try:
        sys.path.insert(0, str(Path(__file__).parent / "scripts"))
        import etf58_inception as _e58
        log.info(f"  🧪 高股息58檔:{_e58.update()}")
    except Exception as e:
        log.warning(f"  ⚠️ 高股息58檔快取: {e}")

    # ── Step 4.59:公司行為雷達(分割/面額/減資公告)──
    try:
        from corp_actions import scan_and_log
        _ca = scan_and_log()
        log.info(f"  ✅ 公司行為雷達:{len(_ca)} 筆命中")
    except Exception as e:
        log.warning(f"  ⚠️ 公司行為雷達: {e}")

    # ── Step 4.593:期交所外資期貨淨未平倉(OpenAPI僅回最新日,必須天天累積)──
    # 2026-10-06 系統掃描教案:原本只靠頁面觸發,頁面沒開=斷更;排進每日
    try:
        from taifex_flow import fetch_fi_futures
        _tfd = fetch_fi_futures()
        log.info(f"  🧾 期貨籌碼:累積至 {_tfd['date'].iloc[-1] if len(_tfd) else '無'}")
        # 2026-11-16:OpenAPI 只給最新一日,漏跑的日子永遠缺 → 用期交所網站歷史查詢補洞(含當日)
        from taifex_flow import backfill as _tf_backfill
        _bf = _tf_backfill()
        if _bf:
            log.info(f"  🧾 期貨籌碼補洞:{len(_bf)} 天({_bf[0]}~{_bf[-1]})")
    except Exception as e:
        log.warning(f"  ⚠️ 期貨籌碼: {e}")

    # ── Step 4.594:法說行事曆(同教案:每日強制刷新,駕駛艙徽章靠它)──
    try:
        from conf_calendar import refresh as _cc_refresh
        _ccd = _cc_refresh(force=True)
        log.info(f"  🎤 法說行事曆:{len(_ccd)} 場(至 {_ccd['date'].max() if len(_ccd) else '-'})")
    except Exception as e:
        log.warning(f"  ⚠️ 法說行事曆: {e}")

    # ── Step 4.595:目標價雷達(鉅亨Factset共識速報;feed只留~40篇須天天抓)──
    try:
        from tp_radar import fetch as _tp_fetch
        _tpn = _tp_fetch()
        log.info(f"  ✅ 目標價雷達:本次 {len(_tpn)} 筆(累積於 data/tp_radar.csv)")
    except Exception as e:
        log.warning(f"  ⚠️ 目標價雷達: {e}")

    # ── Step 4.598:中國連動雷達(A股龍頭日K + 對照掃描)──
    try:
        from cn_link import fetch_cn, scan as _cn_scan
        _n = fetch_cn()
        _cd = _cn_scan()
        _hot = _cd[_cd.get("燈號", "").astype(str).str.contains("🔥", na=False)] if len(_cd) else _cd
        log.info(f"  ✅ 中國連動:{_n} 檔A股更新;🔥補漲觀察 {len(_hot)} 檔")
    except Exception as e:
        log.warning(f"  ⚠️ 中國連動: {e}")

    # ── Step 4.599:選擇權模擬倉(期交所結算價洗損益+停損停利警示)──
    try:
        from op_paper import fetch_txo, mark as _op_mark, alerts as _op_alerts
        fetch_txo()
        _op_mark()
        _oa = _op_alerts()
        if len(_oa):
            log.warning("  🚨 模擬倉觸發:" + "、".join(
                f"{r['組合']}{r['腿']}{r['履約價']}{r['警示']}" for _, r in _oa.iterrows()))
        else:
            log.info("  ✅ 選擇權模擬倉:已洗價,無觸發")
    except Exception as e:
        log.warning(f"  ⚠️ 選擇權模擬倉: {e}")

    # ── Step 4.597:美股連動雷達(US族群領先對照)──
    try:
        from us_link import fetch_us, scan as _us_scan
        fetch_us()
        _ud = _us_scan()
        _uh = _ud[_ud["燈號"].astype(str).str.contains("🔥", na=False)] if len(_ud) else _ud
        log.info(f"  🦅 美股連動:🔥台股待跟 {len(_uh)} 檔")
    except Exception as e:
        log.warning(f"  ⚠️ 美股連動: {e}")

    # ── Step 4.5990:迴轉率雷達(高迴轉+隔日沖指紋=禁入名單)──
    try:
        import turnover_radar
        _tv = turnover_radar.scan()
        _nw = int(_tv["隔日沖指紋"].astype(str).str.contains("警戒").sum()) if len(_tv) else 0
        log.info(f"  🌪️ 迴轉率:入榜 {len(_tv)} 檔,🔪警戒 {_nw} 檔")
    except Exception as e:
        log.warning(f"  ⚠️ 迴轉率雷達: {e}")

    # ── Step 4.59905:強勢資金(EOD成交注意力;白底HTML+LINE段落用)──
    try:
        import attention_scan
        log.info(f"  💪 強勢資金+Flex:{attention_scan.push_flex_daily()}")
        import research_rank
        _rr = research_rank.build()
        _rq = research_rank.quiet_rank()
        log.info(f"  🏆 研究排名:{len(_rr)} 檔,榜首 "
                 f"{_rr['名稱'].iloc[0] if len(_rr) else '-'}"
                 f"|🤫 潛伏榜 {len(_rq)} 檔,首位 "
                 f"{_rq['名稱'].iloc[0] if len(_rq) else '-'}")
    except Exception as e:
        log.warning(f"  ⚠️ 強勢資金: {e}")

    # ── Step 4.59906:族群聚集雷達(官方產業廣度+注意力榜產業分布;重產族群強弱海報)──
    # 2026-11-16:資安/資服個股早就上榜,但沒有一層把它們認成同一群;必須排在強勢資金之後
    try:
        import sector_cluster
        log.info(f"  🧲 族群聚集:{sector_cluster.run_daily_step()}")
    except Exception as e:
        log.warning(f"  ⚠️ 族群聚集: {e}")

    # ── Step 4.59903:處置股名單(TWSE;候選池全域排除+ETF持股警示)──
    try:
        from disposal import refresh_current
        _dp = refresh_current()
        log.info(f"  ⛔ 處置中(上市):{len(_dp)} 檔")
    except Exception as e:
        log.warning(f"  ⚠️ 處置名單: {e}")

    # ── Step 4.59905:共振回調掃描(Martin Luk 日線版:共振+錨點+回踩匯聚區)──
    try:
        import resonance_pullback
        _rp = resonance_pullback.scan()
        _na = int((_rp["級"].astype(str).str.startswith("A")).sum()) if len(_rp) else 0
        log.info(f"  🎯 共振回調:A級 {_na} 檔/B級 {len(_rp) - _na} 檔")
    except Exception as e:
        log.warning(f"  ⚠️ 共振回調: {e}")

    # ── Step 4.59907:總經頭條(鉅亨 headline+國際股,風險關鍵詞標記)──
    try:
        from macro_news import fetch as _mn_fetch
        _mn = _mn_fetch()
        log.info(f"  📰 總經頭條:{len(_mn)} 則(風險相關 {sum(1 for x in _mn if x['risk'])})")
    except Exception as e:
        log.warning(f"  ⚠️ 總經頭條: {e}")

    # ── Step 4.59908:大盤風險燈(六訊號匯總;🔴=禁開新倉)──
    try:
        from market_risk import assess
        _mr = assess()
        log.info(f"  🚦 大盤風險燈 {_mr['lamp']}({_mr['score']}分):{';'.join(_mr['reasons'][:3])}")
        from alert_watch import check_and_push
        log.info(f"  📡 哨兵:{check_and_push()}")
        from daily_line import push as _dl_push
        log.info(f"  📰 日報LINE:{_dl_push()}")
    except Exception as e:
        log.warning(f"  ⚠️ 風險燈: {e}")

    # ── Step 4.5991:還沒發動掃描(低檔整理+外資吃貨+未出量)──
    try:
        import quiet_accum
        _qa = quiet_accum.scan(5)
        if len(_qa):
            log.info("  🤫 還沒發動 Top5:" + "、".join(
                f"{r['名稱']}{r['代碼']}" for _, r in _qa.iterrows()))
        else:
            log.info("  🤫 還沒發動:今日無符合")
    except Exception as e:
        log.warning(f"  ⚠️ 還沒發動掃描: {e}")

    # ── Step 4.6:營收反轉雷達(每月10日後新營收公布 → 過期自動重建)──
    log.info("\n[Step 4.6/6] 營收反轉雷達...")
    try:
        from revenue_radar import rebuild_if_stale
        rebuild_if_stale()
        log.info("  ✅ 完成")
    except Exception as e:
        log.warning(f"  ⚠️  失敗: {e}")

    # ── Step 4.7：新聞情緒+信心分數(本機 Claude 引擎;雲端顯示靠 git 同步)──
    log.info("\n[Step 4.7/6] 新聞情緒分析...")
    try:
        import llm as _llm
        from apikey import get_key as _gk
        if _llm._cli_path() or _gk():          # 便宜檢查(engine_status 探測會間歇逾時誤判)
            from analyze_news import run_daily as sentiment_daily
            sentiment_daily(max_items=45)
            run_step("confidence_score.py")
            log.info("  ✅ 情緒+信心分數完成")
        else:
            log.info("  ⏭️ 無 Claude 引擎(雲端/未登入),跳過")
    except Exception as e:
        log.warning(f"  ⚠️  失敗: {e}")

    # ── Step 5：掃描買入訊號 ──────────────
    log.info("\n[Step 5/6] 掃描策略訊號...")
    signals = []
    try:
        from strategies import load_all_strategies
        strategies_map = load_all_strategies()
        stocks_map     = get_stocks_map()
        bm_eq          = load_benchmark()

        log.info(f"  策略：{list(strategies_map.keys())}")
        signals = scan_signals(strategies_map, stocks_map, bm_eq)

        buy_sigs   = [s for s in signals if s["signal_grade"] == "BUY"]
        setup_sigs = [s for s in signals if s["signal_grade"] == "SETUP"]
        pre_sigs   = [s for s in signals if s["signal_grade"] in ("PRE", "PRE-DEF")]

        log.info(f"  BUY={len(buy_sigs)}  SETUP={len(setup_sigs)}  PRE={len(pre_sigs)}")

        if buy_sigs:
            log.info("  ── 今日 BUY 訊號 ──")
            for s in buy_sigs:
                log.info(
                    f"  [{s['strategy'][:14]}] {s['ticker']:8s} "
                    f"收={s['close']:>8.1f}  停={s['stop_loss']:>8.1f}  "
                    f"風險={s['risk_pct']:>4.1f}%  RS={s['rs']:.2f}  {s['state']}"
                )

    except Exception as e:
        log.error(f"  訊號掃描失敗: {e}")
        import traceback; traceback.print_exc()

    # ── Step 5.85:籌碼地圖五關漏斗(少而精候選池)──
    try:
        from mmap_funnel import scan_today
        _mr = scan_today()
        log.info(f"  ✅ 籌碼地圖:{_mr['funnel']} → 候選 {len(_mr['pool'])} 檔")
    except Exception as e:
        log.warning(f"  ⚠️ 籌碼地圖: {e}")

    # ── Step 5.862:全市場 bulk 財報/月營收增量更新(MOPS彙總,進git)──
    try:
        from bulk_fin import refresh_latest
        refresh_latest()
        log.info("  💽 全市場bulk財報:已更新最新月/季")
    except Exception as e:
        log.warning(f"  ⚠️ bulk財報更新: {e}")

    # ── Step 5.8622:內部人(董監)股權異動月報(觀測站 IRB110 靜態檔;只抓快取裡缺的月份,補齊後每月最多兩次請求)──
    try:
        import insider_trades
        log.info(f"  🧑‍💼 內部人異動:{insider_trades.refresh(36, log=lambda *_: None)}")
    except Exception as e:
        log.warning(f"  ⚠️ 內部人異動: {e}")

    # ── Step 5.8621:轉虧為盈+三率三升掃描海報(讀上一步剛更新的 bulk 財報;只讀本機檔、不發請求;只留最新一份)──
    # 2026-11-24 使用者:「不是單次的吧」——季報、月營收、股價一變名單就會變,不能做一次放著
    try:
        import make_poster_turnaround
        log.info(f"  🔄 轉盈掃描:{Path(make_poster_turnaround.main(quiet=True)).name}")
    except Exception as e:
        log.warning(f"  ⚠️ 轉盈掃描: {e}")

    # ── Step 5.8623:論點卡對答案(讀剛更新的月營收/季報;純本機、不連網、不推播;數字沒變不寫檔)──
    # 2026-12-17 使用者:寫過論點的個股每月更新數字、對答案即可,不改文字
    try:
        import thesis_monthly
        _tm = thesis_monthly.run(log=log.info)
        log.info(f"  🧾 論點卡:{len(_tm)} 張已對答案")
    except Exception as e:
        log.warning(f"  ⚠️ 論點卡: {e}")

    # ── Step 5.8635:追蹤股法說簡報增量(finmoconf索引,已有跳過)──
    try:
        from concall import refresh_tracked
        _ncc = refresh_tracked()
        log.info(f"  🎤 法說簡報:新抓 {_ncc} 場")
    except Exception as e:
        log.warning(f"  ⚠️ 法說簡報: {e}")

    # ── Step 5.8637:投顧觀點彙整增量(旺來站,追蹤股∩站上有的,rec沒變跳過)──
    try:
        from advisory_hub import refresh as _ad_refresh
        _nad = _ad_refresh()
        log.info(f"  📰 投顧觀點彙整:更新 {_nad} 檔")
    except Exception as e:
        log.warning(f"  ⚠️ 投顧觀點彙整: {e}")

    # ── Step 5.864:投顧報告收件匣消化(PDF→文字→索引)──
    try:
        from report_inbox import ingest as _ri
        _nri = _ri()
        if _nri:
            log.info(f"  📥 報告收件匣:消化 {_nri} 份新PDF")
    except Exception as e:
        log.warning(f"  ⚠️ 報告收件匣: {e}")

    # ── Step 5.865:追蹤股財報快取匯出(進git,雲端救生圈)──
    try:
        from fundamentals import export_fin_cache, tracked_codes
        _nfc = export_fin_cache(tracked_codes())
        log.info(f"  💾 財報隨行快取:{_nfc} 檔案")
    except Exception as e:
        log.warning(f"  ⚠️ 財報快取匯出: {e}")

    # ── Step 5.87:供應鏈發想日課(找「第二個大甲」,一天一題)──
    try:
        from chain_ideas import generate_daily
        _ci = generate_daily()
        log.info(f"  ⛓️ 供應鏈發想:{_ci or '今日無主角/引擎不可用'}")
    except Exception as e:
        log.warning(f"  ⚠️ 供應鏈發想: {e}")

    # ── Step 5.88:策略衰減儀表(週六重算;免疫系統) ──
    if today.weekday() == 5:
        try:
            from strategy_decay import compute as _sd_compute
            _sdd = _sd_compute()
            _dead = _sdd[_sdd["狀態"].astype(str).str.contains("失效")]["策略"].tolist()
            log.info(f"  ✅ 策略衰減:{len(_sdd)} 策略"
                     + (f";🔴失效中:{'、'.join(_dead)}" if _dead else ";全綠"))
        except Exception as e:
            log.warning(f"  ⚠️ 策略衰減: {e}")

    # ── Step 5.9:全系統資料體檢(🔴 進 log,報告上雲供頁7)──
    try:
        from audit_data import run_audit
        _hd = run_audit()
        _bad = _hd[_hd["狀態"] == "🔴"]
        if len(_bad):
            for _, r in _bad.iterrows():
                log.warning(f"  🔴 體檢:{r['領域']} — {r['說明']}")
        else:
            log.info(f"  ✅ 資料體檢:{len(_hd)} 項全過")
    except Exception as e:
        log.warning(f"  ⚠️ 資料體檢: {e}")

    # ── Step 6：推播通知 ──────────────────
    log.info("\n[Step 6/6] 推播通知...")
    try:
        cfg      = load_config()
        line_on  = cfg["line"]["enabled"]  and bool(cfg["line"]["token"])
        email_on = cfg["email"]["enabled"] and bool(cfg["email"]["user"])

        if line_on or email_on:
            # 6a. 更新完成通知
            notify_update_done(ok, err)

            # 6b. BUY 訊號通知（按策略分組）
            buy_only = [s for s in signals if s["signal_grade"] == "BUY"]
            if buy_only:
                for strat_name, grp in groupby(
                    sorted(buy_only, key=lambda x: x["strategy"]),
                    key=lambda x: x["strategy"]
                ):
                    notify_signals(list(grp), strategy_name=strat_name)
                log.info(f"  ✅ 推播 {len(buy_only)} 個 BUY 訊號")
            else:
                log.info("  今日無 BUY 訊號，不推播")
        else:
            log.info("  推播未啟用（在 config.json 設定 Line Token 或 Gmail）")

    except Exception as e:
        log.error(f"  推播失敗: {e}")

    # ── 終端摘要 ─────────────────────────
    buy_count = len([s for s in signals if s["signal_grade"] == "BUY"])

    print("\n" + "=" * 60)
    print(f"  ✅ 每日更新完成  {today.strftime('%Y-%m-%d %H:%M')}")
    print(f"  股價更新 {ok} 檔  |  BUY訊號 {buy_count} 個")
    if signals:
        print(f"\n  {'等級':<8} {'策略':<16} {'代碼':<10} {'收盤':>8} {'停損':>8} {'風險':>6} RS")
        print("  " + "-" * 58)
        for s in signals:
            print(
                f"  {s['signal_grade']:<8} {s['strategy'][:14]:<16} "
                f"{s['ticker']:<10} {s['close']:>8.1f} "
                f"{s['stop_loss']:>8.1f} {s['risk_pct']:>5.1f}% "
                f"{s['rs']:>5.2f}"
            )
    print("=" * 60)


if __name__ == "__main__":
    main()
