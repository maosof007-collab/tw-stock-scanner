# -*- coding: utf-8 -*-
"""tree_map.py — 產業樹的「神經圖」:終端客戶 → 零組件節點 → 個股,每條線都標證據等級。只讀樹檔,不發請求。
起因:2026-12-01 使用者貼了一張人形機器人供應鏈互動圖(Threads),說「我們要到達這種水準」。
我們原本的機器人海報只有「誰在名單、營收多少」,缺的是「誰供貨給誰、憑什麼這樣說」。

樹檔(data/industry_trees/<slug>.json)多一個 map 區塊就會在 /產業樹 最上面畫出這張圖:
  camps        終端陣營 [{id, name, sub, color, status, next, tw_named, grade, date, src, flag}]
  gates        落地關卡 [{id, title, status, next, camps:[陣營 id], grade, date, src, flag, minor}](minor=true 只列在分頁、不畫在圖上;bottlenecks 同)
  rows         零組件節點,一列一層 [{name, nodes:[{id, name, sub, members:[代號]}]}](代號必須在樹幹成員裡)
  bottlenecks  上游瓶頸 [{id, title, text, who, nodes:[節點 id], grade, src, flag}]
  links        客戶連結 [{code, camp, customer, grade, what, date, src, flag, node(可省), tent}]
               tent=true:有說法,但說的不是已出貨、接單、被採用(送樣、洽談、展示、平台合作、爭取中)→ 圖上畫虛線、標「還沒供貨」
  specs        產品力 {代號: {text, date, src, flag}}
  bom          成本結構 [{item, text, grade, src, flag}]
  takeaways    讀圖結論 [文字]
  status       樹幹成員第 5 欄(等級代碼)的中文 {"A": "有出貨", ...};成員列 = [代號, 名稱, 角色, ✓/?, 等級, 占比]
證據等級(每條連結各自標):A=公司自己說(法說、年報、重訊、具名主管)  B=券商或研究機構報告  C=媒體點名、傳聞、未具名
flag:✓=開過原文  ?=只看到摘要或第三方轉述

手動檢查:python -X utf8 tree_map.py show robot            印出各陣營、各等級的連結數與查核結果
          python -X utf8 tree_map.py html robot <輸出檔>   寫出單獨的 HTML(截圖檢查版面用)
          (不帶參數只印這段說明)"""
from __future__ import annotations

import json
import sys

import pandas as pd

GRADES = {"A": "公司自己說", "B": "法人報告", "C": "媒體點名或傳聞"}
GRADE_TIP = {"A": "法說會、年報、重大訊息,或具名主管受訪", "B": "券商或研究機構的報告(含媒體轉述)", "C": "媒體點名、市場傳聞、論壇,或未具名消息"}
LIGHT = dict(bg="#FFFFFF", card="#F7F8FA", card2="#FFFFFF", border="#E2E6EC", grid="#ECEEF3", text="#1A1D24", muted="#6B7686",
             accent="#0E7490", up="#D0342C", down="#188A50", gold="#B45309", blue="#2563EB")


def stocks(tree: dict) -> dict[str, dict]:
    """樹幹+枝葉成員 → {代號: {name, role, flag, lv, share, seg}}(一檔掛多段時取第一次出現的)。"""
    out: dict[str, dict] = {}
    for key in ("trunk", "branches"):
        for seg in tree.get(key, []):
            for m in seg.get("members", []):
                c = str(m[0])
                if c not in out:
                    out[c] = dict(name=m[1], role=m[2], flag=m[3] if len(m) > 3 else "?", lv=m[4] if len(m) > 4 else "",
                                  share=m[5] if len(m) > 5 else "", seg=seg.get("stage", ""))
    return out


def validate_map(tree: dict) -> list[str]:
    """回傳問題清單(空=全過)。家規:代號必先查證;每條連結都要有等級與查證標記。"""
    mp = tree.get("map") or {}
    S = stocks(tree)
    camps = {c["id"] for c in mp.get("camps", [])}
    nodes: dict[str, list] = {}
    for r in mp.get("rows", []):
        for n in r.get("nodes", []):
            if n["id"] in nodes:
                bad_dup = f"節點 id 重複:{n['id']}"
                return [bad_dup]
            nodes[n["id"]] = [str(c) for c in n.get("members", [])]
    bad = []
    placed = {c for ms in nodes.values() for c in ms}
    bad += [f"節點 {k} 的 {c} 不在樹幹成員裡" for k, ms in nodes.items() for c in ms if c not in S]
    bad += [f"{c} {S[c]['name']} 沒有放進任何節點" for c in S if c not in placed]
    for i, l in enumerate(mp.get("links", [])):
        tag = f"連結 #{i + 1} {l.get('code')}→{l.get('camp')}"
        if str(l.get("code")) not in S:
            bad.append(f"{tag}:代號不在樹幹成員裡")
        if l.get("camp") not in camps:
            bad.append(f"{tag}:沒有這個陣營")
        if l.get("grade") not in GRADES:
            bad.append(f"{tag}:等級要是 A/B/C")
        if l.get("flag") not in ("✓", "?"):
            bad.append(f"{tag}:沒標 ✓ 或 ?")
        if l.get("node") and l["node"] not in nodes:
            bad.append(f"{tag}:沒有節點 {l['node']}")
    bad += [f"關卡 {g.get('title')} 指到不存在的陣營 {c}" for g in mp.get("gates", []) for c in g.get("camps", []) if c not in camps]
    bad += [f"瓶頸 {b.get('title')} 指到不存在的節點 {n}" for b in mp.get("bottlenecks", []) for n in b.get("nodes", []) if n not in nodes]
    bad += [f"產品力 {c} 不在樹幹成員裡" for c in (mp.get("specs") or {}) if c not in S]
    return bad


def summary(tree: dict) -> dict:
    """給人對數字用:連結數、各等級、各陣營檔數、沒有任何客戶連結的檔數。"""
    mp = tree.get("map") or {}
    S = stocks(tree)
    L = pd.DataFrame(mp.get("links", []), columns=["code", "camp", "customer", "grade", "what", "date", "src", "flag", "node"])
    by_camp = {c["id"]: int(L[L.camp == c["id"]].code.nunique()) for c in mp.get("camps", [])}
    return dict(stocks=len(S), links=len(L), grade={g: int((L.grade == g).sum()) for g in GRADES}, opened=int((L.flag == "✓").sum()), tent=int(sum(1 for x in mp.get("links", []) if x.get("tent"))),
                linked=int(L.code.nunique()), unlinked=len(S) - int(L.code.nunique()), by_camp=by_camp,
                nodes=sum(len(r.get("nodes", [])) for r in mp.get("rows", [])), gates=len(mp.get("gates", [])),
                bottlenecks=len(mp.get("bottlenecks", [])), specs=len(mp.get("specs") or {}), bom=len(mp.get("bom", [])))


