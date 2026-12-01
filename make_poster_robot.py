# -*- coding: utf-8 -*-
"""族群海報:機器人(人形 + 工業/協作/服務機器人 + 關鍵零組件)全名單,用月營收排名。
起因:2026-12-01 使用者:「幫我開始好好整理機器人族群 應該是快發動 有展覽嗎? 針對所有機器人族群 寫一份海報 所有喔 然後用營收來排名」。

名單與角色是 2026-12-01 逐家上網查證的結果(寫在樹檔 data/industry_trees/robot.json,跟 /產業樹 神經圖共用;●=開過原文、?=只看到摘要或第三方說法),會過期。
營收、股價、量能每次重產時即時算(robot_group.py,只讀本機檔)。
  等級  A=公司自己說已出貨或接單    B=公司自己說開發/送樣/驗證/展示中,還沒有營收
        C=只被媒體或投顧列進名單,找不到公司說法      查了沒查到的放 NOLINK(不進排名)
客戶連結(誰供貨給誰、每條各自的證據等級 A 公司自己說/B 法人報告/C 媒體點名)也在樹檔的 map.links,海報只放濃縮版,完整互動圖在 /產業樹?tree=robot(tree_map.py)。
排名用「近 3 個月合計營收年增」;表頭可以點,改用單月營收、單月年增、累計年增或股價欄位排序。
注意:營收是整家公司的營收,不是機器人營收——所以每一列都附等級、角色,公司有講機器人占比的寫在角色後面。

手動重跑:python -X utf8 make_poster_robot.py      驗證點:印出的「彙總」= 海報右上角四個大數字;
單檔數字 = python -X utf8 robot_group.py show <代號>"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

import robot_group as rg
from poster import bignums, card, checks, row, save_poster, shell_flow, slink, ud
from twtime import now_tw

# 名單的唯一來源是樹檔 data/industry_trees/robot.json 的樹幹(跟 /產業樹 的神經圖共用,改名單只改那一個檔)。
# 樹幹每一段 {stage, what, members};成員列 = [代號, 名稱, 角色, ✓/?, 等級, 機器人占營收(沒揭露留空)]
TREE = Path(__file__).parent / "data" / "industry_trees" / "robot.json"
_tree = json.loads(TREE.read_text(encoding="utf-8"))
SEGS = [(g["stage"], g.get("what", "")) for g in _tree["trunk"]]          # 段落(照機器人身上的位置,由裡到外):(名稱, 白話)
LV = {"A": "有出貨", "B": "開發中", "C": "只在名單"}
LV_TIP = {"A": "公司自己說已出貨或接單", "B": "公司自己說開發、送樣、驗證或展示中,還沒有營收", "C": "只被媒體或投顧列進名單,找不到公司說法"}
U = "未揭露"

# (段落, 代號, 名稱, 角色, 機器人占營收, 等級, 查證)
MEMBERS: list[tuple] = [(g["stage"], str(m[0]), m[1], m[2], (m[5] if len(m) > 5 and m[5] else U), (m[4] if len(m) > 4 else "C"), (m[3] if len(m) > 3 else "?"))
                        for g in _tree["trunk"] for m in g["members"]]
# 客戶連結(誰供貨給誰、每條各自的證據等級)也在樹檔:map.links;完整互動圖在 /產業樹?tree=robot
_MAP = _tree.get("map", {})
CAMPS = {c["id"]: c for c in _MAP.get("camps", [])}
LINKS: dict[str, list] = {}
for _l in _MAP.get("links", []):
    LINKS.setdefault(str(_l["code"]), []).append(_l)
MAP_URL = "/產業樹?tree=robot"
# 查過、沒查到機器人說法的(不進排名)。格式「代號 名稱」,用 | 分開;括號是備註
NOLINK_RAW = {
    "關節傳動與機械件": "2228 劍麟|3178 公準|4535 至興|5288 豐祥-KY|4560 強信-KY|2235 謚源|3162 精確|6829 千附精密|8383 千附|1560 中砂|4510 高鋒|4513 福裕|4533 協易機|8996 高力|1598 岱宇|2062 橋椿|4581 光隆精密-KY|7732 金興精密|7788 松川精密|4549 桓達",
    "馬達、電源、線束、散熱、被動元件": "1503 士電|1506 正道|2421 建準|3211 順達|3323 加百裕|6412 群電|2301 光寶科|3533 嘉澤|3217 優群|6205 詮欣|3605 宏致|5457 宣德|6290 良維|2327 國巨*|6230 尼得科超眾|3653 健策|6282 康舒|3015 全漢|2457 飛宏|6558 興能高|2474 可成|3013 晟銘電|1569 濱川|5243 乙盛-KY|4942 嘉彰|8499 鼎炫-KY|3042 晶技|2484 希華|6449 鈺邦|2472 立隆電|3026 禾伸堂|2428 興勤|6224 聚鼎|2059 川湖|3501 維熹|3324 雙鴻|2383 台光電|8155 博智|3550 聯穎|3388 崇越電|3338 泰碩",
    "晶片、鏡頭、視覺、工業電腦": "3034 聯詠|8016 矽創|6415 矽力*-KY|6138 茂達|5471 松翰|6202 盛群|3014 聯陽|6462 神盾|8261 富鼎|3035 智原|6732 昇佳電子|3530 晶相光|2458 義隆|4952 凌通|6494 九齊|3122 笙泉|3588 通嘉|8081 致新|6435 大中|3317 尼克森|5299 杰力|5425 台半|3362 先進光|6209 今國光|3504 揚明光|6658 聯策|3563 牧德|3455 由田|3030 德律|3356 奇偶|3669 圓展|6456 GIS-KY|3673 TPK-KY|6245 立端|6206 飛捷|8076 伍豐|8114 振樺電|3564 其陽|6570 維田|7721 微程式|6792 詠業|3221 台嘉碩|3591 艾笛森|6799 來頡|6643 M31",
    "整機、代工、設備": "2376 技嘉|3706 神達|2312 金寶|3167 大量|2360 致茂|6591 動力-KY|6196 帆宣|8064 東捷|3498 陽程|2467 志聖|5443 均豪|6187 萬潤|6640 均華|7769 鴻勁|8033 雷虎|2634 漢翔|2371 大同|3293 鈊象|3481 群創|4906 正文|6669 緯穎|6870 騰雲|6603 富強鑫",
}
# 興櫃、未上市或系統沒有資料(只列名):(名稱, 狀態, 角色, 查證)
OFFBOARD: list[tuple] = [
    ("盟英", "未上市", "盟立、和大轉投資;諧波減速機、關節模組", "✓"),
    ("中光電投控", "2026/9 由中光電(5371)轉為投控(3718);系統清單還是舊代號,沒有股價", "子公司做自主移動機器人,報導稱已打入封測廠", "?"),
    ("高明鐵 4573", "興櫃,系統沒有資料", "精密滑台、致動器;記者列為「具延伸條件」", "✓"),
    ("東佑達 7942", "興櫃(2026/8 登錄),系統沒有資料", "電動缸、滑台;記者列為「具延伸條件」", "✓"),
    ("利茗機械", "未上市", "諧波、RV 減速機(報導說法)", "?"),
    ("優士特精密", "掛牌狀態沒查到", "螺桿傳動,法人點名", "?"),
    ("歐特明 2256", "興櫃", "3D 立體視覺相機模組", "?"),
    ("三鋒科技", "未上市", "六軸力感測器,沒有出貨數字", "?"),
    ("原見精機、利永環球", "未上市", "觸覺感測、電子皮膚", "?"),
    ("鈦隼生技", "未上市(已簽上市輔導)", "腦部手術導航機器人", "?"),
    ("炳碩生醫", "未上市", "脊椎手術機器人,逾 500 例", "?"),
    ("寰聖國際", "興櫃(長園科子公司)", "自主移動機器人用的鋰鐵電池", "?"),
    ("安圖斯 7875", "興櫃(宏碁子公司)", "代理式 AI 加具身智能方案", "?"),
    ("四零四科技", "掛牌狀態沒查到", "伺服與驅動馬達(名單式提及)", "✓"),
    ("東擎 7710", "系統清單沒有這個代號;報導稱 2026/10 下旬掛牌,沒有確認", "工業電腦,產品已用於自主移動機器人,沒有具名客戶", "?"),
]
# 展覽與事件(2026-12 ~ 2027-12):(日期, 名稱, 地點, 查證, 備註)
CAL: list[tuple] = [
    ("2026/12/9~12/11", "SEMICON Japan", "東京", "?", "半導體展;今年有沒有機器人專區沒查到(去年有人形機器人舞台)"),
    ("2027/1/6~1/9", "CES 消費電子展", "拉斯維加斯", "✓", "<b>最近的一個</b>。去年人形機器人是焦點,38 家參展商有 21 家來自中國"),
    ("2027/1 下旬(未公布)", "特斯拉第四季法說", "—", "?", "新版人形機器人發表會多次延後,沒有確定日期;公司稱外部客戶最快 2027 年底拿到"),
    ("2027/3/2~3/6", "TIMTOS 台北工具機展", "台北", "✓", "兩年一屆"),
    ("2027/3/15~3/18", "NVIDIA GTC", "聖荷西", "✓", "輝達機器人平台通常在這裡更新;同站另一頁寫 3/14 開始"),
    ("2027/4/5~4/8", "漢諾威工業展", "漢諾威", "✓", ""),
    ("2027/5/10~5/13", "Automate 美國自動化展", "拉斯維加斯", "?", "第三方彙整,官網沒讀到"),
    ("2027/6/1~6/4", "COMPUTEX 台北國際電腦展", "台北", "✓", "三大主題含「機器人與智慧移動」"),
    ("2027/6/22~6/25", "automatica 慕尼黑自動化展", "慕尼黑", "✓", "兩年一屆"),
    ("2027/7(未公布)", "世界人工智慧大會", "上海", "?", "2026 年是 7/17~7/20"),
    ("2027/8/4~8/7(未確認)", "台北國際自動化工業大展(同期有機器人展)", "台北", "?", "只有第三方彙整站,比往年早兩週,要等主辦單位確認"),
    ("2027/8/18 起", "世界機器人大會", "北京", "?", ""),
    ("2027/12/1~12/4", "東京國際機器人展 iREX", "東京", "✓", "<b>全球最大的機器人展</b>,兩年一屆;上一屆是 2025/12/3~12/6"),
]
# 歷年開展日(算展前展後用);CES/TIMTOS/GTC/COMPUTEX 直接讀「季節與展覽」海報的那一份。
# 自動化展:2017/2020/2022/2024/2026 有報導摘要,其餘年份憑記憶;iREX:2017/2022/2023/2025 有主辦單位文件,其餘憑記憶。
EXTRA_EXPO: list[dict] = [
    dict(name="台北國際自動化工業大展", dates={2016: "2016-08-31", 2017: "2017-09-06", 2018: "2018-08-29", 2019: "2019-08-21", 2020: "2020-08-19",
                                     2021: "2021-12-15", 2022: "2022-08-24", 2023: "2023-08-23", 2024: "2024-08-21", 2025: "2025-08-20", 2026: "2026-08-19"}),
    dict(name="東京國際機器人展 iREX", dates={2015: "2015-12-02", 2017: "2017-11-29", 2019: "2019-12-18", 2022: "2022-03-09", 2023: "2023-11-29", 2025: "2025-12-03"}),
]
USE_SEASON = ("CES", "TIMTOS 台北工具機展", "NVIDIA GTC", "COMPUTEX 台北國際電腦展")

CSS = ("<style>.rk{font-size:12.5px;width:100%}.rk th,.rk td{padding-left:5px;padding-right:5px}.rk th{cursor:pointer;white-space:nowrap;user-select:none}.rk th.on{color:#b3261e}"
       ".rk th.on::after{content:' ▼'}.rk th.on.asc::after{content:' ▲'}.rk td{white-space:nowrap;vertical-align:top}"
       ".rk td.co{white-space:normal;min-width:150px}.rk td.co small{color:#5b6673}.rk td.n{text-align:right}.rk td.n small{color:#5b6673;font-weight:400}"
       ".sgt{display:inline-block;padding:0 5px;border:1px solid #c5ccd6;border-radius:4px;font-size:11px;color:#3b4654;white-space:nowrap}"
       ".lv{display:inline-block;padding:0 6px;border-radius:9px;font-size:11.5px;font-weight:700;color:#fff;white-space:nowrap}"
       ".lv.lA{background:#b3261e}.lv.lB{background:#2f6db5}.lv.lC{background:#8a94a0}"
       ".gd{display:inline-block;min-width:15px;text-align:center;padding:0 3px;margin:0 2px 0 5px;border-radius:4px;font-size:10.5px;font-weight:700;color:#fff;line-height:15px}"
       ".gd.gA{background:#0e7490}.gd.gB{background:#2563eb}.gd.gC{background:#8a94a0}.gd.tn{background:none;color:#5b6673;outline:1px dashed #8a94a0;outline-offset:-1px}"
       ".rk td.co small.cu{color:#1f2a37}"
       ".lim{color:#b3261e;font-weight:700}.sg td{white-space:nowrap}.sg td.w{white-space:normal}"
       ".tr13{display:flex;align-items:flex-end;gap:3px;height:100px;margin:4px 0 2px}.tr13 div{flex:1;text-align:center;font-size:10.5px;color:#5b6673}"
       ".tr13 i{display:block;margin:0 auto 2px;width:78%;background:#2f6db5;border-radius:3px 3px 0 0}.tr13 b{display:block;font-size:10.5px;color:#1f2a37}</style>")
JS = ("<script>document.querySelectorAll('table.rk').forEach(function(t){var hs=t.querySelectorAll('th');hs.forEach(function(h,i){"
      "if(!h.dataset.s)return;h.addEventListener('click',function(){var asc=h.classList.contains('on')&&!h.classList.contains('asc');"
      "hs.forEach(function(x){x.classList.remove('on','asc')});h.classList.add('on');if(asc)h.classList.add('asc');"
      "var rs=[].slice.call(t.tBodies[0].rows);rs.sort(function(a,b){var x=parseFloat(a.children[i].dataset.v),y=parseFloat(b.children[i].dataset.v);"
      "if(isNaN(x))x=-1e18;if(isNaN(y))y=-1e18;return asc?x-y:y-x});rs.forEach(function(r,k){r.children[0].textContent=k+1;t.tBodies[0].appendChild(r)})})})});</script>")


def nolink() -> list[tuple]:
    out = []
    for grp, raw in NOLINK_RAW.items():
        for s in raw.split("|"):
            c, n = s.strip().split(" ", 1)
            out.append((grp, c, n))
    return out


def pc(x, d: int = 0) -> str:
    return "—" if x is None or x != x else f"{x:+.{d}f}%"


def udp(x, d: int = 0) -> str:
    return "—" if x is None or x != x else ud(round(float(x), d), f"{x:+.{d}f}%")


def num(x, d: int = 1) -> str:
    if x is None or x != x:
        return "—"
    return f"{x:,.0f}" if abs(x) >= 100 else f"{x:.{d}f}"


def td(v, html: str, cls: str = "n") -> str:
    dv = "" if v is None or v != v else f' data-v="{float(v):.4f}"'
    return f'<td class="{cls}"{dv}>{html}</td>'


def mark(m: str) -> str:
    return "●" if m == "✓" else "?"


def med(s) -> float:
    s = pd.to_numeric(s, errors="coerce").dropna()
    return float(s.median()) if len(s) else np.nan


def _score(l: dict) -> int:
    """一條連結的強度:已供貨(不是 tent)優先,再看等級 A>B>C。"""
    return (0 if l.get("tent") else 10) + "CBA".index(l["grade"])


def cust(code: str) -> str:
    """排名表公司欄下面那一行:這檔對每個終端陣營最好的一條證據。"""
    best: dict[str, dict] = {}
    for l in LINKS.get(code, []):
        if l["camp"] not in best or _score(l) > _score(best[l["camp"]]):
            best[l["camp"]] = l
    if not best:
        return '<br><small class="cu">客戶:沒查到</small>'
    items = sorted(best.values(), key=_score, reverse=True)
    return '<br><small class="cu">客戶:' + " ".join(
        f'<span class="gd g{l["grade"]}{" tn" if l.get("tent") else ""}">{l["grade"]}</span>{CAMPS[l["camp"]].get("short", "")}' for l in items) + "</small>"


def camp_table(T: pd.DataFrame) -> str:
    """終端陣營 × 台股:哪幾檔有人說已出貨、接單或被採用(A/B 級),哪幾檔只是被點名或還在送樣洽談。"""
    out = ('<table style="font-size:12.5px"><tr><th>終端陣營</th><th>現況(2026/12/01 查)</th><th>有人說已出貨、接單或被採用<br><small>A 公司自己說|B 法人報告</small></th>'
           "<th>只被媒體點名,或還在送樣、洽談、合作</th></tr>")
    for cid, c in CAMPS.items():
        firm, soft = {}, {}
        for code, ls in LINKS.items():
            mine = [l for l in ls if l["camp"] == cid]
            if not mine or code not in T.index:
                continue
            b = max(mine, key=_score)
            (firm if (not b.get("tent") and b["grade"] in "AB") else soft)[code] = b
        def names(d: dict) -> str:
            return "、".join(f'{slink(k, T.name[k])}<small>({v["grade"]})</small>' for k, v in sorted(d.items(), key=lambda kv: -_score(kv[1]))) or "—"
        out += (f'<tr><td style="white-space:nowrap"><b>{c["name"]}</b><br><small>{len(firm)}+{len(soft)} 檔</small></td><td><small>{c.get("status", "") or "—"}</small></td>'
                f"<td>{names(firm)}</td><td>{names(soft)}</td></tr>")
    return out + "</table>"


def frame(S: pd.DataFrame) -> pd.DataFrame:
    M = pd.DataFrame(MEMBERS, columns=["seg", "code", "name", "role", "share", "lv", "mk"]).set_index("code")
    return M.join(S)


def rank_table(T: pd.DataFrame, full: bool = True) -> str:
    """T 已照預設欄位排好。full=False 是給開發中/只在名單用的精簡版(少兩欄)。"""
    hd = [("#", ""), ("公司|段落|在機器人做什麼", ""), ("等級", ""), ("營收(億)", "1"), ("年增", "1"), ("近3月年增", "1")]
    hd += [("累計年增", "1"), ("營收狀態", "1")] if full else [("累計年增", "1")]
    hd += [("近2日", "1"), ("20日", "1"), ("高點以來", "1"), ("均額(億)", "1")]
    out = '<table class="rk"><thead><tr>' + "".join(
        f'<th{" data-s=1" if s else ""}{" class=on" if h == "近3月年增" else ""}>{h}</th>' for h, s in hd) + "</tr></thead><tbody>"
    for i, (c, x) in enumerate(T.iterrows(), 1):
        st, sv = [], 0
        if x.hi:
            st.append("<b>歷史新高</b>")
            sv = 100
        elif x.hi12:
            st.append("近12月新高")
            sv = 50
        if x.up_n >= 3:
            st.append(f"連{int(x.up_n)}月年增")
        sv += min(int(x.up_n), 40)
        lim = ' <span class="lim">漲停</span>' if x.lim1 == True else ""
        dis = ' <span class="lim">處置中</span>' if x.disposal else ""
        share = f'<br><small><b>占比:{x.share}</b></small>' if x.share != U else ""
        cells = [f"<td>{i}</td>",
                 f'<td class="co"><b>{slink(c, x["name"])}</b> {c} <span class="sgt">{x.seg}</span>{dis}<br><small>{x.role}</small>{share}{cust(c)}</td>',
                 f'<td title="{LV_TIP[x.lv]}"><span class="lv l{x.lv}">{LV[x.lv]}</span> {mark(x.mk)}</td>',
                 td(x.rev, num(x.rev)), td(x.yoy1, udp(x.yoy1)), td(x.yoy3, f"<b>{udp(x.yoy3)}</b><br><small>前3月 {pc(x.yoy3_prev)}</small>")]
        cells += [td(x.ytd, udp(x.ytd)), td(sv, "<br>".join(st) or "—", "")] if full else [td(x.ytd, udp(x.ytd))]
        cells += [td(x.d2, udp(x.d2, 1) + lim), td(x.r20, udp(x.r20)), td(x.since, udp(x.since)), td(x.amt20, num(x.amt20, 2 if x.amt20 < 1 else 1))]
        out += "<tr>" + "".join(cells) + "</tr>"
    return out + "</tbody></table>"


def seg_table(T: pd.DataFrame) -> str:
    out = ('<table class="sg" style="font-size:12.5px"><tr><th>段落</th><th>檔數<br><small>出貨/開發/名單</small></th><th>近3月營收年增<br><small>中位數</small></th>'
           "<th>年增為正</th><th>近2日<br><small>中位數</small></th><th>高點以來<br><small>中位數</small></th><th>近 3 月營收年增前三名</th></tr>")
    for seg, what in SEGS:
        g = T[T.seg == seg]
        if not len(g):
            continue
        n = [int((g.lv == k).sum()) for k in LV]
        y = g.yoy3.dropna()
        top = "、".join(f"{slink(c, x['name'])} {pc(x.yoy3)}" for c, x in g.sort_values("yoy3", ascending=False).head(3).iterrows() if x.yoy3 == x.yoy3)
        out += (f'<tr><td><b>{seg}</b><br><small style="white-space:normal">{what}</small></td><td class="n"><b>{len(g)}</b><br><small>{"/".join(map(str, n))}</small></td>'
                f'<td class="n"><b>{udp(med(g.yoy3))}</b></td><td class="n">{int((y > 0).sum())}/{len(y)}</td>'
                f'<td class="n">{udp(med(g.d2), 1)}</td><td class="n">{udp(med(g.since))}</td><td class="w">{top}</td></tr>')
    return out + "</table>"


def trend_bars(tr: pd.DataFrame) -> str:
    mx = max(1.0, float(tr.med.clip(lower=0).max()))
    out = '<div class="tr13">'
    for ym, x in tr.iterrows():
        h = max(2.0, max(0.0, float(x.med)) / mx * 62)
        out += (f'<div title="{ym}:{int(x.n)} 家,年增為正 {x.pos:.0f}%"><b>{x.med:+.0f}%</b>'
                f'<i style="height:{h:.0f}px{";background:#9aa5b1" if x.med < 0 else ""}"></i>{str(ym)[2:4]}/{str(ym)[5:]}</div>')
    return out + "</div>"


def expos() -> list[dict]:
    import make_poster_season as ms
    return [dict(name=e["name"], dates=e["dates"]) for e in ms.EXPO if e["name"] in USE_SEASON] + EXTRA_EXPO


def main() -> str:
    codes = [m[1] for m in MEMBERS]
    NL = nolink()
    sl = pd.read_csv("data/stock_list.csv", dtype=str).set_index("code")["name"]
    bad = [f"{c} 名單寫「{n}」清單是「{sl.get(c, '沒有這個代號')}」" for _, c, n, *_ in MEMBERS if sl.get(c) != n]
    bad += [f"{c} 重複" for c in sorted(set(codes)) if codes.count(c) > 1]
    bad += [f"{c} {n}(沒查到名單)清單是「{sl.get(c, '沒有這個代號')}」" for _, c, n in NL if sl.get(c) != n]
    bad += [f"{c} {n} 同時在名單和沒查到名單" for _, c, n in NL if c in codes]
    bad += [f"{m[1]} 段落「{m[0]}」不在 SEGS" for m in MEMBERS if m[0] not in dict(SEGS)]
    bad += [f"{m[1]} 等級「{m[5]}」" for m in MEMBERS if m[5] not in LV]
    if bad:
        raise SystemExit("名單有問題(家規:代號必先查證):\n" + "\n".join(bad))
    T = frame(rg.stats(codes))
    mk = rg.market()
    last = mk["date"]
    stale = T[T.date != last]
    if len(stale):
        print("== 股價不是最新一天 ==", stale["name"].tolist())
    ym = T.ym.dropna().mode().iloc[0]
    core = T[T.lv == "A"]
    rest = T[T.lv != "A"]
    nlv = {k: int((T.lv == k).sum()) for k in LV}

    # ── 彙總 ──
    cy = core.yoy3.dropna()
    acc = int((core.yoy3 > core.yoy3_prev).sum())
    his = core[core.hi == True]                                     # noqa: E712
    lim = T[T.lim1 == True].sort_values("d2", ascending=False)      # noqa: E712
    lim2 = T[T.lim2 >= 2]
    above = int((T.above60 == True).sum())                          # noqa: E712
    d2m, r20m, sim = med(T.d2), med(T.r20), med(T.since)
    beat2 = int((T.d2 > mk["d2"]).sum())
    vr = med(T.vr)

    # ── 展覽前後 ──
    E = rg.expo_study(list(core.index), expos())
    eg = E.groupby("expo", sort=False).agg(n=("pre", "count"), pre=("pre", "median"), prew=("pre", lambda s: int((s > 0).sum())),
                                           pn=("post", "count"), post=("post", "median"), postw=("post", lambda s: int((s > 0).sum())))
    pre_w, post_w = float((E.pre > 0).mean()), float((E.post.dropna() > 0).mean())

    # ── 主角:鏈上位置 + 結論 ──
    c_seg = card(f"🦾 機器人鏈上位置:{len(T)} 檔分 {T.seg.nunique()} 段", seg_table(T)
                 + '<div class="note">檔數下面三個數字=有出貨/開發中/只在名單。營收是整家公司的月營收,不是機器人營收。'
                   f"高點以來=大盤 {mk['peak']:%m/%d} 高點那天到現在(大盤 {pc(mk['since'])});近 2 日大盤 {pc(mk['d2'], 1)}。點公司名稱開個股頁。</div>",
                 f"營收 {ym}|股價 {last:%m/%d}")
    top5 = "、".join(f"{x['name']} {pc(x.yoy3)}" for _, x in core.sort_values("yoy3", ascending=False).head(5).iterrows())
    c_sum = card("結論(重點先看)", bignums([
        ("查到機器人說法的", f"{len(T)} 檔", f"有出貨 {nlv['A']}|開發中 {nlv['B']}|只在名單 {nlv['C']};另 {len(NL)} 檔沒查到"),
        ("近3月營收年增(中位)", pc(float(cy.median())), f"有出貨的 {len(cy)} 檔;{int((cy > 0).sum())} 檔為正"),
        ("近2日漲幅(中位)", pc(d2m, 1), f"大盤 {pc(mk['d2'], 1)};{beat2}/{int(T.d2.notna().sum())} 檔贏大盤"),
        ("今天漲停", f"{len(lim)} 檔", f"連兩天漲停 {len(lim2)} 檔")]) + checks([
        ("ok", f"<b>營收在成長</b>:有出貨的 {len(cy)} 檔,近 3 個月合計營收年增中位數 {pc(float(cy.median()))},{acc} 檔比前 3 個月更快,"
               f"{len(his)} 檔 {int(ym[5:])} 月營收創 2019 年以來新高。前五名:{top5}"),
        ("ok" if d2m > mk["d2"] else "wn", f"<b>這兩天已經在動</b>:到 {last:%m/%d} 的兩個交易日,{len(T)} 檔中位數 {pc(d2m, 1)}(大盤 {pc(mk['d2'], 1)}),"
               f"漲停 {len(lim)} 檔" + (":" + "、".join(lim["name"]) if len(lim) else "")
               + f"(其中有出貨的 {int((lim.lv == 'A').sum())} 檔)。量沒有全面放大:今天成交量的中位數是 20 日均量的 {vr:.1f} 倍"),
        ("wn", f"<b>位置還在低檔</b>:20 日中位數 {pc(r20m, 1)}(大盤 {pc(mk['r20'], 1)}),高點以來 {pc(sim)}(大盤 {pc(mk['since'])});"
               f"站上季線的只有 {above}/{int(T.above60.notna().sum())} 檔"),
        ("wn", f"<b>展覽:最近是 1/6 的 CES</b>,最大的東京機器人展要到 2027/12。歷年 {len(eg)} 個展、{len(E)} 個「展×年」樣本,"
               f"展前 {rg.PRE} 日這群贏過全部個股的比例 {pre_w * 100:.0f}%、展後 {rg.POST} 日 {post_w * 100:.0f}%——看不出展覽行情"),
        ("xx", f"營收排名排的是<b>整家公司</b>:公司有講機器人占比的只有 {int((T.share != U).sum())} 家({'、'.join(T[T.share != U]['name'])}),其餘都沒揭露"),
    ]), "●=開過原文 ?=只看到摘要", extra_cls="grow")

    # ── 終端陣營 × 台股(客戶連結濃縮) ──
    nl = sum(len(v) for v in LINKS.values())
    nfirm = sum(1 for v in LINKS.values() for l in v if l["grade"] == "A" and not l.get("tent"))
    c_camp = card(f"🧠 誰供貨給誰:{len(LINKS)} 檔查到客戶連結,共 {nl} 條(每條各自標證據等級)", camp_table(T)
                  + f'<div class="note">括號是那一條證據的等級:A=公司自己說(法說、年報、具名主管)、B=券商或研究機構報告、C=媒體點名或傳聞。公司自己說已出貨、接單或被採用的共 {nfirm} 條,'
                    "其中多數沒說客戶是誰。<b>點名特斯拉的全部是媒體或法人,沒有一家公司自己承認。</b>「輝達實體 AI 平台」是採用它的平台做產品,不是賣東西給輝達。"
                    f'每一條的原話、日期、來源,以及落地關卡、上游瓶頸、產品力比較、成本結構:<a class="sl" href="{MAP_URL}" target="_blank" rel="noopener"><b>打開互動神經圖(產業樹頁)</b></a>。</div>',
                  "2026/12/01 逐家查證")

    # ── 排名表 ──
    c_rank = card(f"🏆 營收排名:公司自己說已出貨或接單的 {len(core)} 檔(照近 3 個月合計營收年增排;點表頭可改用別的欄位排)",
                  rank_table(core.sort_values("yoy3", ascending=False, na_position="last"))
                  + f'<div class="note">單月營收={ym}。近3月年增=最近 3 個月合計 ÷ 去年同 3 個月;下面小字「前3月」=再往前 3 個月同一個算法,上面比下面大就是在加速。'
                    "累計年增=今年 1 月到最新月 ÷ 去年同期。歷史新高=2019 年以來單月最高。近2日、20日是股價漲跌;20日均額是成交值。"
                    "公司名稱下面是它在機器人做什麼;有「占比」的是公司自己講的機器人營收比重,沒寫就是沒揭露;最下面一行是客戶(A/B/C 是證據等級,虛框=還沒供貨)。</div>",
                  f"營收到 {ym}")
    c_rest = card(f"⏳ 還沒有機器人營收的 {len(rest)} 檔:開發中 {nlv['B']} 檔、只在名單 {nlv['C']} 檔(同樣照近 3 個月營收年增排)",
                  rank_table(rest.sort_values("yoy3", ascending=False, na_position="last"), full=False)
                  + '<div class="note"><b>開發中</b>=公司自己說在開發、送樣、驗證或展示,還沒有營收;<b>只在名單</b>=只被媒體或投顧列進概念股,找不到公司說法。'
                    "這一張的營收年增跟機器人沒有關係,只是告訴你公司本業現在好不好。</div>")

    # ── 這兩天誰在動、營收趨勢 ──
    tr = rg.rev_trend(list(core.index))
    mover = T.sort_values("d2", ascending=False).head(15)
    c_move = card("📈 這兩天誰在動(近 2 日漲幅前 15 名)", '<table style="font-size:12.5px"><tr><th>公司</th><th>等級</th><th>近2日</th><th>量÷均量</th><th>高點以來</th><th>近3月營收</th></tr>' + "".join(
        f'<tr><td style="white-space:nowrap"><b>{slink(c, x["name"])}</b> {c}</td><td><span class="lv l{x.lv}">{LV[x.lv]}</span></td><td class="n" style="white-space:nowrap">{udp(x.d2, 1)}'
        + (' <span class="lim">漲停</span>' if x.lim1 == True else "") + f'</td><td class="n">{x.vr:.1f} 倍</td>'
        f'<td class="n">{udp(x.since)}</td><td class="n">{udp(x.yoy3)}</td></tr>' for c, x in mover.iterrows()) + "</table>"
        + f'<div class="note">大盤近 2 日 {pc(mk["d2"], 1)}、20 日 {pc(mk["r20"], 1)}、高點以來 {pc(mk["since"])}。量÷均量=今天成交量 ÷ 20 日均量;近3月營收=近 3 個月合計營收年增。兩天的漲幅不等於趨勢;家規:爆量後不追、跌停與處置股不碰。</div>')
    c_trend = card("📊 族群營收年增:有出貨的這群,每個月的中位數", trend_bars(tr)
                   + f'<div class="note">每根=那個月這群公司營收年增的中位數。最新 {tr.index[-1]}:{int(tr.n.iloc[-1])} 家裡 {tr.pos.iloc[-1]:.0f}% 年增為正,'
                     f"合計營收年增 {tr.tot.iloc[-1]:+.0f}%(合計會被鴻海拉著走,所以看中位數)。11 月營收 12/10 前公布。</div>")

    # ── 產業現況(查證摘要) ──
    c_now = card("🧭 產業現況:量產時間點落在 2027~2028 年", checks([
        ("ok", "●<b>有數字的</b>:上銀 11 月法說稱拿到美系人形大廠五位數支數的小型線軌訂單、2027 年初出貨(同批送樣的滾珠螺桿沒被採用),機器人占營收約 12%;慧友機器人視覺約 25%;鈞興智能傳動 10.3%;凌華 7~8%;和椿 7.7%;正淩 3~4%"),
        ("wn", "<b>共同時間點是 2027 試量產、2028 放量</b>:凌華、圓剛、友通、慧友、瀚荃都指向 2027 年中到年底;信邦新廠 2027 下半年投產"),
        ("xx", "<b>延後的</b>:●達明人形到客戶端試用落在 2027 上半年,雙足版由「2026 下半年」改口「最快 2027 年初」;●上銀雙臂物流機器人延到年底;?特斯拉新版人形發表會多次延後"),
        ("wn", "?<b>點火事件</b>:特斯拉第三季法說稱加州廠人形機器人進入初期量產、外部客戶最快 2027 年底拿到;中國股市 11/10 機器人概念近 40 檔漲停,台股反應較小"),
        ("wn", "●<b>台廠對特斯拉:沒有一家公司自己說供貨</b>。盟立、亞光、創意、台積電、瑞昱是媒體或法人點名(盟立不評論);和大董事長的原話是「要爭取訂單」;也沒有任何一家說在台灣組裝整機"),
        ("wn", "<b>晶片、電池、散熱</b>這幾段 2026 年的公司說法幾乎全在 AI 伺服器,查不到機器人營收"),
        ("ok", "?<b>政策</b>:智慧機器人產業推動方案 2026~2029 年投入 200 億;國家智慧機器人研究中心 4 月在台南沙崙揭牌"),
        ("xx", "?<b>大環境</b>:研究機構稱 2026 上半年全球人形機器人出貨逾 2.2 萬台,前五名都是中國廠"),
    ]), "2026/12/01 查")

    # ── 展覽 ──
    te = '<table style="font-size:12.5px"><tr><th>日期</th><th>展覽/事件</th><th>備註</th></tr>' + "".join(
        f'<tr><td style="white-space:nowrap">{mark(m)} {d}</td><td><b>{n}</b>' + (f"<br><small>{w}</small>" if w != "—" else "") + f'</td><td><small>{note}</small></td></tr>'
        for d, n, w, m, note in CAL) + "</table>"
    c_cal = card("🎪 有展覽嗎?2026/12 ~ 2027/12 行事曆", te + '<div class="note">●=讀過主辦單位或通訊社的頁面;?=只看到第三方彙整或摘要,日期可能會改。</div>', "2026/12/01 查")
    ts = (f'<table style="font-size:12.5px"><tr><th>展覽</th><th>樣本年數</th><th>展前 {rg.PRE} 日超額(中位)</th><th>贏的年數</th>'
          f"<th>展後 {rg.POST} 日超額(中位)</th><th>贏的年數</th></tr>") + "".join(
        f'<tr><td><b>{k}</b></td><td class="n">{int(x.n)}</td><td class="n">{udp(x.pre, 1)}</td><td class="n">{int(x.prew)}/{int(x.n)}</td>'
        f'<td class="n">{udp(x.post, 1)}</td><td class="n">{int(x.postw)}/{int(x.pn)}</td></tr>' for k, x in eg.iterrows()) + "</table>"
    c_expo = card("🔍 歷年展覽前後,這群股票有沒有比別人強", ts
                  + f'<div class="note">超額=有出貨這 {len(core)} 檔的等權報酬 − 全部個股等權報酬(用今天的名單回頭算,早年有些公司還沒掛牌)。'
                    f"展前=開展前 {rg.PRE} 個交易日到前一天;展後=開展前一天到之後第 {rg.POST} 個交易日。自動化展和東京機器人展的歷年開展日有幾年是憑記憶,"
                    "差一兩天不影響 20 日的結果。</div>")

    # ── 沒查到、沒有資料 ──
    body = ""
    for grp in NOLINK_RAW:
        body += f"<div style=\"margin:2px 0 6px\"><b>{grp}</b>:" + "、".join(f"{slink(c, n)} {c}" for g, c, n in NL if g == grp) + "</div>"
    c_no = card(f"🚫 查過但沒查到機器人說法的 {len(NL)} 檔(不進排名)", f'<div style="font-size:12.5px;line-height:1.7">{body}</div>'
                + '<div class="note">「沒查到」是這次搜尋沒有找到公司說法或報導,不等於確定無關(桓達是公司自己澄清沒有跨足機器人的計畫)。這些常被掛進機器人名單,所以列出來。</div>', extra_cls="risk")
    c_off = card(f"📎 興櫃、未上市或系統沒有資料的 {len(OFFBOARD)} 家(只列名)", '<table style="font-size:12.5px"><tr><th>公司</th><th>狀態</th><th>做什麼</th></tr>' + "".join(
        f"<tr><td style=\"white-space:nowrap\"><b>{n}</b></td><td><small>{s}</small></td><td>{mark(m)} {r}</td></tr>" for n, s, r, m in OFFBOARD) + "</table>"
                 + '<div class="note">興櫃與未上市的狀態是對證交所的證券代號清單(2026/12/01);「未上市」只代表這個簡稱不在上市、上櫃、興櫃三份清單裡。</div>')
    c_risk = card("讀這張表要注意", checks([
        ("wn", "<b>營收不是機器人營收</b>:有揭露機器人占比的公司很少;沒寫占比的就是公司沒講"),
        ("wn", "等級是照查到的說法分的:「有出貨」多半是公司在法說或受訪時講的,沒有訂單金額可以對;標 ? 的只看到摘要,沒有開原文"),
        ("wn", "公司欄最下面一行「客戶」=這檔對各終端陣營最好的一條證據:A 公司自己說、B 法人報告、C 媒體點名或傳聞;<b>虛框=只說到送樣、洽談、合作,還沒供貨</b>。每一條的原話與來源在互動神經圖"),
        ("wn", f"名單與角色是 2026/12/01 查的,會過期;營收到 {ym},股價到 {last:%m/%d}"),
        ("wn", "排名是體檢不是買單:年增高的不一定是機器人帶動,這兩天漲多的也可能只是跌深反彈"),
        ("ok", "單檔數字可以對:<code>python -X utf8 robot_group.py show 代號</code>"),
    ]), extra_cls="risk grow")

    html = shell_flow(
        title_html="機器人<b>族群</b>總整理:誰的營收在長",
        subtitle=(f"{len(T)} 檔全名單用月營收排名:有出貨的 {len(core)} 檔近 3 月營收年增中位數 {pc(float(cy.median()))};"
                  f"近 2 日中位數 {pc(d2m, 1)}(大盤 {pc(mk['d2'], 1)})、今天漲停 {len(lim)} 檔;最近的展覽是 1/6 CES"),
        brand="機器人鏈",
        blocks=[("wide", CSS + row([c_seg, c_sum], "21")), ("wide", c_camp), ("wide", c_rank), ("wide", row([c_move + c_now + c_risk, c_cal + c_expo + c_trend])), ("wide", c_rest),
                ("wide", c_no), ("wide", c_off + JS)],
        footer=f"{now_tw():%Y/%m/%d} · 名單:逐家上網查證(2026/12/01);營收:月營收到 {ym};股價:系統日線到 {last:%m/%d} · 研究筆記,非投資建議",
        kind="group")
    print("== 彙總 ==", dict(n=len(T), lv=nlv, nolink=len(NL), core=len(core), yoy3_med=round(float(cy.median()), 1), pos=int((cy > 0).sum()), acc=acc, hi=len(his),
                           d2_med=round(d2m, 1), mkt_d2=round(mk["d2"], 1), beat2=beat2, lim=len(lim), lim2=len(lim2), above60=above,
                           r20=round(r20m, 1), since=round(sim, 1), vr=round(vr, 1), pre_w=round(pre_w, 3), post_w=round(post_w, 3)))
    print(eg.round(1).to_string())
    return str(save_poster("機器人", f"{now_tw():%Y%m%d}", html))


if __name__ == "__main__":
    print(main())
