"""将来の生活費（担当：メンバーC。世帯人数の変化はメンバーD）。

作る内容
- 物価上昇率のパターン（低め・ふつう・高め）と、試算に入れる費目を選ぶ
- 直近12か月の平均支出から、今・5年後・10年後の生活費を棒グラフで比べる
- 費目別の内訳
- 優先順位2：世帯人数の変化（メンバーD、src/household.py）
使う部品：st.segmented_control、st.multiselect、st.bar_chart、st.metric、st.dataframe、st.number_input
使う関数：src/living_cost.py（C）、src/cpi.py（B）
"""

import streamlit as st

from src.ui import require_kakeibo, show_disclaimer, show_placeholder

st.title("将来の生活費")
df = require_kakeibo()
show_placeholder(
    "C",
    [
        "物価上昇率のパターン（低め・ふつう・高め）と、試算に入れる費目を選ぶ",
        "直近12か月の平均支出から、今・5年後・10年後の生活費を棒グラフで比べる",
        "費目別の内訳",
        "優先順位2：世帯人数の変化（メンバーD）",
    ],
)
show_disclaimer()
