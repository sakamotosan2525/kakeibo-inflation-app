"""貯金・投資の試算（担当：メンバーA）。

作る内容（次の作業で作る）
- 積立額・期間・預金金利・投資の年率・物価上昇率のパターンを入力欄やスライダーで変える
- 元本・貯金・投資の金額と実質の価値、推移の折れ線グラフを表示する
- 注意書きを常に表示する
使う部品：st.number_input、st.slider、st.radio、st.segmented_control、st.metric、st.pyplot、st.caption
使う関数：src/savings.py（A）
"""

import streamlit as st

from src.ui import show_disclaimer, show_placeholder

st.title("貯金・投資の試算")
show_placeholder(
    "A",
    [
        "積立額・期間・預金金利・投資の年率・物価上昇率のパターンを入力欄やスライダーで変える",
        "元本・貯金・投資の金額と実質の価値を表示する",
        "推移の折れ線グラフ",
        "注意書きを常に表示する",
    ],
)
show_disclaimer(invest=True)
