"""利率路徑 —— 沒有點陣圖的時候,用公債殖利率看「市場押利率往哪走」。

想法:兩年期美國公債殖利率 ≈ 市場用錢投票出來的「未來兩年平均政策利率」。
  它比現在的政策利率高 → 市場押升息;比它低 → 押降息。
本檔只做三件事:
  fetch()      用 curl 抓 FRED 公開 CSV 到 data/fred/(Python 連 FRED 會逾時);幾小時內抓過就跳過
  snapshot()   現在的政策利率、各天期殖利率、差距、落在回測表哪一格
  backtest()   1990 年以來每個月底的差距分組 → 之後 12 個月政策利率實際怎麼走
政策利率 = 聯準會目標區間的中間值(2008-12-16 起 DFEDTARU/DFEDTARL;之前是單一目標 DFEDTAR)。
  不用有效利率 DFF 當主角:它月底、季底會跳一天,而且升降息後要等幾天才看得出來。目標檔缺的時候才退回 DFF。
  python -X utf8 rate_path.py fetch   重抓(每日排程在跑;約 15 秒)
  python -X utf8 rate_path.py         印出現在的數字和回測表
頁面:/總經 的「利率路徑」那一塊(只讀 data/fred,不發請求)。研究筆記,非投資建議。
"""
from __future__ import annotations

import os
import subprocess
import sys
import time

import pandas as pd

from twtime import now_tw

BASE = os.path.dirname(os.path.abspath(__file__))
FDIR = os.path.join(BASE, "data", "fred")
CA = os.path.join(BASE, "_ca_bundle.pem")
# 目標區間上下緣、2008 年以前的單一目標、有效利率(備援)、3 個月、6 個月、1 年、2 年、10 年
SERIES = ["DFEDTARU", "DFEDTARL", "DFEDTAR", "DFF", "DGS3MO", "DGS6MO", "DGS1", "DGS2", "DGS10"]
FROZEN = {"DFEDTAR"}        # 2008-12-15 就停止更新的序列:有檔就不再抓
TENORS = [("DGS3MO", "3 個月", 0.25), ("DGS6MO", "6 個月", 0.5), ("DGS1", "1 年", 1.0), ("DGS2", "2 年", 2.0)]
# 差距分組(百分點):(下界, 上界, 名稱);下界含、上界不含。差距一律先四捨五入到小數兩位再分組
BUCKETS = [(-99, -1.0, "低於 −1.0"), (-1.0, -0.5, "−1.0 到 −0.5"), (-0.5, -0.25, "−0.5 到 −0.25"),
           (-0.25, 0.25, "−0.25 到 +0.25"), (0.25, 0.5, "+0.25 到 +0.5"), (0.5, 1.0, "+0.5 到 +1.0"), (1.0, 99, "+1.0 以上")]
NEUTRAL = 3         # 中間那一格的位置:比它小=市場押降息,比它大=押升息
MOVE = 0.2          # 12 個月後政策利率變動超過這麼多才算「升了/降了」(一碼是 0.25)
START = "1990-01-01"
FRESH_HOURS = 7     # fetch() 的閘門:檔案比這個新就不再抓。排程 15:10~23:10 每 2 小時一次 → 一天抓兩次(下午、深夜)
LAG_DAYS = 5        # 某個序列比兩年期殖利率落後超過這麼多天,就不拿來算,並在頁面上講出來


def _last_date(path: str) -> str:
    """CSV 最後一列的日期字串(讀不到回空字串)。"""
    try:
        with open(path, "rb") as f:
            f.seek(max(0, os.path.getsize(path) - 200))
            rows = [x for x in f.read().decode("ascii", "ignore").splitlines() if x.strip()]
        return rows[-1].split(",")[0] if rows else ""
    except OSError:
        return ""


