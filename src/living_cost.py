"""将来の生活費（担当：メンバーC）。

移す元のノートブック：notebooks/living_cost_forecast.ipynb
関数：
- 直近12か月の平均支出（費目別）
- 物価上昇率のパターン（低め・ふつう・高め）から、今・5年後・10年後の生活費を計算する
- 今・5年後・10年後の生活費の棒グラフ、費目別の内訳
物価上昇率は src/cpi.py（B）の関数の結果を受け取る。
使う画面：app_pages/living_cost.py、app_pages/home.py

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

from collections.abc import Iterable, Mapping

import altair as alt
import pandas as pd

from src.chart_style import (
    COLOR_MAIN,
    COLOR_MINUS,
    COLOR_PLUS,
    COLOR_TEXT,
    FONT_LABEL,
    FONT_LEGEND,
    FORMAT_YEN,
    style_chart,
    yen_title,
)
from src.constants import (
    COL_AMOUNT,
    COL_CATEGORY,
    COL_DATE,
    COL_KIND,
    CPI_CATEGORIES,
    DATA_DIR,
    KIND_EXPENSE,
)

SCENARIO_FILE = DATA_DIR / "inflation_scenarios_dummy.csv"


def monthly_category_average(df: pd.DataFrame, months: int = 12) -> pd.Series:
    """直近12か月（データが12か月より少ないときは、ある月数）の費目別の月平均支出を返す。

    家計簿の最初の月より前は「記録がない月」なので、割る月数に入れない。
    （例：3か月分のデータなら3で割る。最初の月から最新の月までの間に支出のない月があれば0円として数える）
    """
    if months <= 0:
        raise ValueError("months は1以上で指定してください。")

    expenses = df.loc[df[COL_KIND] == KIND_EXPENSE, [COL_DATE, COL_CATEGORY, COL_AMOUNT]].copy()
    if expenses.empty:
        return pd.Series(0.0, index=CPI_CATEGORIES, name="月平均")

    latest = expenses[COL_DATE].max().to_period("M")
    first = df[COL_DATE].min().to_period("M")   # 家計簿の最初の月（収入の行も含める）
    # 割る月数 = 最初の月から最新の月までの月数（12か月より多ければ12か月）
    months = min(months, (latest - first).n + 1)
    periods = pd.period_range(end=latest, periods=months, freq="M")
    expenses["_month"] = expenses[COL_DATE].dt.to_period("M")
    monthly = (
        expenses.groupby(["_month", COL_CATEGORY])[COL_AMOUNT]
        .sum()
        .unstack(fill_value=0)
        .reindex(index=periods, fill_value=0)
    )
    return monthly.sum(axis=0).reindex(CPI_CATEGORIES, fill_value=0).div(months).rename("月平均")


def load_scenario_rates() -> dict[str, float]:
    """低め・ふつう・高めの年率シナリオをCSVから読み込んで返す。"""
    table = pd.read_csv(SCENARIO_FILE, index_col=0, encoding="utf-8-sig")
    if "年率" not in table.columns:
        raise ValueError("物価上昇率シナリオに「年率」列がありません。")
    return table["年率"].astype(float).to_dict()


def calculate_living_costs(
    monthly_costs: Mapping[str, float],
    annual_rate: float,
    years: Iterable[int] = (0, 5, 10),
) -> pd.DataFrame:
    """費目別の現在・将来の月間生活費を計算して返す。"""
    years = tuple(years)
    if any(year < 0 for year in years):
        raise ValueError("years は0以上で指定してください。")
    categories = [category for category in CPI_CATEGORIES if category in monthly_costs]
    if not categories:
        raise ValueError("計算する費目がありません。")

    base = pd.Series({category: float(monthly_costs[category]) for category in categories})
    # 将来の生活費 = 現在の生活費 × (1 + 年率) ^ 年数
    result = pd.DataFrame(
        {
            f"{year}年後": base * ((1 + annual_rate) ** year)
            for year in years
        }
    ).T
    result.index.name = "時点"
    return result


def plot_living_costs(costs: pd.DataFrame) -> alt.LayerChart:
    """今・5年後・10年後の月の生活費の合計を比べる棒グラフを返す（Altair）。

    - 棒は1色（COLOR_MAIN）。棒の上に「◯◯円」を太字で出す
    - 5年後・10年後の棒には、今との差「今より +◯◯円」「（+◯%）」も2行で出す（せまい画面でも隣と重ならないように）
      （生活費が増えるのは家計にとって悪い変化なので赤、減るときは緑）
    - 今の生活費の高さに点線を引き、今よりどれだけ高いかを見やすくする
    - マウスを乗せると時点と金額が出る

    Args:
        costs: calculate_living_costs の結果（行が時点、列が費目。最初の行が今）

    Returns:
        Altair のグラフ（棒・点線・数字を重ねて、style_chart を付けたもの）
    """
    # 時点ごとの合計 = 費目の生活費の合計
    # 円未満は四捨五入しておく（棒の上の数字とマウスを乗せたときの数字を同じにするため）
    totals = costs.sum(axis=1).round()
    data = pd.DataFrame({"時点": totals.index.astype(str), "金額": totals.to_numpy()})
    data["表示"] = [f"{value:,.0f}円" for value in data["金額"]]

    # 今（最初の行）との差 = その時点の生活費 − 今の生活費。割合 = 差 ÷ 今の生活費
    now = float(data["金額"].iloc[0])
    diff = data["金額"] - now
    data["差の表示"] = ["" if index == 0 else f"今より {value:+,.0f}円" for index, value in enumerate(diff)]
    data["差の割合"] = [
        "" if index == 0 or now <= 0 else f"（{value / now:+.1%}）" for index, value in enumerate(diff)
    ]
    data["差の色"] = [COLOR_MINUS if value > 0 else COLOR_PLUS if value < 0 else COLOR_TEXT for value in diff]

    # 縦軸は0から。棒の上の3行の数字が上にはみ出さないように、いちばん高い棒の1.3倍まで取る
    y_max = max(float(data["金額"].max()) * 1.3, 1.0)
    order = list(data["時点"])
    base = alt.Chart(data).encode(
        x=alt.X(
            "時点:N", title=None, sort=order,
            scale=alt.Scale(paddingInner=0.45, paddingOuter=0.25),   # 棒を太くする
            axis=alt.Axis(labelAngle=0, labelFontSize=FONT_LABEL, labelFontWeight="bold"),
        ),
        y=alt.Y(
            "金額:Q",
            title=yen_title("月間生活費"),
            scale=alt.Scale(domain=[0, y_max]),
            axis=alt.Axis(format=FORMAT_YEN),
        ),
        tooltip=[alt.Tooltip("時点:N"), alt.Tooltip("金額:Q", title="月間生活費（円）", format=FORMAT_YEN)],
    )
    bars = base.mark_bar(color=COLOR_MAIN, cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
    # 棒の上の数字：上から、金額（太字）・今との差・今との差の割合。どれも下はしを棒の上から測った位置に合わせる
    amount_labels = base.mark_text(
        baseline="bottom", dy=-50, fontSize=FONT_LABEL + 2, fontWeight="bold", color=COLOR_TEXT
    ).encode(text="表示:N")
    diff_color = alt.Color("差の色:N", scale=None)   # 列に書いた色をそのまま使う
    diff_labels = base.mark_text(baseline="bottom", dy=-26, fontSize=FONT_LEGEND).encode(
        text="差の表示:N", color=diff_color
    )
    rate_labels = base.mark_text(baseline="bottom", dy=-6, fontSize=FONT_LEGEND).encode(
        text="差の割合:N", color=diff_color
    )
    # 今の生活費の高さの点線
    now_line = (
        alt.Chart(pd.DataFrame({"今の生活費": [now]}))
        .mark_rule(color=COLOR_TEXT, strokeDash=[6, 4], strokeWidth=1.5, opacity=0.6)
        .encode(y="今の生活費:Q")
    )
    # 重ねたあとの一番外に style_chart を付ける
    return style_chart((bars + now_line + amount_labels + diff_labels + rate_labels).properties(height=400))