def payload(tree: dict, R: pd.DataFrame | None = None) -> dict:
    """給前端的資料。R=industry_tree.readings() 的結果(可省;有的話每檔附營收與股價讀數)。"""
    mp = tree.get("map") or {}
    S = stocks(tree)

    def f(code: str, col: str):
        if R is None or code not in R.index or col not in R.columns:
            return None
        v = R.loc[code, col]
        if v is None or v != v:
            return None
        if isinstance(v, str):
            return v
        return bool(v) if str(getattr(v, "dtype", type(v).__name__)).startswith("bool") else round(float(v), 2)

    for c, s in S.items():
        s.update(yoy3=f(c, "yoy3"), yoy3p=f(c, "yoy3_prev"), r20=f(c, "r20"), off=f(c, "off_hi"), kind=f(c, "rev_kind"), hi=f(c, "rev_hi"))
    asof = ""
    if R is not None and "date" in R.columns and R["date"].notna().any():
        asof = str(R["date"].dropna().max())
    rev = ""
    if R is not None and "rev_ym" in R.columns and R["rev_ym"].notna().any():
        rev = str(R["rev_ym"].dropna().max())
    return dict(title=tree.get("title", ""), updated=tree.get("updated", ""), question=tree.get("question", ""), asof=asof, rev=rev,
                stocks=S, camps=mp.get("camps", []), gates=mp.get("gates", []), rows=mp.get("rows", []), bottlenecks=mp.get("bottlenecks", []),
                links=mp.get("links", []), specs=mp.get("specs") or {}, bom=mp.get("bom", []), takeaways=mp.get("takeaways", []),
                status=mp.get("status") or {}, grades=GRADES, grade_tip=GRADE_TIP, sources=tree.get("sources", []))


def build_html(tree: dict, R: pd.DataFrame | None = None, theme: dict | None = None, standalone: bool = False) -> str:
    th = dict(LIGHT)
    th.update(theme or {})
    data = json.dumps(payload(tree, R), ensure_ascii=False).replace("</", "<\\/")
    css = _CSS
    for k, v in th.items():
        css = css.replace(f"__{k}__", v)
    body = f"<style>{css}</style>{_BODY}<script>{_JS.replace('__DATA__', data)}</script>"
    if standalone:
        return f'<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><title>{tree.get("title", "")} 神經圖</title></head><body>{body}</body></html>'
    return body


