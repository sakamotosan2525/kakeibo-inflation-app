"""将来の生活費（担当：メンバーC。世帯人数の変化はメンバーD）。

作る内容
- 物価上昇率のパターン（低め・ふつう・高め）と、試算に入れる費目を選ぶ
- 直近12か月の平均支出から、今・5年後・10年後の生活費を棒グラフで比べる
- 費目別の内訳
- 家族構成（大人・子供・犬・猫）が変わったときの生活費の試算（メンバーD、src/household.py）
使う部品：st.segmented_control、st.multiselect、st.pyplot、st.metric、st.dataframe
使う関数：src/living_cost.py（C）、src/household.py（D）、物価上昇率の3パターンは src/savings.py の load_inflation_patterns
（「貯金・投資の試算」と同じ値。中の計算は B の src/cpi.py）
"""

import pandas as pd
import streamlit as st

from src.constants import INFLATION_PATTERN_DEFAULT
from src.household import (
    HOUSEHOLD_SOURCE_TEXT,
    HOUSEHOLD_STATUS_CACHED,
    HOUSEHOLD_STATUS_FETCHED,
    HOUSEHOLD_STATUS_NO_KEY,
    calculate_household_forecast,
    get_child_stage_options,
    load_adult_multipliers,
    plot_household_comparison,
)
from src.living_cost import (
    calculate_living_costs,
    monthly_category_average,
    plot_living_costs,
)
from src.savings import INFLATION_FETCHED, INFLATION_NO_KEY, load_inflation_patterns
from src.ui import require_kakeibo, show_disclaimer

# 支出の増減の色（家計簿の分析と同じ色）。支出が増えるのは家計に厳しいので赤、減るのは緑
# （上の合計の st.metric の delta_color="inverse" と同じ向き）
COLOR_INCREASE = "#d64545"
COLOR_DECREASE = "#1a9e5a"


def _color_spending_change(x) -> str:
    """支出の増減の値の符号で、文字の色の CSS を返す（Styler.map に渡す）。

    増えた（プラス）は赤、減った（マイナス）は緑。0 と計算できない値（NaN）は色を付けない。
    """
    if pd.isna(x) or x == 0:
        return ""
    return f"color: {COLOR_INCREASE if x > 0 else COLOR_DECREASE}"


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

# --- 家族構成が変わったときの生活費の試算（メンバーD、src/household.py） ---
st.divider()
st.subheader("家族構成が変わったときの生活費の試算（大人・子供・犬・猫）")

# e-Stat API から総務省「家計調査（世帯人員別）」の大人人数別支出倍率を取得
household_data = load_adult_multipliers()
if household_data["status"] in (HOUSEHOLD_STATUS_FETCHED, HOUSEHOLD_STATUS_CACHED):
    period_label = household_data.get("survey_period") or "最新年次"
    single_id = household_data.get("single_stats_id") or ""
    multi_id = household_data.get("multi_stats_id") or ""
    st.caption(
        f"大人の人数変化の倍率は、e-Stat の総務省「家計調査（家計収支編・用途分類）」（{period_label}、"
        f"単身世帯：{single_id}／二人以上世帯：{multi_id}）の世帯人員別1か月平均支出比率を使用しています"
        "（「教育」は下の子供ライフステージで個別加算するため倍率1.00固定、子供・犬・猫の増分は事前調査データを使用）。"
    )
else:
    reason = (
        "e-Stat のアプリケーションIDが設定されていない"
        if household_data["status"] == HOUSEHOLD_STATUS_NO_KEY
        else "e-Stat から家計調査（世帯人員別）のデータを取得できなかった"
    )
    st.warning(f"{reason}ため、家計調査の支出傾向をもとに設定した予備の目安倍率を使っています。")

# 1段目：大人人数（1〜4人）と何年後
col1, col2, col3 = st.columns(3)
with col1:
    current_adults = st.selectbox(
        "現在の大人の人数",
        options=[1, 2, 3, 4],
        index=0,
        format_func=lambda x: f"{x}人",
        key="household_current_adults",
    )
with col2:
    target_adults = st.selectbox(
        "将来の大人の人数",
        options=[1, 2, 3, 4],
        index=1,
        format_func=lambda x: f"{x}人",
        key="household_target_adults",
    )
with col3:
    years_ahead = st.slider(
        "何年後",
        min_value=1,
        max_value=30,
        value=5,
        format="%d年後",
        key="household_years_ahead",
    )

# 2段目：増える子供（0〜5人）・犬（0〜5頭）・猫（0〜5匹）
p_col1, p_col2, p_col3 = st.columns(3)
with p_col1:
    added_children_count = st.selectbox(
        "増える子供の人数",
        options=[0, 1, 2, 3, 4, 5],
        index=0,
        format_func=lambda x: f"{x}人",
        key="household_children_count",
    )
