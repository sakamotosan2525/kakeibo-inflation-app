
"""自分の物価上昇率（担当：メンバーB）。"""

import pandas as pd
import streamlit as st

from src.ui import require_kakeibo, show_disclaimer
from src.settings import get_secret
from src.spending import category_share
from src.cpi import (
    CPI_STATS_DATA_ID,
    CPI_CATEGORY_CODES,
    fetch_estat,
    make_cpi_table,
    annual_rate_table,
    yearly_rate_table,
    scenario_rates,
    item_median_rates,
    personal_inflation_rate,
)


@st.cache_data(ttl=86400)
def load_cpi_data(app_id):
    """全国の総合および10大費目のCPIデータを取得する。"""
    codes = ["0001"] + list(CPI_CATEGORY_CODES.values())

    result = fetch_estat(
        app_id,
        CPI_STATS_DATA_ID,
        codes,
        limit=10000,
    )

    return make_cpi_table(result)


st.title("自分の物価上昇率")

# 家計簿データを取得する
df = require_kakeibo()

# e-StatのアプリケーションIDを取得する
app_id = get_secret("ESTAT_APP_ID")

if not app_id:
    st.warning("e-StatのアプリケーションIDが設定されていません。")
    st.stop()

# CPIデータを取得する
try:
    with st.spinner("物価データを取得しています..."):
        cpi_df = load_cpi_data(app_id)
except Exception:
    st.error("物価データの取得に失敗しました。")
    st.stop()

if cpi_df.empty:
    st.warning("物価データがありません。")
    st.stop()

# 全国の物価上昇率を表示する
st.header("全国の物価上昇率")

# CPIから前年同月比を計算する
monthly_rates = annual_rate_table(cpi_df)

# 年月を行、費目を列とする表に変換する
chart_df = monthly_rates.pivot(
    index="年月",
    columns="費目",
    values="前年同月比(%)",
).sort_index()

# 直近10年間のデータに限定する
chart_df.index = pd.to_datetime(chart_df.index)
latest_month = chart_df.index.max()

chart_df = chart_df[
    chart_df.index > latest_month - pd.DateOffset(years=10)
]

# 表示する費目を選択する
categories = [
    name
    for name in ["総合"] + list(CPI_CATEGORY_CODES.keys())
    if name in chart_df.columns
]

selected = st.multiselect(
    "表示する費目を選択してください",
    options=categories,
    default=[
        name for name in ["総合", "食料"]
        if name in categories
    ],
)

# 選択した費目の前年同月比を表示する
if selected:
    st.line_chart(
        chart_df[selected],
        x_label="年月",
        y_label="前年同月比（%）",
    )
else:
    st.info("表示する費目を1つ以上選択してください。")

st.caption(
    "出典：総務省統計局「消費者物価指数」（e-Stat）"
)

# 個人と全国の物価上昇率を比較する
st.header("自分と全国の物価上昇率の比較")

# 過去10年間の年間物価上昇率を計算する
yearly_rates = yearly_rate_table(cpi_df)

# 費目別の物価上昇率の中央値を計算する
item_rates = item_median_rates(yearly_rates)

# 家計簿から費目別の支出割合を取得する
share = category_share(df)["割合"]

# 個人の物価上昇率を計算する
personal_rate, detail = personal_inflation_rate(
    share,
    item_rates,
)

# 全国の総合物価上昇率の中央値を計算する
national_rate = (
    yearly_rates["総合"].median()
    if "総合" in yearly_rates.columns
    else float("nan")
)

# 個人と全国の物価上昇率を表示する
col1, col2 = st.columns(2)

if pd.notna(personal_rate):
    col1.metric(
        "自分の物価上昇率",
        f"{personal_rate:.2%}",
    )
else:
    col1.metric("自分の物価上昇率", "算出不可")

if pd.notna(national_rate):
    col2.metric(
        "全国の物価上昇率",
        f"{national_rate:.2%}",
    )
else:
    col2.metric("全国の物価上昇率", "算出不可")

st.caption(
    "過去10年間の年間物価上昇率の中央値を基に試算しています。"
    "自分の物価上昇率には家計簿の費目別支出割合を反映しています。"
)

# 費目ごとの物価上昇への影響を表示する
st.header("費目ごとの物価上昇への影響")

if detail.empty:
    st.info("計算に必要な支出データがありません。")
else:
    # 小数で表された影響をパーセントポイントに変換する
    impact = detail["影響（割合×上昇率）"] * 100

    impact = impact.sort_values(ascending=False)

    chart_df = impact.rename("影響").rename_axis("費目").reset_index()

    st.bar_chart(
        chart_df,
        x="費目",
        y="影響",
        horizontal=True,
        x_label="費目",
        y_label="物価上昇への影響（ポイント）",
        sort="-影響",
        height=500,
    )

    st.caption(
        "費目別の支出割合と物価上昇率を掛け合わせ、"
        "自分の物価上昇率への影響を算出しています。"
    )

 # 物価上昇率の3パターンを表示する
st.subheader("物価上昇率の3パターン")

annual_rates = yearly_rate_table(cpi_df)

if "総合" in annual_rates.columns:
    patterns = scenario_rates(annual_rates["総合"])

    scenario_df = pd.DataFrame({
        "パターン": list(patterns.keys()),
        "年間物価上昇率": [
            f"{rate:.2%}" for rate in patterns.values()
        ],
    })

    st.dataframe(
        scenario_df,
        hide_index=True,
        width="stretch",
    )

    st.caption(
        "過去10年間の年間物価上昇率を基に、"
        "低め（25%分位点）、ふつう（中央値）、"
        "高め（75%分位点）を算出しています。"
        "将来の物価上昇率を保証するものではありません。"
    )
else:
    st.warning("全国の総合物価上昇率のデータがありません。")

# 試算に関する注意事項を表示する
show_disclaimer()