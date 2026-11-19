"""家計簿の分析（担当：メンバーB（集計）・メンバーC（グラフ）。支出の見直しの提案はメンバーD）。

作る内容
- 月ごとの収入・支出・収支の折れ線グラフ（期間はスライダー）
- 費目別の割合の円グラフと表
- 前月比・前年同月比の表（タブで切り替え）
- 優先順位3：支出の見直しの提案（メンバーD、src/advice.py）
使う部品：st.select_slider、st.line_chart、st.pyplot、st.dataframe、st.tabs、st.info
使う関数：src/spending.py（B）、src/spending_charts.py（C）
"""

import streamlit as st

from src.ui import require_kakeibo, show_placeholder

st.title("家計簿の分析")
df = require_kakeibo()
show_placeholder(
    "B（集計）・C（グラフ）",
    [
        "月ごとの収入・支出・収支の折れ線グラフ（期間はスライダー）",
        "費目別の割合の円グラフと表",
        "前月比・前年同月比の表（タブで切り替え）",
        "優先順位3：支出の見直しの提案（メンバーD）",
    ],
)
