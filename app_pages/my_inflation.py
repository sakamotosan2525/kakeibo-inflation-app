"""自分の物価上昇率（担当：メンバーB）。

作る内容
- 全国の物価上昇率（総合と費目別の前年同月比）の折れ線グラフ
- 自分の物価上昇率と全国の総合の比較
- 費目ごとの押し上げの棒グラフ
- 低め・ふつう・高めの表
使う部品：st.multiselect、st.line_chart、st.metric、st.bar_chart、st.dataframe、st.caption
使う関数：src/cpi.py（B）。e-Stat のアプリケーションIDは src/settings.py の get_secret("ESTAT_APP_ID")
"""

import streamlit as st

from src.ui import require_kakeibo, show_placeholder

st.title("自分の物価上昇率")
df = require_kakeibo()
show_placeholder(
    "B",
    [
        "全国の物価上昇率（総合と費目別の前年同月比）の折れ線グラフ",
        "自分の物価上昇率と全国の総合の比較",
        "費目ごとの押し上げの棒グラフ",
        "低め・ふつう・高めの表",
    ],
)
