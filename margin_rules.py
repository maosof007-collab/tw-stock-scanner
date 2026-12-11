# -*- coding: utf-8 -*-
"""
margin_rules.py — 融資追繳線(整戶擔保維持率最低標準)。全系統只在這裡定義,畫面文字和燈號都讀這裡
=================================================================
2026-11-24 起,證交所、櫃買把最低標準從 130% 降到 120%:收盤後低於 120% 才發追繳通知,
之前因為低於 130% 發出的追繳紀錄取消。金管會說是非常態措施,但沒有訂調回的時間。
(上一次降到 120% 是 1998 年亞洲金融風暴,2015 年才調回 130%;本系統的融資資料從 2015 年起,更早那段不處理。)
之後如果調回,在 CALL_LINES 加一列就好,不用改別的檔。

斷頭沒有固定的一條線:追繳之後沒有在期限內補到標準,券商才會處分擔保品。
所以畫面上只畫「追繳線」和「舊制的線」,不再畫「斷頭 120」。
系統裡的維持率都是推估值(成本用均價估),和券商帳上的整戶維持率不會一樣,只能看距離和方向。
"""
from __future__ import annotations

import pandas as pd

from twtime import now_tw

# (生效日, 追繳線%);由舊到新
CALL_LINES: list[tuple[str, float]] = [("2015-01-01", 130.0), ("2026-11-24", 120.0)]


def _idx(date=None) -> int:
    d = pd.Timestamp(now_tw().date()) if date is None else pd.Timestamp(date)
    i = 0
    for k, (since, _v) in enumerate(CALL_LINES):
        if d >= pd.Timestamp(since):
            i = k
    return i


def call_line(date=None) -> float:
    """那一天適用的追繳線(%)。date 不給=今天(台灣時間)。"""
    return CALL_LINES[_idx(date)][1]


def prev_line(date=None) -> float | None:
    """上一個標準(畫「舊制」參考線用);那一天之前沒改過就回 None。"""
    i = _idx(date)
    return CALL_LINES[i - 1][1] if i > 0 else None


def since(date=None) -> str:
    """那一天適用的標準是哪一天開始的(YYYY-MM-DD)。"""
    return CALL_LINES[_idx(date)][0]


def note(date=None) -> str:
    """一句話說明現行標準,給畫面的說明文字用。沒改過就回空字串。"""
    p = prev_line(date)
    if p is None:
        return ""
    return f"追繳線 {since_text(date)} 起由 {p:.0f}% {'降' if call_line(date) < p else '調'}為 {call_line(date):.0f}%"


def since_text(date=None) -> str:
    """生效日給畫面用的寫法(帶年份):2026/11/24。"""
    return since(date).replace("-", "/")


def relief_line(date=None) -> float | None:
    """現行標準比上一個「低」的時候(暫時放寬),回上一個標準,給畫面畫「舊制」參考線和舊制追繳區用。
    沒改過、或是調高(恢復原標準),回 None——那時候舊的線沒有參考意義,畫面不畫。"""
    p = prev_line(date)
    return p if p is not None and p > call_line(date) else None