with p_col2:
    dog_count = st.selectbox(
        "増える犬の数",
        options=[0, 1, 2, 3, 4, 5],
        index=0,
        format_func=lambda x: f"{x}匹",
        key="household_dog_count",
    )
with p_col3:
    cat_count = st.selectbox(
        "増える猫の数",
        options=[0, 1, 2, 3, 4, 5],
        index=0,
        format_func=lambda x: f"{x}匹",
        key="household_cat_count",
    )

# 子どもの人数が1人以上なら、一人ひとりのライフステージを選択させる
child_stages: list[str] = []
if added_children_count > 0:
    stage_options = get_child_stage_options()
    # 初期値は全員「小学校（公立）」にする（以前は2人目・4人目が私立になり、
    # 人数を増やしただけで教育費が大きく跳ね上がっていた）
    default_stage_index = stage_options.index("小学校（公立）")
    child_cols = st.columns(int(added_children_count))
    for i, c_col in enumerate(child_cols):
        with c_col:
            selected_stage = st.selectbox(
                f"{i + 1}人目のライフステージ（{years_ahead}年後時点）",
                options=stage_options,
                index=default_stage_index,
                key=f"household_child_stage_{i}",
            )
            child_stages.append(selected_stage)

# 上部で選択された物価上昇率パターンと連動
selected_rate = scenario_rates[selected_scenario]
include_inflation = st.checkbox(
    f"経過年数分の物価上昇率（{selected_scenario}：年{selected_rate:.2%}）も反映する",
    value=True,
    key="household_include_inflation",
)
inflation_rate = selected_rate if include_inflation else 0.0

forecast_df, future_col = calculate_household_forecast(
    current_monthly=monthly_costs.loc[selected_categories],
    current_adults=int(current_adults),
    target_adults=int(target_adults),
    child_stages=child_stages,
    dog_count=int(dog_count),
    cat_count=int(cat_count),
    years_ahead=years_ahead,
    annual_inflation_rate=inflation_rate,
    adult_multipliers=household_data["multipliers"],
)

# 合計の比較メトリクス
current_total = forecast_df["現在（1か月平均）"].sum()
future_total = forecast_df[future_col].sum()
diff_total = future_total - current_total

m_col1, m_col2, m_col3 = st.columns(3)
m_col1.metric("現在の月間合計", f"{current_total:,.0f}円")
m_col2.metric(
    f"{years_ahead}年後の試算の合計",
    f"{future_total:,.0f}円",
    delta=f"{diff_total:+,.0f}円",
    delta_color="inverse",
)
m_col3.metric("年間支出の差額目安", f"{diff_total * 12:+,.0f}円/年")

# 比較表
st.dataframe(
    forecast_df.style.format({
        "現在（1か月平均）": "{:,.0f}円",
        "大人変化後ベース": "{:,.0f}円",
        "子供増分": "{:+,.0f}円",
        "ペット増分": "{:+,.0f}円",
        future_col: "{:,.0f}円",
        "増減額": "{:+,.0f}円",
        "増減率": lambda x: "-" if pd.isna(x) else f"{x:+.1f}%",
    }).map(_color_spending_change, subset=["子供増分", "ペット増分", "増減額", "増減率"]),
    width="stretch",
    hide_index=True,
)

# 比較棒グラフ（大人ベース＋子供増分＋ペット増分の3段積み上げ）
st.pyplot(plot_household_comparison(forecast_df, future_col), width="stretch")

st.caption(
    f"※ 出典：{HOUSEHOLD_SOURCE_TEXT}\n"
    "※ e-Stat API から取得しているのは「大人の人数変化による支出倍率」（総務省統計局「家計調査（家計収支編）」単身世帯・二人以上世帯の用途分類データ）および物価上昇率のみです。\n"
    "※ 子供の増分および犬・猫のペット増分は e-Stat のデータではなく、事前に調査した各機関の公表データをもとに設定しています。\n"
    "  ・幼稚園〜高校の「教育」：文部科学省「令和5年度 子供の学習費調査」の公表年額を12で割った実数（大学教育費は目安値）\n"
    "  ・子どもの教育以外の生活費増分：国立成育医療研究センター「0歳～高校3年生の子育てにかかる年間費用の調査」等をもとに設定した目安値\n"
    "  ・犬・猫の増分：ペットフード協会「令和7年（2025年）全国犬猫飼育実態調査」のフード代公表実数および支出総額（犬 16,030円/月・猫 9,998円/月）の残額を各費目へ配分（別途「光熱・水道」に冷暖房等の目安を加算）"
)

show_disclaimer()
st.caption(
    "政府統計データの出典：総務省統計局「消費者物価指数」（物価上昇率に使用）および「家計調査（家計収支編）」（大人の人数変化の倍率に使用）（いずれも e-Stat から取得）。"
    "このサービスは、政府統計総合窓口(e-Stat)のAPI機能を使用していますが、サービスの内容は国によって保証されたものではありません。"
)