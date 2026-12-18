"""家計簿のグラフ（担当：メンバーC）。

移す元：メンバーCのノートブック（notebooks/living_cost_forecast.ipynb）のグラフ
作る予定の関数：
- 月ごとの収入・支出・収支の折れ線グラフ
- 費目別の割合の円グラフ
集計は src/spending.py（B）の関数の結果を受け取って描く。
使う画面：app_pages/kakeibo_analysis.py

関数の決まり（全員共通。CLAUDE.md にも同じことを書いている）
- 家計簿は「日付・区分・費目・金額・メモ」の列のDataFrameで受け取る
  （日付は日付型、金額は整数、支出もプラスの値。列名は src/constants.py の定数を使う）
- 計算の関数とグラフの関数を分ける。src/ の関数の中では st. を使わない
  （例外：データを取得する関数に付ける @st.cache_data と、Aの共通部分
   src/settings.py・src/state.py・src/ui.py）
- グラフの関数は Altair のグラフ（alt.Chart など）を返すだけにする。
  画面では st.altair_chart(..., width="stretch") で出す。色・字の大きさ・数字の書き方は src/chart_style.py を使う
- ファイルのパスは src/constants.py の定数（DATA_DIR、CACHE_DIR など）を使う
- 関数には日本語のdocstring、計算式には日本語のコメントを書く
- 他人のノートブックのコードはコピーしない（移すのはそのノートブックの担当者）
"""

import altair as alt
import pandas as pd

from src.chart_style import CATEGORY_COLORS, FONT_LABEL, FORMAT_PCT, FORMAT_YEN, style_chart
from src.constants import KIND_EXPENSE, KIND_INCOME


# def plot_monthly_summary(summary: pd.DataFrame) -> plt.Figure:
#     """月ごとの収入・支出・収支を折れ線グラフにする。"""
#     required = {KIND_INCOME, KIND_EXPENSE, "収支"}
#     missing = required.difference(summary.columns)
#     if missing:
#         raise ValueError(f"月別集計に必要な列がありません：{'、'.join(sorted(missing))}")

#     figure, axis = plt.subplots(figsize=(10, 5))
#     if summary.empty:
#         axis.text(0.5, 0.5, "表示できるデータがありません", ha="center", va="center")
#         axis.set_axis_off()
#         return figure

#     months = [str(month) for month in summary.index]
#     axis.plot(months, summary[KIND_INCOME], marker="o", label=KIND_INCOME)
#     axis.plot(months, summary[KIND_EXPENSE], marker="o", label=KIND_EXPENSE)
#     axis.plot(months, summary["収支"], marker="o", label="収支")
#     axis.set_title("月ごとの収入・支出・収支")
#     axis.set_xlabel("月")
#     axis.set_ylabel("金額（円）")
#     axis.grid(axis="y", linestyle="--", alpha=0.6)
#     axis.legend()
#     axis.tick_params(axis="x", rotation=45)
#     figure.tight_layout()
#     return figure


def _message_chart(message: str) -> alt.Chart:
    """グラフの代わりに、文だけを真ん中に出すグラフを返す（データがないとき用）。"""
    return (
        alt.Chart(pd.DataFrame({"文": [message]}))
        .mark_text(fontSize=FONT_LABEL)
        .encode(text="文:N")
        .properties(height=120)
    )


def plot_category_pie(category_summary: pd.DataFrame) -> alt.Chart:
    """費目別の支出割合をドーナツ型のグラフにする（Altair）。

    扇の上には字を書かない（小さい扇で字が重なって読めなくなるため）。費目と割合は凡例に
    「食料 32.1%」の形で、金額の大きい順に出す。マウスを乗せると費目・金額・割合が出る。
    支出がないときは「表示できる支出がありません」と書いたグラフを返す。

    Args:
        category_summary: src/spending.py の category_share の結果（行が費目、「支出の合計」列がある）

    Returns:
        Altair のグラフ（style_chart を付けたもの）
    """
    if "支出の合計" not in category_summary.columns:
        raise ValueError("費目別集計に「支出の合計」列がありません")

    amounts = category_summary["支出の合計"].fillna(0)
    amounts = amounts.loc[amounts > 0].sort_values(ascending=False)  # 金額の大きい順
    if amounts.empty:
        return style_chart(_message_chart("表示できる支出がありません"))

    data = pd.DataFrame({"費目": amounts.index.astype(str), "金額": amounts.to_numpy()})
    # 割合 = 費目の支出 ÷ 支出の合計
    data["割合"] = data["金額"] / data["金額"].sum()
    # 凡例に出す名前（例：「食料 32.1%」）
    data["凡例"] = [f"{name} {share:.1%}" for name, share in zip(data["費目"], data["割合"])]
    data["順番"] = range(len(data))  # 扇を金額の大きい順に、12時の位置から時計回りに並べる

    legend_order = list(data["凡例"])
    chart = (
        alt.Chart(data)
        .mark_arc(innerRadius=70, outerRadius=140, stroke="white", strokeWidth=1)
        .encode(
            theta=alt.Theta("金額:Q", stack=True),
            order=alt.Order("順番:Q"),
            color=alt.Color(
                "凡例:N",
                sort=legend_order,
                # 10色より多い費目があるときは、色を最初から繰り返す
                scale=alt.Scale(domain=legend_order,
                                range=[CATEGORY_COLORS[i % len(CATEGORY_COLORS)] for i in range(len(data))]),
                legend=alt.Legend(title="費目（割合）"),
            ),
            tooltip=[
                alt.Tooltip("費目:N"),
                alt.Tooltip("金額:Q", title="金額（円）", format=FORMAT_YEN),
                alt.Tooltip("割合:Q", format=FORMAT_PCT),
            ],
        )
        .properties(height=320)
    )
    return style_chart(chart)
