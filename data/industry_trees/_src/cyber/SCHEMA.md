# 資安樹查證檔格式(2026-12-20)

查證程式各寫一個 JSON(UTF-8、不要 BOM),合併腳本 merge_cyber.py 會機械式讀取,所以鍵名要照下面寫。

## 共同規則
- 文字一律繁體中文、白話、短句;英文縮寫第一次出現要用中文講它是什麼。不寫投資建議、不寫目標價。
- 每一筆都要有 `src`(網址)和 `flag`:`"✓"` = 這次真的開過那一頁、內容是從頁面上讀到的;`"?"` = 只看到搜尋摘要、或原站打不開。不可以把沒開過的標成 ✓。
- `by` 只能是:公司 / 官方 / 法人 / 研究機構 / 媒體。公司自己在法說、年報、新聞稿說的 = 公司;媒體轉述公司說法 = 公司(who 寫清楚是哪家媒體轉述);媒體自己的推論 = 媒體。
- 「公司自己說」不等於「已供貨」:還沒出貨、只是合作夥伴或送樣的,`tent` 設 true。
- 數字要帶期間(哪一年、哪一季)。查不到就寫進 `not_found`,不要猜。
- 不登入任何網站、不繞過機器人檢查;打不開就換來源,或標 ?。
- 優先來源:公開資訊觀測站的年報與法說簡報、公司官網新聞稿、法說逐字稿整理(fugle、優分析 uanalyze、財報狗)、中央社、經濟日報、工商時報、鉅亨網、iThome、DIGITIMES。
- 重點放在 2026 年下半年(尤其 2026 年 10–12 月的法說與公告)。

## ITEM(一條說法)
{"text": "一到三句", "by": "公司", "who": "誰、在什麼場合說的", "date": "YYYY-MM-DD", "src": "https://…", "flag": "✓", "note": ""}

## 公司檔(research_A.json、research_B.json)
{"companies": [{
  "code": "7765", "name": "中華資安",
  "role": "一句話:它賣什麼、賣給誰(40 字內)",
  "mix": [{"name": "資安專業服務", "pct": "55.0%", "period": "2025 年報", "src": "", "flag": "✓"}],
  "cards": {
    "tech":  [ITEM],   // 核心技術與產品:具體產品名、做什麼用
    "moat":  [ITEM],   // 護城河:客戶為什麼不容易換掉它(要有數字或事實,例如續約率、戶數、認證)
    "theme": [ITEM],   // 市場題材:現在市場在講它什麼,以及這個題材占營收多少(查不到占比要明講)
    "risk":  [ITEM],   // 未來風險:會讓營收或毛利變差的事(要有依據)
    "watch": [ITEM]    // 明年要盯什麼:公司自己講過的時間點、目標、新產品
  },
  "links": [{"customer": "具名客戶,或「沒有具名」加上類型", "camp": "gov|fin|telco|mfg|vendor|csp|channel|chip|other",
             "what": "賣什麼、占多少、依據", "grade": "A|B|C", "tent": false, "date": "YYYY-MM-DD", "src": "", "flag": "✓"}],
  "checked": [{"claim": "線索裡的說法", "verdict": "對|不對|口徑不同|查不到", "found": "實際查到的內容與數字", "src": "", "flag": "✓"}],
  "timeline": [{"when": "2027-Q1 或 2027-03 或 2027-03-31 或 2027", "what": "要對的事", "who": "誰說的", "by": "公司", "src": "", "flag": "✓", "slipped": "延過幾次,沒有就空字串"}],
  "say": {"text": "最新一次法說或公告的重點(兩三句)", "date": "YYYY-MM-DD", "src": "", "flag": "✓"},
  "not_found": ["查不到的事"]
}]}
- camp:gov=政府與公營事業、fin=金融業、telco=電信與寬頻用戶、mfg=半導體與製造業、vendor=國際資安原廠(替它代工或代理它)、csp=雲端服務商、channel=經銷商與系統整合商、chip=晶圓廠與晶片設計公司、other=其他。
- grade:A=公司自己在年報、法說、新聞稿說的;B=客戶方或官方文件證實;C=只有媒體或法人說。
- cards 每一格 1–4 條,寧可少、不要湊數。

## 產業檔(research_C.json)
{"demand": [ITEM + "group"], "pqc": [ITEM + "group"], "ai": [ITEM + "group"],
 "peers": [{"name": "Fortinet", "country": "美國", "kind": "原廠", "headline": "一句話現況", "facts": [ITEM]}],
 "walls": [{"side": "台灣|美國|歐盟", "date": "YYYY-MM-DD", "title": "短標題", "text": "", "by": "官方", "who": "", "src": "", "flag": "✓", "note": ""}],
 "ladder": [ITEM], "timeline": [同上], "not_found": []}
