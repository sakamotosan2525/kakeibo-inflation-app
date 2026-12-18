"""家計簿の分析（担当：メンバーB（集計）・メンバーC（グラフ））。

作る内容
- 月ごとの収入・支出・収支の折れ線グラフ（期間はスライダー）
- 費目別の割合の円グラフと表
- 前月比・前年同月比の表（タブで切り替え）
使う部品：st.select_slider、st.altair_chart、st.dataframe、st.tabs、st.info
グラフの色・字の大きさ・数字の書き方は src/chart_style.py（A）の決まりを使う
使う関数：src/spending.py（B）、src/spending_charts.py（C）
"""

import altair as alt
import pandas as pd
import streamlit as st

from src.chart_style import COLOR_MINUS, COLOR_PLUS, FORMAT_YEN, style_chart, yen_title
from src.constants import COL_DATE
from src.spending import calc_category_comparison, category_share, monthly_summary
from src.spending_charts import plot_category_pie  # メンバーCの円グラフ関数をここでimport
from src.state import get_target_month
from src.ui import require_kakeibo

# 色は src/chart_style.py の COLOR_PLUS（緑）・COLOR_MINUS（赤）：家計にとって良い変化は緑、悪い変化は赤
# 収入の折れ線・黒字は緑、支出の折れ線・赤字は赤。前月比・前年同月比の表（支出）は、増えると赤・減ると緑

st.title("家計簿の分析")
df = require_kakeibo()

# --- 1. 月ごとの収入・支出・収支の折れ線グラフ（期間はスライダー） ---
st.subheader("月ごとの収入・支出・収支")
monthly = monthly_summary(df)
months = list(monthly.index)

# この期間は、折れ線グラフと「費目別の支出割合」の両方に使う
start_ym, end_ym = st.select_slider(
    "表示期間（折れ線グラフと費目別の支出割合）",
    options=months,
    value=(months[0], months[-1]),
)
filtered_monthly = monthly.loc[start_ym:end_ym]

# 収支は収入・支出より桁が小さく、同じグラフだと見えにくいので、2つのグラフに分ける。
# st.line_chart は縦軸を0から始めず、線がはみ出すことがあるので、altair で縦軸を0からにする
plot_df = filtered_monthly.reset_index()   # 列：月・収入・支出・収支 …
# 月の目盛りは縦向き（90度）だと読みにくいので、斜め（45度）にする
x_month = alt.X("月:N", title="月", sort=None, axis=alt.Axis(labelAngle=-45))

# 収入・支出の折れ線（収入は緑、支出は赤。ホームの明細と同じ色）
income_expense = plot_df.melt(id_vars="月", value_vars=["収入", "支出"], var_name="区分", value_name="金額")
st.altair_chart(
    style_chart(alt.Chart(income_expense)
    .mark_line(point=True)
    .encode(
        x=x_month,
        y=alt.Y("金額:Q", title=yen_title("金額"), scale=alt.Scale(zero=True), axis=alt.Axis(format=FORMAT_YEN)),
        color=alt.Color("区分:N", sort=["収入", "支出"],
                        scale=alt.Scale(domain=["収入", "支出"], range=[COLOR_PLUS, COLOR_MINUS])),
        tooltip=["月", "区分", alt.Tooltip("金額:Q", format=FORMAT_YEN)],
    )),
    width="stretch",
)

# 収支の棒グラフ（黒字は緑、赤字は赤）
st.markdown("**収支（収入 − 支出）**")
st.altair_chart(
    style_chart(alt.Chart(plot_df)
    .mark_bar()
    .encode(
        x=x_month,
        y=alt.Y("収支:Q", title=yen_title("収支"), axis=alt.Axis(format=FORMAT_YEN)),
        color=alt.condition(alt.datum["収支"] >= 0, alt.value(COLOR_PLUS), alt.value(COLOR_MINUS)),
        tooltip=["月", alt.Tooltip("収支:Q", format=FORMAT_YEN)],
    )
    .properties(height=260)),  # 縦軸の名前「収支（円）」が切れない高さ
    width="stretch",
)

# --- 2. 費目別の割合の円グラフと表 ---
st.subheader("費目別の支出割合")
# 上で選んだ表示期間の家計簿だけで計算する（以前は期間を変えても全期間で計算していて、割合が変わらなかった）
period_df = df[df[COL_DATE].dt.strftime("%Y-%m").between(start_ym, end_ym)]
share = category_share(period_df)
st.caption(f"{start_ym}〜{end_ym} の支出で計算しています（上の「表示期間」で変えられます）。")

# ドーナツ型のグラフ（src/spending_charts.py の関数。Altair のグラフを st.altair_chart で出す）
st.altair_chart(plot_category_pie(share), width="stretch")

st.dataframe(
    share.style.format({
        "支出の合計": "{:,.0f}",
        "割合": "{:.1%}",
        "月平均": "{:,.0f}",
    }),
    width="stretch",
)

# --- 3. 前月比・前年同月比の表（タブで切り替え） ---
st.subheader("費目別の前月比・前年同月比")
# 比べる月は、ホームと同じくサイドバーの「対象の月」を使う
# （以前はこの画面だけ別の「対象年月」の選択欄があり、月を選ぶ欄が2つあった）
target_ym = get_target_month()
if target_ym not in months:
    target_ym = months[-1]