def fetch_fred(sids: list[str], timeout: int = 40) -> dict[str, bool]:
    """抓 FRED 公開 CSV(curl + 專案的憑證包,TLS 驗證開著)。回 {代號: 成功與否}。
    新檔要過四關才會蓋掉舊檔:curl 正常結束、HTTP 200、開頭是 observation_date、最後一筆日期不比舊檔早
    (下載到一半斷線時 curl 仍會印 200,檔案只有半截)。沒過就沿用舊檔。"""
    os.makedirs(FDIR, exist_ok=True)
    res = {}
    for sid in sids:
        out = os.path.join(FDIR, sid + ".csv")
        tmp = out + ".tmp"
        r = subprocess.run(["curl", "-sS", "-m", str(timeout), "--cacert", CA, "-o", tmp, "-w", "%{http_code}",
                            f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}"], capture_output=True, text=True)
        why = ""
        if r.returncode != 0 or r.stdout.strip() != "200":
            why = f"curl {r.returncode} / HTTP {r.stdout.strip()} {r.stderr.strip()[:80]}"
        elif not os.path.exists(tmp) or os.path.getsize(tmp) <= 500:
            why = "檔案太小"
        else:
            with open(tmp, "rb") as f:
                head = f.read(17)
            if head != b"observation_date,":
                why = "開頭不是 observation_date"
            elif _last_date(tmp) < _last_date(out):
                why = f"最後一筆 {_last_date(tmp)} 比舊檔 {_last_date(out)} 還早(下載不完整)"
        if not why:
            os.replace(tmp, out)
        elif os.path.exists(tmp):
            os.remove(tmp)
        res[sid] = not why
        print(sid, "ok" if not why else f"失敗({why}),沿用舊檔")
    return res


def _age_hours(sid: str) -> float:
    p = os.path.join(FDIR, sid + ".csv")
    return (time.time() - os.path.getmtime(p)) / 3600 if os.path.exists(p) else 1e9


def fetch(force: bool = False) -> str:
    """每日排程呼叫。每個時段都會進來,但檔案夠新就不發請求。"""
    need = [s for s in SERIES if force or (_age_hours(s) > FRESH_HOURS and not (s in FROZEN and _age_hours(s) < 1e8))]
    if not need:
        return "利率路徑:剛抓過,跳過"
    res = fetch_fred(need)
    bad = [s for s, ok in res.items() if not ok]
    return f"利率路徑:抓 {len(res)} 個序列" + (f",失敗 {len(bad)} 個({'、'.join(bad)})" if bad else ",全部成功")


def fred(sid: str) -> pd.Series:
    d = pd.read_csv(os.path.join(FDIR, sid + ".csv"))
    d.columns = ["d", "v"]
    d["v"] = pd.to_numeric(d.v, errors="coerce")
    d = d.dropna()
    return pd.Series(d.v.values, index=pd.to_datetime(d.d)).sort_index()


def target_range() -> tuple[pd.Series, pd.Series] | None:
    """目標區間(下緣, 上緣);檔案不在回 None。"""
    try:
        return fred("DFEDTARL"), fred("DFEDTARU")
    except (OSError, ValueError):
        return None


def policy() -> tuple[pd.Series, str]:
    """(政策利率日序列, 來源)。來源 'target'=目標區間中間值;'dff'=退回有效利率最近 5 筆中位數。"""
    tr = target_range()
    if tr is not None:
        mid = (tr[0] + tr[1]) / 2
        try:
            old = fred("DFEDTAR")
            mid = pd.concat([old[old.index < mid.index[0]], mid])
        except (OSError, ValueError):
            pass
        if mid.index[0] <= pd.Timestamp(START):
            return mid, "target"
    return fred("DFF").rolling(5, min_periods=3).median().dropna(), "dff"


def gap_series() -> pd.DataFrame:
    """每個公債交易日:政策利率、2 年期、差距(2 年期 − 政策利率,四捨五入到小數兩位)。"""
    y2 = fred("DGS2")
    pol = policy()[0].reindex(y2.index, method="ffill")
    return pd.DataFrame({"policy": pol, "y2": y2, "gap": (y2 - pol).round(2)}).dropna()


def bucket_of(gap: float) -> int:
    gap = round(gap, 2)
    for i, (lo, hi, _n) in enumerate(BUCKETS):
        if lo <= gap < hi:
            return i
    return len(BUCKETS) - 1


def lean(bucket: int) -> int:
    """這一格的方向:+1 市場押升息、−1 押降息、0 看不出方向。"""
    return (bucket > NEUTRAL) - (bucket < NEUTRAL)


def monthly() -> pd.DataFrame:
    """每個月最後一個公債交易日的差距,和 12 個月後政策利率變了多少(還沒滿 12 個月的是空值)。"""
    g = gap_series()[START:]
    m = g.groupby([g.index.year, g.index.month]).tail(1).copy()
    pol = policy()[0]
    later = pol.reindex(m.index + pd.DateOffset(months=12), method="ffill")
    later[later.index > pol.index[-1]] = float("nan")
    m["chg12"] = later.values - m["policy"].values
    m["bucket"] = [bucket_of(x) for x in m.gap]
    return m


def backtest() -> pd.DataFrame:
    """差距分組 → 之後 12 個月政策利率的變化。月份互相重疊,樣本不獨立。"""
    m = monthly().dropna(subset=["chg12"])
    rows = []
    for i, (_lo, _hi, name) in enumerate(BUCKETS):
        g = m[m.bucket == i]
        if not len(g):
            rows.append({"差距(百分點)": name, "月數": 0})
            continue
        rows.append({"差距(百分點)": name, "月數": len(g),
                     "之後 12 個月升息%": (g.chg12 > MOVE).mean() * 100,
                     "降息%": (g.chg12 < -MOVE).mean() * 100,
                     "沒什麼動%": (g.chg12.abs() <= MOVE).mean() * 100,
                     "利率變化中位數": g.chg12.median(),
                     "最多降": g.chg12.min(), "最多升": g.chg12.max()})
    return pd.DataFrame(rows)


def hit_rates() -> dict:
    """差距偏一邊時(照分組的方向),之後 12 個月方向對的比例。"""
    m = monthly().dropna(subset=["chg12"])
    up, dn = m[m.bucket > NEUTRAL], m[m.bucket < NEUTRAL]
    return dict(n=len(m), first=m.index[0], last=m.index[-1],
                up_n=len(up), up_hit=(up.chg12 > MOVE).mean() * 100 if len(up) else float("nan"),
                dn_n=len(dn), dn_hit=(dn.chg12 < -MOVE).mean() * 100 if len(dn) else float("nan"),
                corr=float(m.gap.corr(m.chg12)))


def snapshot() -> dict:
    """現在的數字。asof=兩年期殖利率的最新日期,差距用同一天的政策利率算。
    warn=要講給使用者聽的資料問題(某個序列落後);pending=政策利率在 asof 之後已經變了、殖利率還沒跟上的那幾天。"""
    g = gap_series()
    pol_s, src = policy()
    last = g.index[-1]
    pol, y2, gap = (float(g[c].iloc[-1]) for c in ("policy", "y2", "gap"))
    warn = []
    if (last - pol_s.index[-1]).days > LAG_DAYS:
        warn.append(f"政策利率的資料只到 {pol_s.index[-1]:%Y/%m/%d},比兩年期殖利率({last:%m/%d})落後——這段期間如果有升降息,差距會算錯。")
    if src == "dff":
        warn.append("目標區間的檔案不在,政策利率暫時用有效利率(最近 5 筆中位數)代替;升降息後要等幾天才會反映。")
    curve = []
    for sid, name, yrs in TENORS:
        try:
            s = fred(sid)
        except (OSError, ValueError):
            continue
        if (last - s.index[-1]).days > LAG_DAYS:
            warn.append(f"{name}期殖利率只到 {s.index[-1]:%Y/%m/%d},先不列。")
            continue
        curve.append(dict(sid=sid, name=name, years=yrs, v=float(s.iloc[-1]), d=s.index[-1]))
    y1 = next((c["v"] for c in curve if c["sid"] == "DGS1"), None)
    # 第 13~24 個月的平均利率 ≈ 2×兩年期 − 一年期(把兩年平均拆成前後兩年)
    fwd = 2 * y2 - y1 if y1 is not None else None
    ago = g[:last - pd.DateOffset(years=1)]
    rng = None
    tr = target_range()
    if tr is not None and src == "target" and len(tr[0]) and len(tr[1]):
        rng = (float(tr[0].iloc[-1]), float(tr[1].iloc[-1]))
    pending = None
    pol_now = float(pol_s.iloc[-1])
    if src == "target" and pol_s.index[-1] > last and abs(pol_now - pol) > 0.01:
        since = pol_s[pol_s.round(4) == round(pol_now, 4)]
        since = since[since.index > last]
        g2 = round(y2 - pol_now, 2)
        pending = dict(policy=pol_now, since=since.index[0], gap=g2, bucket=bucket_of(g2), bucket_name=BUCKETS[bucket_of(g2)][2])
    b = bucket_of(gap)
    return dict(asof=last, policy=pol, policy_src=src, policy_d=pol_s.index[-1], policy_range=rng, y2=y2, gap=gap,
                y1=y1, fwd=fwd, curve=curve, bucket=b, bucket_name=BUCKETS[b][2], lean=lean(b),
                gap_1y=float(ago.gap.iloc[-1]) if len(ago) else None,
                y2_1y=float(ago.y2.iloc[-1]) if len(ago) else None,
                policy_1y=float(ago.policy.iloc[-1]) if len(ago) else None,
                warn=warn, pending=pending, stale_days=(pd.Timestamp(now_tw().date()) - last).days)


def steps(x: float) -> str:
    """百分點換成幾碼(一碼 = 0.25 個百分點)。"""
    n = x / 0.25
    return f"{'升' if n > 0 else '降'}約 {abs(n):.1f} 碼" if abs(n) >= 0.25 else "幾乎不動"


def history(years: int = 5) -> pd.DataFrame:
    g = gap_series()
    return g[g.index[-1] - pd.DateOffset(years=years):]


def turns() -> list[tuple[pd.Timestamp, float]]:
    """近三年差距每個月底的值(給「這一輪什麼時候翻正」那句話用)。"""
    m = monthly()
    m = m[m.index[-1] - pd.DateOffset(years=3):]
    return list(zip(m.index, m.gap))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "fetch":
        print(fetch(force=len(sys.argv) > 2 and sys.argv[2] == "force"))
        sys.exit(0)
    s = snapshot()
    print(f"資料日 {s['asof'].date()}(離今天 {s['stale_days']} 天)|政策利率 {s['policy']:.2f}({s['policy_src']},區間 {s['policy_range']},到 {s['policy_d'].date()})"
          f"|2 年期 {s['y2']:.2f}|差距 {s['gap']:+.2f} → {s['bucket_name']}")
    for c in s["curve"]:
        print(f"  {c['name']:<5} {c['v']:.2f}  比政策利率 {c['v'] - s['policy']:+.2f}  ({c['d'].date()})")
    if s["fwd"] is not None:
        print(f"  第 13~24 個月平均 ≈ {s['fwd']:.2f}  比政策利率 {s['fwd'] - s['policy']:+.2f}({steps(s['fwd'] - s['policy'])})")
    for w in s["warn"]:
        print("  ⚠", w)
    if s["pending"]:
        print("  政策利率已變:", s["pending"])
    print(backtest().round(2).to_string(index=False))
    h = hit_rates()
    print(f"樣本 {h['n']} 個月({h['first'].date()} ~ {h['last'].date()})|押升息的 {h['up_n']} 個月,之後真的升 {h['up_hit']:.0f}%"
          f"|押降息的 {h['dn_n']} 個月,之後真的降 {h['dn_hit']:.0f}%|相關 {h['corr']:.2f}")
