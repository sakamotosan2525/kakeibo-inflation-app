"""使い方・出典（担当：メンバーB）。

作る内容
- 使い方の手順
- 試算の前提（物価上昇率の3パターン、試算であること、投資の注意）
- データの出典（e-Stat の消費者物価指数、Yahoo! Finance、架空の家計簿 など）
使う部品：st.markdown、st.expander
"""

import streamlit as st

from src.ui import show_placeholder

st.title("使い方・出典")
show_placeholder(
    "B",
    [
        "使い方の手順",
        "試算の前提（物価上昇率の3パターン、試算であること、投資の注意）",
        "データの出典",
    ],
)
