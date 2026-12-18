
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

# 画面の使い方を説明する
st.write(
    "家計簿の支出割合を基に、自分と全国の物価上昇率を比較できます。"
    "算出期間を選択し、影響が大きい費目や節約のヒントを確認しましょう。"
)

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

# 物価上昇率の算出期間を選択する
n_years = st.radio(
    "物価上昇率の算出期間",
    options=[10, 3],
    format_func=lambda n: f"直近{n}年間",
    horizontal=True,
    key="inflation_years",
)

if n_years == 10:
    st.caption("長期的な物価変動の傾向を反映します。")
else:
    st.caption("近年の物価変動の傾向を反映します。")

# 選択された期間の年間物価上昇率を計算する
yearly_rates = yearly_rate_table(cpi_df, n_years=n_years)

if len(yearly_rates) < n_years:
    st.warning("指定した年数分のデータがそろっていません。")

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
    if pd.notna(national_rate):
        difference = (personal_rate - national_rate) * 100

        col1.metric(
            "自分の物価上昇率",
            f"{personal_rate:.2%}",
            delta=f"{difference:+.2f}ポイント（全国比）",
            delta_color="inverse",
        )
    else:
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
    f"直近{n_years}年間の年間物価上昇率の中央値を基に試算しています。"
    "自分の物価上昇率には家計簿の費目別支出割合を反映しています。"
    "年平均の計算には12か月分のデータが必要です。"
)

# 物価上昇率の計算方法と算出根拠を説明する
with st.expander("物価上昇率の計算方法・算出根拠"):
    st.markdown("#### 自分の物価上昇率の計算方法")

    st.write(
        "家計簿の費目別支出割合と、各費目の年間物価上昇率の"
        "中央値を掛け合わせ、その合計を算出しています。"
    )

    st.latex(
        r"\text{Personal inflation} = "
        r"\sum_{i=1}^{n} w_i \times r_i"
    )

    st.caption(
        "w：計算対象の費目別支出割合（合計100%に調整）"
        "、r：費目別の年間物価上昇率の中央値"
    )

    st.write(
        "例えば、食料の支出割合が25%、物価上昇率が2%の場合、"
        "自分の物価上昇率への影響は0.5ポイントになります。"
    )

    st.markdown("#### 前年比と前年同月比の違い")

    st.write(
        "前年比：前年の年平均CPIと対象年の年平均CPIを比較します。"
    )

    st.write(
        "前年同月比：前年の同じ月のCPIと比較します。"
        "季節による物価変動の影響を抑えて比較できます。"
    )

    st.markdown("#### 中央値を使用する理由")

    st.write(
        "平均値と比較して、極端に物価が上昇・下落した年の"
        "影響を受けにくくするためです。"
    )

    st.markdown("#### 算出期間の違い")

    st.write(
        "直近10年間：長期的な物価変動の傾向を把握できます。"
    )

    st.write(
        "直近3年間：最近の物価変動の傾向を把握できます。"
    )

    st.markdown("#### 試算での活用方法")

    st.write(
        "現在の支出構成を基に物価上昇の影響を把握し、"
        "将来の生活費や貯金計画を考える際の参考にできます。"
    )

    st.caption(
        "過去の物価データを基にした試算であり、"
        "実際の購入価格や将来の物価上昇率を保証するものではありません。"
    )

# 費目ごとの物価上昇への影響を表示する
st.header("費目ごとの物価上昇への影響")

if detail.empty:
    st.info("計算に必要な支出データがありません。")
else:
    # 小数で表された影響をパーセントポイントに変換する
    impact = detail["影響（割合×上昇率）"] * 100

    impact = impact.sort_values(ascending=False)

    # 物価上昇への影響が最も大きい費目を強調する
    if not impact.empty and impact.max() > 0:
        top_category = impact.idxmax()
        top_impact = impact.max()

        st.info(
            f"物価上昇への影響が最も大きい費目は"
            f"「{top_category}」です。"
            f"（+{top_impact:.2f}ポイント）"
        )
    else:
        st.info("物価上昇にプラスの影響を与える費目はありません。")

    # 費目ごとの影響を表示する
    chart_df = impact.rename("影響").rename_axis("費目").reset_index()

    st.bar_chart(
        chart_df,
        x="費目",
        y="影響",
        horizontal=True,
        x_label="費目",
        y_label="物価上昇への寄与度（ポイント）",
        sort="-影響",
        height=500,
    )

    st.caption(
        "費目別の支出割合と物価上昇率を掛け合わせ、"
        "自分の物価上昇率への影響を算出しています。"
        "横軸は物価上昇率への寄与度（パーセントポイント）を表します。"
        "例えば、0.40ポイントは自分の物価上昇率を"
        "0.40ポイント押し上げる影響を意味します。"
    )

# 費目別の影響に応じた節約アドバイスを表示する
st.subheader("次にできること")

if not detail.empty and not impact.empty and impact.max() > 0:
    advice = {
        "食料": "外食やコンビニの利用頻度を見直し、自炊やまとめ買いを検討しましょう。",
        "住居": "家賃や管理費などの固定費を確認し、無理のない範囲で見直しましょう。",
        "光熱・水道": "電気・ガスの契約プランや日常の使用量を見直しましょう。",
        "家具・家事用品": "購入前に価格を比較し、必要性や買い替え時期を確認しましょう。",
        "被服及び履物": "衣服の購入頻度を見直し、セールなどを活用しましょう。",
        "保健医療": "必要な医療は維持しながら、利用できる公的制度などを確認しましょう。",
        "交通・通信": "スマートフォンの料金プランや交通費を見直しましょう。",
        "教育": "奨学金や学割、無料の学習サービスなどを確認しましょう。",
        "教養娯楽": "サブスクリプションや娯楽費の利用状況を見直しましょう。",
        "諸雑費": "日常の細かな支出を確認し、不要な支出がないか見直しましょう。",
    }

    st.markdown(f"**見直しの参考となる費目：{top_category}**")

    st.write(
        advice.get(
            top_category,
            "支出内容を確認し、無理のない範囲で見直しましょう。",
        )
    )

    st.caption(
        "物価上昇への影響が大きい費目に基づく提案です。"
        "実際に節約できる金額を示すものではありません。"
    )
else:
    st.info("節約アドバイスを表示するための十分な情報がありません。")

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