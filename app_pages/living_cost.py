"""将来の生活費（担当：メンバーC。世帯人数の変化はメンバーD）。

作る内容
- 物価上昇率のパターン（低め・ふつう・高め）と、試算に入れる費目を選ぶ
- 直近12か月の平均支出から、今・5年後・10年後の生活費を棒グラフで比べる
- 費目別の内訳
- 優先順位2：世帯人数の変化（メンバーD、src/household.py）
使う部品：st.segmented_control、st.multiselect、st.pyplot、st.metric、st.dataframe
使う関数：src/living_cost.py（C）、物価上昇率の3パターンは src/savings.py の load_inflation_patterns
（「貯金・投資の試算」と同じ値。中の計算は B の src/cpi.py）
"""

import streamlit as st

from src.constants import INFLATION_PATTERN_DEFAULT
from src.living_cost import (
    calculate_living_costs,
    monthly_category_average,
    plot_living_costs,
)
from src.savings import INFLATION_FETCHED, INFLATION_NO_KEY, load_inflation_patterns
from src.ui import require_kakeibo, show_disclaimer

st.title("将来の生活費")
df = require_kakeibo()

st.subheader("試算の条件")
# 物価上昇率の3パターンは「貯金・投資の試算」と同じ値を使う
# （e-Stat の消費者物価指数から計算。取れなければ src/constants.py の予備の値）
inflation = load_inflation_patterns()
scenario_rates = inflation["patterns"]
selected_scenario = st.segmented_control(
    "物価上昇率のパターン",
    options=list(scenario_rates),
    default=INFLATION_PATTERN_DEFAULT,
    format_func=lambda name: f"{name}（年{scenario_rates[name]:.2%}）",
    # 選ばれているボタンをもう一度押しても選択が外れないようにする
    # （外れると None になり、scenario_rates[None] で KeyError になっていた）
    required=True,
    key="living_cost_scenario",
)
if inflation["status"] == INFLATION_FETCHED:
    first, last = inflation["years"]
    st.caption(
        f"消費者物価指数（総合）の{first}〜{last}年の年ごとの上昇率から、"
        "低め＝25%分位点、ふつう＝中央値、高め＝75%分位点としています。"
    )
else:
    reason = (
        "e-Stat のアプリケーションIDが設定されていない"
        if inflation["status"] == INFLATION_NO_KEY
        else "e-Stat から物価のデータを取得できなかった"
    )
    st.warning(f"{reason}ため、2026年11月に計算しておいた物価上昇率（2016〜2025年）を使っています。")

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
st.caption(
    "物価上昇率の出典：総務省統計局「消費者物価指数」（2025年基準、全国・総合。e-Stat から取得）。"
    "このサービスは、政府統計総合窓口(e-Stat)のAPI機能を使用していますが、サービスの内容は国によって保証されたものではありません。"
)