year, month = target_ym.split("-")
st.caption(f"サイドバーで選んだ対象の月（{year}年{int(month)}月）を、前月・前年同月と比べます。")
comp_df, mom_status, yoy_status = calc_category_comparison(df, target_ym)


def _fmt_yen(x):
    return "データ不足" if pd.isna(x) else f"{x:,.0f}"


def _fmt_diff(x):
    if pd.isna(x):
        return "データ不足"
    return "0" if x == 0 else f"{x:+,.0f}"



def _color_sign(x) -> str:
    """支出の差（数値）や比（"+5.0%" などの文字）の符号で、文字の色の CSS を返す（Styler.map に渡す）。

    支出は増えると家計に悪いので、増えたら赤（COLOR_MINUS）、減ったら緑（COLOR_PLUS）。
    0・データ不足・「-」（計算できない）は色を付けない。
    """
    if isinstance(x, str):
        # 比の表示：先頭が「+」なら増えた、「-」のあとに数字が続けば減った
        if x.startswith("+"):
            return f"color: {COLOR_MINUS}"
        if x.startswith("-") and x[1:2].isdigit():
            return f"color: {COLOR_PLUS}"
        return ""
    if pd.isna(x) or x == 0:
        return ""
    return f"color: {COLOR_MINUS if x > 0 else COLOR_PLUS}"


tab_mom, tab_yoy = st.tabs(["前月比", "前年同月比"])

with tab_mom:
    if mom_status == "データ不足":
        st.info("前月のデータがないため、前月比を表示できません。")
    else:
        mom_cols = ["費目", "当月金額", "前月金額", "前月差_円", "前月比_表示"]
        # 表の見出しは「_円」「_表示」などの中の名前を出さず、読みやすい名前にする
        # 前月との差の大きい順（絶対値。比べるデータがない行は最後）
        mom_df = comp_df[mom_cols].sort_values(
            "前月差_円", key=lambda s: s.abs(), ascending=False, na_position="last"
        ).rename(columns={"前月差_円": "前月との差", "前月比_表示": "前月比"})
        st.dataframe(
            mom_df.style.format({
                "当月金額": _fmt_yen,
                "前月金額": _fmt_yen,
                "前月との差": _fmt_diff,
            }).map(_color_sign, subset=["前月との差", "前月比"]),
            width="stretch",
            hide_index=True,
        )

with tab_yoy:
    if yoy_status == "データ不足":
        st.info("前年同月のデータがないため、前年同月比を表示できません。")
    else:
        yoy_cols = ["費目", "当月金額", "前年同月金額", "前年同月差_円", "前年同月比_表示"]
        # 前年同月との差の大きい順（絶対値。比べるデータがない行は最後）
        yoy_sorted = comp_df[yoy_cols].sort_values(
            "前年同月差_円", key=lambda s: s.abs(), ascending=False, na_position="last"
        )
        yoy_df = yoy_sorted.rename(
            columns={"前年同月差_円": "前年同月との差", "前年同月比_表示": "前年同月比"}
        )
        st.dataframe(
            yoy_df.style.format({
                "当月金額": _fmt_yen,
                "前年同月金額": _fmt_yen,
                "前年同月との差": _fmt_diff,
            }).map(_color_sign, subset=["前年同月との差", "前年同月比"]),
            width="stretch",
            hide_index=True,
        )

        # 費目ごとの前年同月との差の横棒（表と同じ順。増えたら赤、減ったら緑）
        bar_df = yoy_sorted[["費目", "前年同月差_円"]].dropna().rename(columns={"前年同月差_円": "差"})
        if not bar_df.empty:
            bar_df["表示"] = bar_df["差"].map(lambda v: f"{v:+,.0f}円")
            order = bar_df["費目"].tolist()
            base = alt.Chart(bar_df).encode(
                y=alt.Y("費目:N", title=None, sort=order, axis=alt.Axis(labelLimit=0)),
                x=alt.X("差:Q", title=yen_title("前年同月との差"), axis=alt.Axis(format=FORMAT_YEN)),
            )
            bars = base.mark_bar().encode(
                color=alt.condition(alt.datum["差"] > 0, alt.value(COLOR_MINUS), alt.value(COLOR_PLUS)),
                tooltip=[alt.Tooltip("費目:N"), alt.Tooltip("差:Q", title="前年同月との差（円）", format="+,.0f")],
            )
            # 棒の先の金額：増えた棒は右に、減った棒（0を含む）は左に書く
            label_up = base.mark_text(align="left", dx=4).encode(text="表示:N").transform_filter(alt.datum["差"] > 0)
            label_down = base.mark_text(align="right", dx=-4).encode(text="表示:N").transform_filter(alt.datum["差"] <= 0)
            zero = alt.Chart(pd.DataFrame({"x": [0]})).mark_rule().encode(x="x:Q")   # 0の位置の縦線
            chart = alt.layer(bars, label_up, label_down, zero).properties(
                height=max(200, 40 * len(bar_df)), title="前年同月と比べた費目別の増減",
            )
            st.altair_chart(style_chart(chart), width="stretch")

st.caption(
    "※ 表内の表示について\n"
    "- 支出の差と比は、増えると赤、減ると緑で示します\n"
    "- **0.0%**：比較対象と金額が同じ場合（どちらも0円の場合を含む）\n"
    "- **-**：比較対象が0円で当月に支出があり、変化率（%）を計算できない場合\n"
    "- **データ不足**：比較対象となる前月・前年同月のデータ自体が存在しない場合"
)
