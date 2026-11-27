"""将来の生活費（担当：メンバーC。世帯人数の変化はメンバーD）。

作る内容
- 物価上昇率のパターン（低め・ふつう・高め）と、試算に入れる費目を選ぶ
- 直近12か月の平均支出から、今・5年後・10年後の生活費を棒グラフで比べる
- 費目別の内訳
- 優先順位2：世帯人数の変化（メンバーD、src/household.py）
使う部品：st.segmented_control、st.multiselect、st.pyplot、st.metric、st.dataframe
使う関数：src/living_cost.py（C）、src/cpi.py（B）
"""

import streamlit as st

from src.living_cost import (
    calculate_living_costs,
    load_scenario_rates,
    monthly_category_average,
    plot_living_costs,
)
from src.ui import require_kakeibo, show_disclaimer

st.title("将来の生活費")
df = require_kakeibo()

st.subheader("試算の条件")
scenario_rates = load_scenario_rates()
selected_scenario = st.segmented_control(
    "物価上昇率のパターン",
    options=list(scenario_rates),
    default="ふつう",
    # 選ばれているボタンをもう一度押しても選択が外れないようにする
    # （外れると None になり、scenario_rates[None] で KeyError になっていた）
    required=True,
    key="living_cost_scenario",
)

monthly_costs = monthly_category_average(df)
selected_categories = st.multiselect(
    "試算する費目",
    options=list(monthly_costs.index),
    default=list(monthly_costs.index),
    key="living_cost_categories",
)

if not selected_categories:
    st.warning("試算する費目を1つ以上選んでください。")
    st.stop()

costs = calculate_living_costs(
    monthly_costs.loc[selected_categories].to_dict(),
    scenario_rates[selected_scenario],
)

st.subheader("費目別の月間生活費")
st.dataframe(
    costs.style.format("{:,.0f}円"),
    width="stretch",
)

st.subheader("合計の比較")
metric_columns = st.columns(len(costs))
for column, (period, row) in zip(metric_columns, costs.iterrows()):
    column.metric(period, f"{row.sum():,.0f}円")

st.subheader("今・将来の月間生活費")
st.pyplot(plot_living_costs(costs), width="content")

show_disclaimer()