_CSS = """
:root{--bg:__bg__;--card:__card__;--card2:__card2__;--bd:__border__;--grid:__grid__;--tx:__text__;--mu:__muted__;--ac:__accent__;--up:__up__;--dn:__down__;--gold:__gold__;--blue:__blue__}
*{box-sizing:border-box}html,body{height:100%;margin:0;background:var(--bg);color:var(--tx);font:13px/1.5 "Noto Sans TC","Microsoft JhengHei",system-ui,sans-serif}
a{color:var(--blue);text-decoration:none}a:hover{text-decoration:underline}
#app{padding:2px 2px 6px;height:100vh;display:flex;flex-direction:column}
.tabs{display:flex;gap:2px;border-bottom:1px solid var(--bd);margin-bottom:8px;flex-wrap:wrap}
.tabs button{background:none;border:0;border-bottom:2px solid transparent;padding:7px 12px;font:inherit;font-size:13.5px;color:var(--mu);cursor:pointer}
.tabs button.on{color:var(--tx);font-weight:700;border-bottom-color:var(--ac)}
.tab{display:none;flex:1;min-height:0;overflow:auto}.tab.on{display:block}#t-map.on{display:flex;flex-direction:column;overflow:hidden}
.bar{display:flex;flex-wrap:wrap;gap:4px 12px;align-items:center;font-size:12.5px;margin-bottom:4px}
.bar label{display:inline-flex;align-items:center;gap:4px;cursor:pointer;white-space:nowrap}
.bar .dot{width:9px;height:9px;border-radius:50%;display:inline-block}
.bar input[type=text]{border:1px solid var(--bd);border-radius:6px;padding:4px 8px;font:inherit;background:var(--card2);color:var(--tx);width:190px}
.bar button{border:1px solid var(--bd);border-radius:6px;background:var(--card2);color:var(--tx);padding:3px 10px;font:inherit;cursor:pointer}
.legend{display:flex;flex-wrap:wrap;gap:4px 14px;font-size:12px;color:var(--mu);margin-bottom:6px;align-items:center}
.legend i{display:inline-block;width:26px;height:0;border-top:2px solid var(--mu);vertical-align:middle;margin-right:4px}
.legend i.d{border-top-style:dashed}.legend i.g{border-top:2px dotted var(--tx)}.legend i.b{border-top:2px dotted var(--gold)}
.g{display:inline-block;min-width:17px;text-align:center;padding:0 4px;border-radius:4px;font-size:11px;font-weight:700;color:#fff;line-height:16px}
.gA{background:var(--ac)}.gB{background:var(--blue)}.gC{background:var(--mu)}.g.tn{background:none;color:var(--mu);outline:1px dashed var(--mu);outline-offset:-1px}
.tt{display:inline-block;font-size:10.5px;color:var(--gold);border:1px solid var(--gold);border-radius:4px;padding:0 4px;line-height:15px;white-space:nowrap}
.wrap{flex:1;min-height:0;display:grid;grid-template-columns:minmax(0,1fr) 340px;gap:12px}
@media(max-width:1080px){.wrap{grid-template-columns:1fr;grid-template-rows:minmax(0,3fr) minmax(0,2fr);gap:8px}}
.stage{border:1px solid var(--bd);border-radius:10px;background:var(--card);overflow:auto}#inner{position:relative;padding:8px 8px 10px}
#svg{position:absolute;left:0;top:0;pointer-events:none;z-index:1}
#svg path{fill:none;stroke-width:1.4;opacity:.38;transition:opacity .12s}
#svg path.d{stroke-dasharray:5 4}#svg path.gate{stroke:var(--tx);stroke-dasharray:1 4;stroke-width:1.6;stroke-linecap:round}
#svg path.bn{stroke:var(--gold);stroke-dasharray:2 4;stroke-width:1.6}
#svg.f path{opacity:.05}#svg.f path.on{opacity:.95;stroke-width:2.2}
.lrow{position:relative;z-index:2;margin-bottom:34px}.lrow:last-child{margin-bottom:0}
.lname{font-size:11.5px;color:var(--mu);margin:0 0 4px 2px}
.lboxes{display:flex;flex-wrap:wrap;gap:9px;justify-content:center}.lboxes.nat{align-items:flex-start}
.bx{position:relative;border:1px solid var(--bd);border-radius:8px;background:var(--card2);padding:6px 8px;cursor:pointer;transition:opacity .12s,box-shadow .12s;min-width:104px}
.bx:hover{box-shadow:0 0 0 2px var(--ac)}.bx.lock{box-shadow:0 0 0 2px var(--tx)}
.bx.dim{opacity:.2}.bx.hide{display:none}
.bx .ti{font-weight:700;font-size:12.5px;line-height:1.3}.bx .su{font-size:11px;color:var(--mu);line-height:1.3}
.bx.gate{flex:1 1 150px;max-width:230px;border-color:var(--up);background:color-mix(in srgb,var(--up) 7%,var(--card2))}
.bx.camp{flex:1 1 104px;max-width:150px;border-top-width:4px}
.bx.node{flex:1 1 170px;max-width:420px}
.bx.bnk{flex:1 1 150px;max-width:230px;border-color:var(--gold);background:color-mix(in srgb,var(--gold) 8%,var(--card2))}
.chips{display:flex;flex-wrap:wrap;gap:1px 8px;margin-top:4px;font-size:11.5px;line-height:1.45}
.chip{white-space:nowrap}.chip b{font-weight:400;color:var(--mu);margin-right:2px;font-size:10.5px}
.chip.sA{font-weight:700}.chip.sC{color:var(--mu)}
.chip i{display:inline-block;width:6px;height:6px;border-radius:50%;margin-right:3px;border:1px solid var(--mu);vertical-align:1px}
.chip i.kA{background:var(--ac);border-color:var(--ac)}.chip i.kB{background:var(--blue);border-color:var(--blue)}.chip i.kC{background:var(--mu)}.chip i.kt{border-color:var(--gold);border-width:2px;width:7px;height:7px}
.chip.off{opacity:.25}.chip.hit{background:color-mix(in srgb,var(--gold) 28%,transparent);border-radius:3px}
#panel{border:1px solid var(--bd);border-radius:10px;background:var(--card2);padding:10px 12px;font-size:12.5px;overflow:auto}
#panel h3{margin:0 0 4px;font-size:15px}#panel h4{margin:10px 0 4px;font-size:12px;color:var(--mu);font-weight:500}
#panel .kind{display:inline-block;font-size:11px;color:var(--mu);border:1px solid var(--bd);border-radius:4px;padding:0 5px;margin-bottom:4px}
#panel ul{margin:4px 0 4px 16px;padding:0}#panel li{margin:3px 0}
.note{font-size:12px;color:var(--mu);margin-top:6px;line-height:1.5}
.callout{border:1px solid var(--gold);background:color-mix(in srgb,var(--gold) 8%,var(--card2));border-radius:8px;padding:6px 9px;margin:6px 0}
.stk{border:1px solid var(--bd);border-radius:8px;padding:7px 9px;margin:6px 0;background:var(--card)}
.stk .sh{font-size:13.5px}.stk .cd{color:var(--mu);font-size:11.5px}
.lv{display:inline-block;padding:0 6px;border-radius:9px;font-size:11px;border:1px solid var(--bd);color:var(--tx);white-space:nowrap}
.lv.sA{border-color:var(--tx);font-weight:700}.lv.sC{color:var(--mu)}
.stk .role{margin-top:2px}.stk .nums{font-size:12px;color:var(--mu);margin-top:3px}
.up{color:var(--up)}.dn{color:var(--dn)}
.spec{margin-top:4px;padding:4px 7px;border-left:3px solid var(--gold);background:color-mix(in srgb,var(--gold) 7%,var(--card2));border-radius:0 6px 6px 0}
.ev{margin-top:4px;line-height:1.5}.ev small,.spec small{color:var(--mu)}.ev.none{color:var(--mu)}
.cdot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:3px}
#tip{position:fixed;z-index:50;max-width:330px;background:#1c2330;color:#fff;border-radius:8px;padding:7px 10px;font-size:12px;line-height:1.5;pointer-events:none;display:none;box-shadow:0 4px 14px rgba(0,0,0,.25)}
#tip b{display:block;margin-bottom:2px}
table.t{border-collapse:collapse;width:100%;font-size:12.5px}
table.t th{position:sticky;top:0;background:var(--card);color:var(--mu);font-weight:500;font-size:12px;text-align:left;padding:5px 7px;border-bottom:1px solid var(--bd);white-space:nowrap}
table.t td{padding:5px 7px;border-bottom:1px solid var(--grid);vertical-align:top}
table.t td.c{text-align:center;white-space:nowrap}table.t td.n{text-align:right;white-space:nowrap}
table.t tr.r{cursor:pointer}table.t tr.r:hover td{background:var(--card)}
table.t tr.x td{background:var(--card);padding:6px 10px 10px}
.scroll{overflow-x:auto;border:1px solid var(--bd);border-radius:10px}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:10px}
.cd2{border:1px solid var(--bd);border-radius:10px;background:var(--card2);padding:9px 12px}
.cd2.gt{border-left:4px solid var(--up)}.cd2.bk{border-left:4px solid var(--gold)}
.cd2 h5{margin:0 0 3px;font-size:14px}.cd2 p{margin:3px 0}.cd2 .k{color:var(--mu)}
h4.sec{margin:14px 0 6px;font-size:14px}
"""

_BODY = """
<div id="app">
<div class="tabs"><button data-t="map" class="on">神經圖</button><button data-t="mx">終端 × 個股矩陣</button><button data-t="spec">產品力比較</button><button data-t="gate">關卡與瓶頸</button><button data-t="bom">成本結構</button><button data-t="src">口徑與來源</button></div>
<div id="t-map" class="tab on">
<div class="bar"><span>終端陣營:</span><span id="campf" style="display:contents"></span><label><input type="checkbox" id="hideC"> 隱藏 C 級(只有媒體點名)</label><input type="text" id="q" placeholder="搜尋代號或名稱,例:2049"><button id="reset">重置</button></div>
<div class="legend"><span><i></i>A 或 B 級,且說到已出貨、接單或被採用</span><span><i class="d"></i>只有 C 級,或只說到送樣、洽談、合作</span><span><i class="g"></i>落地關卡</span><span><i class="b"></i>上游瓶頸</span><span><span class="g gA">A</span> 公司自己說</span><span><span class="g gB">B</span> 法人報告</span><span><span class="g gC">C</span> 媒體點名或傳聞</span><span>● 開過原文 ? 只看到摘要</span></div>
<div class="wrap"><div class="stage" id="stage"><div id="inner"><svg id="svg"></svg><div id="rows"></div></div></div><aside id="panel"></aside></div>
</div>
<div id="t-mx" class="tab"></div><div id="t-spec" class="tab"></div><div id="t-gate" class="tab"></div><div id="t-bom" class="tab"></div><div id="t-src" class="tab"></div>
</div><div id="tip"></div>
"""

