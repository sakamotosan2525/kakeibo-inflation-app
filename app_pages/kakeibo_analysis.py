"""家計簿の分析（担当：メンバーB（集計）・メンバーC（グラフ）。支出の見直しの提案はメンバーD）。

作る内容
- 月ごとの収入・支出・収支の折れ線グラフ（期間はスライダー）
- 費目別の割合の円グラフと表
- 前月比・前年同月比の表（タブで切り替え）
- 優先順位3：支出の見直しの提案（メンバーD、src/advice.py）
使う部品：st.select_slider、st.line_chart、st.pyplot、st.dataframe、st.tabs、st.info
使う関数：src/spending.py（B）、src/spending_charts.py（C）
"""

# import streamlit as st

# from src.ui import require_kakeibo, show_placeholder

# st.title("家計簿の分析")
# df = require_kakeibo()
# show_placeholder(
#     "B（集計）・C（グラフ）",
#     [
#         "月ごとの収入・支出・収支の折れ線グラフ（期間はスライダー）",
#         "費目別の割合の円グラフと表",
#         "前月比・前年同月比の表（タブで切り替え）",
#         "優先順位3：支出の見直しの提案（メンバーD）",
#     ],
# )

"""家計簿の分析（担当：メンバーB（集計）・メンバーC（グラフ）。支出の見直しの提案はメンバーD）。"""

import pandas as pd
import streamlit as st

from src.spending import calc_category_comparison, category_share, monthly_summary
# from src.spending_charts import plot_category_pie  # メンバーCの円グラフ関数をここでimport
from src.ui import require_kakeibo

st.title("家計簿の分析")
df = require_kakeibo()

# --- 1. 月ごとの収入・支出・収支の折れ線グラフ（期間はスライダー） ---
st.subheader("月ごとの収入・支出・収支")
monthly = monthly_summary(df)
months = list(monthly.index)

start_ym, end_ym = st.select_slider(
    "表示期間",
    options=months,
    value=(months[0], months[-1]),
)
filtered_monthly = monthly.loc[start_ym:end_ym]
st.line_chart(filtered_monthly[["収入", "支出", "収支"]])

# --- 2. 費目別の割合の円グラフと表 ---
st.subheader("費目別の支出割合")
share = category_share(df)

# 円グラフ（メンバーCの関数を st.pyplot で描画）
# fig = plot_category_pie(share)
# st.pyplot(fig)

st.dataframe(
    share.style.format({
        "支出の合計": "{:,.0f}",
        "割合": "{:.1%}",
        "月平均": "{:,.0f}",
    }),
    use_container_width=True,
)

# --- 3. 前月比・前年同月比の表（タブで切り替え） ---
st.subheader("費目別の前月比・前年同月比")
target_ym = st.selectbox("対象年月", options=months, index=len(months) - 1)
comp_df, mom_status, yoy_status = calc_category_comparison(df, target_ym)


def _fmt_yen(x):
    return "データ不足" if pd.isna(x) else f"{x:,.0f}"


def _fmt_diff(x):
    if pd.isna(x):
        return "データ不足"
    return "0" if x == 0 else f"{x:+,.0f}"


tab_mom, tab_yoy = st.tabs(["前月比", "前年同月比"])

with tab_mom:
    if mom_status == "データ不足":
        st.info("前月のデータがないため、前月比を表示できません。")
    else:
        mom_cols = ["費目", "当月金額", "前月金額", "前月差_円", "前月比_表示"]
        st.dataframe(
            comp_df[mom_cols].style.format({
                "当月金額": _fmt_yen,
                "前月金額": _fmt_yen,
                "前月差_円": _fmt_diff,
            }),
            use_container_width=True,
            hide_index=True,
        )

with tab_yoy:
    if yoy_status == "データ不足":
        st.info("前年同月のデータがないため、前年同月比を表示できません。")
    else:
        yoy_cols = ["費目", "当月金額", "前年同月金額", "前年同月差_円", "前年同月比_表示"]
        st.dataframe(
            comp_df[yoy_cols].style.format({
                "当月金額": _fmt_yen,
                "前年同月金額": _fmt_yen,
                "前年同月差_円": _fmt_diff,
            }),
            use_container_width=True,
            hide_index=True,
        )

st.caption(
    "※ 表内の表示について\n"
    "- **0.0%**：比較対象と金額が同じ場合（どちらも0円の場合を含む）\n"
    "- **-**：比較対象が0円で当月に支出があり、変化率（%）を計算できない場合\n"
    "- **データ不足**：比較対象となる前月・前年同月のデータ自体が存在しない場合"
)

# --- 4. 優先順位3：支出の見直しの提案（メンバーD、src/advice.py） ---
st.subheader("支出の見直しの提案")
st.info("支出の見直しの提案（メンバーD・src/advice.py 連携予定）")