_JS = r"""
(function(){
const D=__DATA__;
const $=(s,r)=>(r||document).querySelector(s),$$=(s,r)=>[...(r||document).querySelectorAll(s)];
const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const GR={A:3,B:2,C:1},GN=['','C','B','A'];
const st={off:new Set(),hideC:false,lock:null,hover:null};
const campBy=Object.fromEntries(D.camps.map(c=>[c.id,c]));
const nodes=D.rows.flatMap(r=>r.nodes),nodeBy=Object.fromEntries(nodes.map(n=>[n.id,n]));
const gateBy=Object.fromEntries(D.gates.map(g=>[g.id,g])),bnBy=Object.fromEntries(D.bottlenecks.map(b=>[b.id,b]));
const nodesOf={};nodes.forEach(n=>n.members.forEach(c=>{(nodesOf[c]=nodesOf[c]||[]).push(n.id)}));
const box={};let E=[];
const links=()=>D.links.filter(l=>!st.off.has(l.camp)&&!(st.hideC&&l.grade==='C'));
const mk=f=>f==='✓'?'●':'?';
const pct=(v,d)=>v==null?'—':'<span class="'+(v>0?'up':v<0?'dn':'')+'">'+(v>0?'+':'')+v.toFixed(d||0)+'%</span>';
const srcA=u=>u?' <a href="'+esc(u)+'" target="_blank" rel="noopener">來源</a>':'';
const gb=g=>'<span class="g g'+g+'" title="'+esc(D.grade_tip[g]||'')+'">'+g+'</span>';

function best(code){let b=0;links().forEach(l=>{if(l.code===code&&!l.tent)b=Math.max(b,GR[l.grade]||0)});return GN[b]}
function any(code){return links().some(l=>l.code===code)}
function calcEdges(){
  const M=new Map();
  links().forEach(l=>{(l.node?[l.node]:(nodesOf[l.code]||[])).forEach(n=>{const k=l.camp+'|'+n;
    const e=M.get(k)||{a:'camp:'+l.camp,b:'node:'+n,kind:'sup',camp:l.camp,g:0,codes:new Set()};if(!l.tent)e.g=Math.max(e.g,GR[l.grade]||0);e.codes.add(l.code);M.set(k,e)})});
  const out=[...M.values()];
  D.gates.forEach(g=>{if(!g.minor)(g.camps||[]).forEach(c=>{if(campBy[c]&&!st.off.has(c))out.push({a:'gate:'+g.id,b:'camp:'+c,kind:'gate'})})});
  D.bottlenecks.forEach(b=>{if(!b.minor)(b.nodes||[]).forEach(n=>{if(nodeBy[n])out.push({a:'node:'+n,b:'bn:'+b.id,kind:'bn'})})});
  return out;
}
function mkBox(id,cls,html){const d=document.createElement('div');d.className='bx '+cls;d.dataset.id=id;d.innerHTML=html;box[id]=d;return d}
function mkRow(name,els,nat){const r=document.createElement('div');r.className='lrow';r.innerHTML='<div class="lname">'+esc(name)+'</div>';const b=document.createElement('div');b.className='lboxes'+(nat?' nat':'');els.forEach(e=>b.appendChild(e));r.appendChild(b);return r}
function build(){
  const R=$('#rows');
  if(D.gates.length)R.appendChild(mkRow('落地關卡(這些事沒發生,下面的訂單就不會放大)',D.gates.filter(g=>!g.minor).map(g=>mkBox('gate:'+g.id,'gate','<div class="ti">'+esc(g.title)+'</div><div class="su">'+esc((g.next||'').slice(0,30))+((g.next||'').length>30?'…':'')+'</div>'))));
  R.appendChild(mkRow('終端陣營(誰在買)',D.camps.map(c=>{const b=mkBox('camp:'+c.id,'camp','<div class="su">'+esc(c.sub||'')+'</div><div class="ti">'+esc(c.name)+'</div><div class="su cnt"></div>');b.style.borderTopColor=c.color;return b})));
  D.rows.forEach(r=>R.appendChild(mkRow(r.name,r.nodes.map(n=>mkBox('node:'+n.id,'node','<div class="ti">'+esc(n.name)+'</div><div class="su">'+esc(n.sub||'')+'</div><div class="chips">'+
    n.members.map(c=>{const s=D.stocks[c]||{};return '<span class="chip s'+esc(s.lv||'')+'" data-code="'+esc(c)+'"><i></i><b>'+esc(c)+'</b>'+esc(s.name||c)+'</span>'}).join('')+'</div>')),true)));
  if(D.bottlenecks.length)R.appendChild(mkRow('上游瓶頸(卡住產能的地方)',D.bottlenecks.filter(b=>!b.minor).map(b=>mkBox('bn:'+b.id,'bnk','<div class="ti">'+esc(b.title)+'</div><div class="su">'+esc((b.text||'').slice(0,34))+((b.text||'').length>34?'…':'')+'</div>'))));
  $('#campf').innerHTML=D.camps.map(c=>'<label><input type="checkbox" checked data-camp="'+esc(c.id)+'"><span class="dot" style="background:'+esc(c.color)+'"></span>'+esc(c.name)+'</label>').join('');
}
function refresh(){
  E=calcEdges();const L=links();
  D.camps.forEach(c=>{const b=box['camp:'+c.id];b.classList.toggle('hide',st.off.has(c.id));$('.cnt',b).textContent='台股 '+new Set(L.filter(l=>l.camp===c.id).map(l=>l.code)).size+' 檔'});
  $$('.chip').forEach(ch=>{const g=best(ch.dataset.code);$('i',ch).className=g?'k'+g:(any(ch.dataset.code)?'kt':'')});
  draw();focus();fit();
}
function draw(){
  const S=$('#inner'),svg=$('#svg'),R0=S.getBoundingClientRect();
  svg.setAttribute('width',S.clientWidth);svg.setAttribute('height',S.clientHeight);
  const pos=id=>{const el=box[id];if(!el||el.classList.contains('hide'))return null;const r=el.getBoundingClientRect();return{l:r.left-R0.left,t:r.top-R0.top,w:r.width,h:r.height,cx:r.left-R0.left+r.width/2}};
  const X=E.map(e=>({e,A:pos(e.a),B:pos(e.b)})).filter(x=>x.A&&x.B),outs={},ins={};
  X.forEach(x=>{(outs[x.e.a]=outs[x.e.a]||[]).push(x);(ins[x.e.b]=ins[x.e.b]||[]).push(x)});
  Object.values(outs).forEach(a=>{a.sort((p,q)=>p.B.cx-q.B.cx);a.forEach((x,i)=>x.x1=x.A.l+x.A.w*(i+1)/(a.length+1))});
  Object.values(ins).forEach(a=>{a.sort((p,q)=>p.A.cx-q.A.cx);a.forEach((x,i)=>x.x2=x.B.l+x.B.w*(i+1)/(a.length+1))});
  svg.innerHTML=X.map(x=>{let y1=x.A.t+x.A.h,y2=x.B.t;if(y2<y1){y1=x.A.t;y2=x.B.t+x.B.h}const k=Math.max(22,Math.abs(y2-y1)*.45)*(y2>=y1?1:-1);
    const cls=x.e.kind==='sup'?(x.e.g<2?'d':''):x.e.kind,col=x.e.kind==='sup'?' stroke="'+esc(campBy[x.e.camp].color)+'"':'';
    return '<path class="'+cls+'" data-a="'+esc(x.e.a)+'" data-b="'+esc(x.e.b)+'"'+col+' d="M'+x.x1.toFixed(1)+' '+y1.toFixed(1)+' C'+x.x1.toFixed(1)+' '+(y1+k).toFixed(1)+' '+x.x2.toFixed(1)+' '+(y2-k).toFixed(1)+' '+x.x2.toFixed(1)+' '+y2.toFixed(1)+'"/>'}).join('');
}
function focus(){
  const f=st.hover||st.lock,svg=$('#svg');
  $$('.bx').forEach(b=>b.classList.remove('dim','lock'));$$('.chip').forEach(c=>c.classList.remove('off','hit'));svg.classList.toggle('f',!!f);
  $$('path',svg).forEach(p=>p.classList.remove('on'));
  if(st.lock&&box[st.lock])box[st.lock].classList.add('lock');
  if(!f)return;
  const [t,id]=f.split(':'),S=new Set([f]),codes=new Set();
  if(t==='code'){(nodesOf[id]||[]).forEach(n=>S.add('node:'+n));links().forEach(l=>{if(l.code===id)S.add('camp:'+l.camp)});codes.add(id)}
  else{E.forEach(e=>{if(e.a===f)S.add(e.b);if(e.b===f)S.add(e.a)});
    if(t==='camp')links().forEach(l=>{if(l.camp===id)codes.add(l.code)});
    if(t==='node')nodeBy[id].members.forEach(c=>codes.add(c))}
  $$('.bx').forEach(b=>{if(!S.has(b.dataset.id))b.classList.add('dim')});
  if(t==='camp'||t==='code')$$('.chip').forEach(c=>{if(codes.has(c.dataset.code))c.classList.add('hit');else if(!c.closest('.bx').classList.contains('dim'))c.classList.add('off')});
  E.forEach(e=>{const on=t==='code'?(e.kind==='sup'&&e.codes.has(id)):(e.a===f||e.b===f);
    if(on){const p=svg.querySelector('path[data-a="'+e.a+'"][data-b="'+e.b+'"]');if(p)p.classList.add('on')}});
}
function stockHtml(code,camp){
  const s=D.stocks[code]||{},sp=D.specs[code],L=links().filter(l=>l.code===code&&(!camp||l.camp===camp)).sort((a,b)=>(a.tent?1:0)-(b.tent?1:0)||(GR[b.grade]||0)-(GR[a.grade]||0));
  let h='<div class="stk"><div class="sh"><a href="/個股?code='+esc(code)+'" target="_blank" rel="noopener"><b>'+esc(s.name||code)+'</b></a> <span class="cd">'+esc(code)+'</span> '+
    (s.lv&&D.status[s.lv]?'<span class="lv s'+esc(s.lv)+'">'+esc(D.status[s.lv])+'</span> ':'')+'<span class="cd">'+mk(s.flag)+'</span></div>';
  h+='<div class="role">'+esc(s.role||'')+(s.share?'<br><b>占比:</b>'+esc(s.share):'')+'</div>';
  h+='<div class="nums">營收近3月年增 '+pct(s.yoy3)+'(前3月 '+pct(s.yoy3p)+')'+(s.hi?' 單月創高':'')+'|20日 '+pct(s.r20,1)+'|距高 '+pct(s.off)+'</div>';
  if(sp)h+='<div class="spec"><b>產品力</b> '+esc(sp.text)+' <small>'+esc(sp.date||'')+' '+mk(sp.flag)+srcA(sp.src)+'</small></div>';
  if(!L.length)h+='<div class="ev none">'+(camp?'':'沒查到客戶連結')+'</div>';
  L.forEach(l=>{const c=campBy[l.camp]||{};h+='<div class="ev">'+gb(l.grade)+(l.tent?' <span class="tt">還沒供貨</span>':'')+' <span class="cdot" style="background:'+esc(c.color||'')+'"></span><b>'+esc(l.customer||c.name||'')+'</b>:'+esc(l.what||'')+
    ' <small>'+esc(l.date||'')+' '+mk(l.flag)+srcA(l.src)+'</small></div>'});
  return h+'</div>';
}
function panel(){
  const P=$('#panel'),f=st.lock;let h='';
  if(!f){
    h='<h3>怎麼讀這張圖</h3><div>'+esc(D.question)+'</div><h4>主結論</h4><ul>'+D.takeaways.map(t=>'<li>'+esc(t)+'</li>').join('')+'</ul>'+
      '<h4>操作</h4><div>滑鼠移到任何一格:只留下跟它有關的線。<b>點一下</b>:右邊列出每一檔的角色、產品力、客戶證據與營收讀數;點公司名稱開個股頁。</div>'+
      '<h4>證據等級(每條客戶連結各自標)</h4>'+['A','B','C'].map(g=>'<div>'+gb(g)+' '+esc(D.grades[g])+':<span style="color:var(--mu)">'+esc(D.grade_tip[g])+'</span></div>').join('')+
      '<div class="note">節點裡代號前的圓點=這檔最好的一條「已供貨」證據(實心深色 A、藍色 B、灰色 C);黃圈=有說法但還沒供貨;空心=沒查到客戶。粗體=公司說已出貨,灰字=只在媒體名單。'+
      '樹檔更新 '+esc(D.updated)+(D.asof?'|股價 '+esc(D.asof):'')+(D.rev?'|營收 '+esc(D.rev):'')+'</div>';
  }else{
    const [t,id]=f.split(':');
    if(t==='camp'){const c=campBy[id],L=links().filter(l=>l.camp===id),sc=l=>(l.tent?0:(GR[l.grade]||0)*10)+(GR[l.grade]||0),cs=[...new Set(L.sort((a,b)=>sc(b)-sc(a)).map(l=>l.code))];
      h='<span class="kind">終端陣營</span><h3><span class="cdot" style="background:'+esc(c.color)+'"></span>'+esc(c.name)+'</h3>'+(c.models?'<div><b>機型:</b>'+esc(c.models)+'</div>':'')+
        (c.status?'<div><b>現況:</b>'+esc(c.status)+'</div>':'')+(c.next?'<div><b>下一個時間點:</b>'+esc(c.next)+'</div>':'')+(c.tw_named?'<div><b>被點名的台廠:</b>'+esc(c.tw_named)+'</div>':'')+
        ((c.status||c.next)?'<div class="note">'+(c.grade?gb(c.grade)+' ':'')+esc(c.date||'')+' '+mk(c.flag)+srcA(c.src)+'</div>':'')+
        '<h4>查到供貨或合作說法的台股 '+cs.length+' 檔(已供貨的在前,還沒供貨的在後)</h4>'+(cs.map(x=>stockHtml(x,id)).join('')||'<div class="ev none">目前的篩選條件下沒有</div>');}
    else if(t==='node'){const n=nodeBy[id],bs=D.bottlenecks.filter(b=>(b.nodes||[]).includes(id));
      h='<span class="kind">零組件節點</span><h3>'+esc(n.name)+'</h3><div>'+esc(n.sub||'')+'</div>'+(n.note?'<div class="note">'+esc(n.note)+'</div>':'')+
        bs.map(b=>'<div class="callout"><b>上游瓶頸|'+esc(b.title)+'</b><br>'+esc(b.text||'')+(b.who?'<br><span style="color:var(--mu)">誰在解:</span>'+esc(b.who):'')+' <small>'+mk(b.flag)+srcA(b.src)+'</small></div>').join('')+
        '<h4>台股 '+n.members.length+' 檔</h4>'+n.members.slice().sort((a,b)=>(GR[best(b)]||0)-(GR[best(a)]||0)).map(x=>stockHtml(x)).join('');}
    else if(t==='gate'){const g=gateBy[id];
      h='<span class="kind">落地關卡</span><h3>'+esc(g.title)+'</h3><div><b>現在:</b>'+esc(g.status||'')+'</div><div><b>下一個觀察點:</b>'+esc(g.next||'')+'</div>'+
        '<div class="note">'+(g.grade?gb(g.grade)+' ':'')+esc(g.date||'')+' '+mk(g.flag)+srcA(g.src)+'</div><h4>影響的陣營</h4><div>'+(g.camps||[]).map(c=>campBy[c]?'<span class="cdot" style="background:'+esc(campBy[c].color)+'"></span>'+esc(campBy[c].name):'').join('、')+'</div>';}
    else if(t==='bn'){const b=bnBy[id];
      h='<span class="kind">上游瓶頸</span><h3>'+esc(b.title)+'</h3><div>'+esc(b.text||'')+'</div>'+(b.who?'<div><b>誰在解:</b>'+esc(b.who)+'</div>':'')+
        '<div class="note">'+(b.grade?gb(b.grade)+' ':'')+mk(b.flag)+srcA(b.src)+'</div><h4>卡到的節點</h4><div>'+(b.nodes||[]).map(n=>nodeBy[n]?esc(nodeBy[n].name):'').join('、')+'</div>';}
    else if(t==='code'){h='<span class="kind">個股</span>'+stockHtml(id)+'<h4>所在節點</h4><div>'+(nodesOf[id]||[]).map(n=>esc(nodeBy[n].name)).join('、')+'</div>';}
  }
  P.innerHTML=h;P.scrollTop=0;fit();
}
function tipShow(id,ev){
  const T=$('#tip'),[t,k]=id.split(':');let h='';
  if(t==='camp'){const c=campBy[k];h='<b>'+esc(c.name)+'</b>'+esc(c.status||c.sub||'')}
  else if(t==='node'){const n=nodeBy[k];h='<b>'+esc(n.name)+'</b>'+esc(n.sub||'')+'(台股 '+n.members.length+' 檔)'}
  else if(t==='gate'){const g=gateBy[k];h='<b>'+esc(g.title)+'</b>'+esc(g.status||'')}
  else if(t==='bn'){const b=bnBy[k];h='<b>'+esc(b.title)+'</b>'+esc(b.text||'')}
  T.innerHTML=h;T.style.display='block';
  const w=T.offsetWidth,hh=T.offsetHeight;let x=ev.clientX+14,y=ev.clientY+16;
  if(x+w>innerWidth-6)x=innerWidth-w-6;if(y+hh>innerHeight-6)y=ev.clientY-hh-10;T.style.left=Math.max(4,x)+'px';T.style.top=Math.max(4,y)+'px';
}
function matrix(){
  const L=links(),by={};L.forEach(l=>{(by[l.code]=by[l.code]||[]).push(l)});
  const order=nodes.flatMap(n=>n.members).filter((c,i,a)=>a.indexOf(c)===i),have=order.filter(c=>by[c]),none=order.filter(c=>!by[c]);
  const score=c=>by[c].reduce((s,l)=>Math.max(s,l.tent?0:(GR[l.grade]||0)),0)*100+new Set(by[c].map(l=>l.camp)).size;
  have.sort((a,b)=>score(b)-score(a));
  let h='<div class="note" style="margin:0 0 6px">每一格=這檔對這個陣營最好的一條證據(實心=有人說已出貨、接單或被採用;虛框=只說到送樣、洽談、合作);點一列看全部說法。目前篩選下有客戶連結的 '+have.length+' 檔、沒有的 '+none.length+' 檔。</div><div class="scroll"><table class="t"><thead><tr><th>公司</th><th>狀態</th><th>營收近3月年增</th>'+
    D.camps.filter(c=>!st.off.has(c.id)).map(c=>'<th title="'+esc(c.name)+'"><span class="cdot" style="background:'+esc(c.color)+'"></span>'+esc(c.short||c.name)+'</th>').join('')+'</tr></thead><tbody>';
  have.forEach(c=>{const s=D.stocks[c];h+='<tr class="r" data-code="'+esc(c)+'"><td><b>'+esc(s.name)+'</b> <span style="color:var(--mu)">'+esc(c)+'</span></td><td>'+(D.status[s.lv]?'<span class="lv s'+esc(s.lv)+'">'+esc(D.status[s.lv])+'</span>':'')+'</td><td class="n">'+pct(s.yoy3)+'</td>'+
    D.camps.filter(k=>!st.off.has(k.id)).map(k=>{const ls=by[c].filter(l=>l.camp===k.id);if(!ls.length)return '<td class="c"></td>';const f=ls.filter(l=>!l.tent),g=GN[(f.length?f:ls).reduce((m,l)=>Math.max(m,GR[l.grade]||0),0)];
      return '<td class="c" title="'+esc(ls.map(l=>(l.customer||'')+':'+(l.what||'')).join(' / '))+'">'+(f.length?gb(g):'<span class="g tn">'+g+'</span>')+'</td>'}).join('')+'</tr>'});
  h+='</tbody></table></div><h4 class="sec">沒查到客戶連結的 '+none.length+' 檔</h4><div style="line-height:1.8">'+none.map(c=>'<a href="/個股?code='+esc(c)+'" target="_blank" rel="noopener">'+esc(D.stocks[c].name)+'</a> <span style="color:var(--mu)">'+esc(c)+'</span>').join('、')+'</div>';
  $('#t-mx').innerHTML=h;
}
function others(){
  const sn=nodes.map(n=>({n,cs:n.members.filter(c=>D.specs[c])})).filter(x=>x.cs.length),sd=new Set();
  $('#t-spec').innerHTML=sn.length?'<div class="note" style="margin:0 0 6px">同一個零組件節點裡,各家自己講的規格、產能或進度並排。只有查到數字的才列('+Object.keys(D.specs).length+' 檔);沒列的就是沒查到,不是比較差。規格是各家各說各的,量測條件不一定相同。</div><div class="scroll"><table class="t"><thead><tr><th>節點</th><th>公司</th><th>狀態</th><th>產品力(公司或報導的說法)</th><th>依據</th></tr></thead><tbody>'+
    sn.map(x=>x.cs.filter(c=>!sd.has(c)).map((c,i,a)=>{sd.add(c);const s=D.stocks[c],sp=D.specs[c];return '<tr>'+(i===0?'<td rowspan="'+a.length+'" style="white-space:nowrap"><b>'+esc(x.n.name)+'</b></td>':'')+'<td style="white-space:nowrap"><a href="/個股?code='+esc(c)+'" target="_blank" rel="noopener"><b>'+esc(s.name)+'</b></a> <span style="color:var(--mu)">'+esc(c)+'</span></td><td style="white-space:nowrap">'+(D.status[s.lv]?'<span class="lv s'+esc(s.lv)+'">'+esc(D.status[s.lv])+'</span>':'')+'</td><td>'+esc(sp.text)+'</td><td style="white-space:nowrap">'+esc(sp.date||'')+' '+mk(sp.flag)+srcA(sp.src)+'</td></tr>'}).join('')).join('')+'</tbody></table></div>':'<div class="note">還沒有查到產品規格。</div>';
  $('#t-gate').innerHTML='<h4 class="sec" style="margin-top:0">落地關卡:這些事沒發生,訂單就不會放大</h4><div class="cards">'+D.gates.map(g=>'<div class="cd2 gt"><h5>'+esc(g.title)+'</h5><p><span class="k">現在:</span>'+esc(g.status||'')+'</p><p><span class="k">下一個觀察點:</span>'+esc(g.next||'')+'</p><p class="k">'+(g.grade?gb(g.grade)+' ':'')+esc(g.date||'')+' '+mk(g.flag)+srcA(g.src)+'</p></div>').join('')+'</div>'+
    '<h4 class="sec">上游瓶頸:卡住產能的地方</h4><div class="cards">'+D.bottlenecks.map(b=>'<div class="cd2 bk"><h5>'+esc(b.title)+'</h5><p>'+esc(b.text||'')+'</p>'+(b.who?'<p><span class="k">誰在解:</span>'+esc(b.who)+'</p>':'')+'<p class="k">'+(b.grade?gb(b.grade)+' ':'')+mk(b.flag)+srcA(b.src)+'</p></div>').join('')+'</div>'+
    '<h4 class="sec">各陣營現況</h4><div class="scroll"><table class="t"><thead><tr><th>陣營</th><th>現況</th><th>下一個時間點</th><th>被點名的台廠</th><th>依據</th></tr></thead><tbody>'+
    D.camps.map(c=>'<tr><td style="white-space:nowrap"><span class="cdot" style="background:'+esc(c.color)+'"></span><b>'+esc(c.name)+'</b></td><td>'+esc(c.status||'—')+'</td><td>'+esc(c.next||'—')+'</td><td>'+esc(c.tw_named||'—')+'</td><td style="white-space:nowrap">'+(c.grade?gb(c.grade)+' ':'')+mk(c.flag)+srcA(c.src)+'</td></tr>').join('')+'</tbody></table></div>';
  $('#t-bom').innerHTML=D.bom.length?'<div class="note" style="margin:0 0 6px">一台人形機器人各部分值多少、用幾顆。都是研究機構或媒體的估計,彼此口徑不同,不能相加。</div><div class="scroll"><table class="t"><thead><tr><th>項目</th><th>說法</th><th>依據</th></tr></thead><tbody>'+
    D.bom.map(b=>'<tr><td style="white-space:nowrap"><b>'+esc(b.item)+'</b></td><td>'+esc(b.text)+'</td><td style="white-space:nowrap">'+(b.grade?gb(b.grade)+' ':'')+mk(b.flag)+srcA(b.src)+'</td></tr>').join('')+'</tbody></table></div>':'<div class="note">還沒有查到成本結構的資料。</div>';
  const sh=Object.keys(D.stocks).filter(c=>D.stocks[c].share);
  $('#t-bom').innerHTML+='<h4 class="sec">公司自己講過機器人占營收多少的 '+sh.length+' 檔(其餘 '+(Object.keys(D.stocks).length-sh.length)+' 檔沒有揭露)</h4><div class="scroll"><table class="t"><thead><tr><th>公司</th><th>機器人占營收</th><th>在機器人做什麼</th><th>營收近3月年增</th></tr></thead><tbody>'+
    sh.map(c=>{const s=D.stocks[c];return '<tr><td style="white-space:nowrap"><a href="/個股?code='+esc(c)+'" target="_blank" rel="noopener"><b>'+esc(s.name)+'</b></a> <span style="color:var(--mu)">'+esc(c)+'</span> '+mk(s.flag)+'</td><td><b>'+esc(s.share)+'</b></td><td>'+esc(s.role)+'</td><td class="n">'+pct(s.yoy3)+'</td></tr>'}).join('')+'</tbody></table></div>';
  const cnt={A:0,B:0,C:0};let op=0;D.links.forEach(l=>{cnt[l.grade]=(cnt[l.grade]||0)+1;if(l.flag==='✓')op++});
  const seen=new Set(),srcs=[];D.links.concat(Object.values(D.specs),D.gates,D.bottlenecks,D.bom,D.camps).forEach(x=>{if(x.src&&!seen.has(x.src)){seen.add(x.src);srcs.push(x.src)}});
  const host=u=>{try{return new URL(u).hostname.replace(/^www\./,'')}catch(e){return u}};
  $('#t-src').innerHTML='<h4 class="sec" style="margin-top:0">口徑</h4><ul style="margin:0 0 0 18px;padding:0;line-height:1.8">'+
    ['A','B','C'].map(g=>'<li>'+gb(g)+' <b>'+esc(D.grades[g])+'</b>:'+esc(D.grade_tip[g])+'——'+cnt[g]+' 條</li>').join('')+
    '<li>● 開過原文 '+op+' 條;? 只看到搜尋摘要或第三方轉述 '+(D.links.length-op)+' 條。標 ? 的不能當成已查證。</li>'+
    '<li>標「還沒供貨」的 '+D.links.filter(l=>l.tent).length+' 條:有說法,但說的是送樣、洽談、展示、平台合作或爭取中,不是已出貨、接單或被採用(先用關鍵字判,再人工改)。</li>'+
    '<li>「狀態」(有出貨/開發中/只在名單)是整家公司的機器人業務進度;「等級」是每一條客戶關係的證據強度,兩件事分開標。</li>'+
    '<li>一檔股票掛在兩個節點時,沒有指定節點的連結會同時畫到兩個節點。</li>'+
    '<li>營收、股價讀數是整家公司的,不是機器人業務;多數公司沒有揭露機器人占比。</li></ul>'+
    '<h4 class="sec">來源('+srcs.length+' 個網址)</h4><div style="columns:2 320px;font-size:12px;line-height:1.7">'+srcs.map(u=>'<div><a href="'+esc(u)+'" target="_blank" rel="noopener">'+esc(host(u))+'</a> <span style="color:var(--mu)">'+esc(u.replace(/^https?:\/\/[^\/]+/,'').slice(0,46))+'</span></div>').join('')+'</div>';
}
function fit(){}
build();
$('#rows').addEventListener('mouseover',ev=>{const ch=ev.target.closest('.chip'),b=ev.target.closest('.bx');if(!b)return;st.hover=ch?'code:'+ch.dataset.code:b.dataset.id;focus();if(!ch)tipShow(b.dataset.id,ev)});
$('#rows').addEventListener('mousemove',ev=>{const b=ev.target.closest('.bx');if(b&&!ev.target.closest('.chip'))tipShow(b.dataset.id,ev);else $('#tip').style.display='none'});
$('#rows').addEventListener('mouseleave',()=>{st.hover=null;$('#tip').style.display='none';focus()});
$('#rows').addEventListener('mouseout',ev=>{if(!ev.relatedTarget||!ev.relatedTarget.closest||!ev.relatedTarget.closest('.bx')){st.hover=null;$('#tip').style.display='none';focus()}});
$('#stage').addEventListener('click',ev=>{const ch=ev.target.closest('.chip'),b=ev.target.closest('.bx');const id=ch?'code:'+ch.dataset.code:(b?b.dataset.id:null);st.lock=(id&&id!==st.lock)?id:null;st.hover=null;focus();panel()});
$('#campf').addEventListener('change',ev=>{const c=ev.target.dataset.camp;if(!c)return;if(ev.target.checked)st.off.delete(c);else st.off.add(c);if(st.lock==='camp:'+c)st.lock=null;refresh();panel();matrix()});
$('#hideC').addEventListener('change',ev=>{st.hideC=ev.target.checked;refresh();panel();matrix()});
$('#q').addEventListener('input',ev=>{const q=ev.target.value.trim();if(!q){st.lock=null;focus();panel();return}
  const c=Object.keys(D.stocks).find(k=>k===q)||Object.keys(D.stocks).find(k=>D.stocks[k].name===q)||(q.length>=2?Object.keys(D.stocks).find(k=>k.startsWith(q)||D.stocks[k].name.includes(q)):null);
  if(c){st.lock='code:'+c;focus();panel()}});
$('#reset').addEventListener('click',()=>{st.off.clear();st.hideC=false;st.lock=null;$('#q').value='';$('#hideC').checked=false;$$('#campf input').forEach(i=>i.checked=true);refresh();panel();matrix()});
$$('.tabs button').forEach(b=>b.addEventListener('click',()=>{$$('.tabs button').forEach(x=>x.classList.toggle('on',x===b));$$('.tab').forEach(t=>t.classList.toggle('on',t.id==='t-'+b.dataset.t));if(b.dataset.t==='map')draw();fit()}));
$('#t-mx').addEventListener('click',ev=>{const r=ev.target.closest('tr.r');if(!r)return;const nx=r.nextElementSibling;if(nx&&nx.classList.contains('x')){nx.remove();fit();return}
  const x=document.createElement('tr');x.className='x';x.innerHTML='<td colspan="'+r.children.length+'">'+stockHtml(r.dataset.code)+'</td>';r.after(x);fit()});
let rz;window.addEventListener('resize',()=>{clearTimeout(rz);rz=setTimeout(()=>{draw();focus();fit()},80)});
refresh();panel();matrix();others();
if(document.fonts&&document.fonts.ready)document.fonts.ready.then(()=>{draw();focus();fit()});
setTimeout(()=>{draw();focus();fit()},300);
})();
"""


if __name__ == "__main__":
    import industry_tree as it

    if len(sys.argv) >= 3 and sys.argv[1] in ("show", "html"):
        sys.stdout.reconfigure(encoding="utf-8")
        tree = it.load_all().get(sys.argv[2])
        if tree is None or not tree.get("map"):
            raise SystemExit(f"找不到樹 {sys.argv[2]},或它沒有 map 區塊")
        bad = it.validate(tree) + validate_map(tree)
        print("查核:", "全過" if not bad else "\n  " + "\n  ".join(bad))
        print(summary(tree))
        if sys.argv[1] == "html":
            if len(sys.argv) < 4:
                raise SystemExit("用法:python -X utf8 tree_map.py html <樹> <輸出檔>")
            codes = tuple(stocks(tree))
            open(sys.argv[3], "w", encoding="utf-8").write(build_html(tree, it.readings(codes, with_health=False), standalone=True))
            print("已寫出", sys.argv[3])
    else:
        print(__doc__)
