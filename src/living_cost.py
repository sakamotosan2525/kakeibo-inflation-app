"""将来の生活費（担当：メンバーC）。

移す元のノートブック：notebooks/living_cost_forecast.ipynb
作る予定の関数：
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
- グラフの関数は matplotlib の Figure を返すだけにする（PNGの保存はしない）。
  日本語の表示は matplotlib_fontja（import matplotlib_fontja）を使う
- ファイルのパスは src/constants.py の定数（DATA_DIR、CACHE_DIR など）を使う
- 関数には日本語のdocstring、計算式には日本語のコメントを書く
- 他人のノートブックのコードはコピーしない（移すのはそのノートブックの担当者）
"""

# TODO（担当：メンバーC）：ここに関数を作る
from collections.abc import Iterable, Mapping

import matplotlib.pyplot as plt
import matplotlib_fontja
import pandas as pd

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


def plot_living_costs(costs: pd.DataFrame) -> plt.Figure:
    """生活費の合計を時点ごとに比較する棒グラフを返す。"""
    totals = costs.sum(axis=1)
    fig, ax = plt.subplots(figsize=(7, 5))
    colors = ["#4C72B0", "#55A868", "#C44E52"]
    bars = ax.bar(
        totals.index,
        totals.values,
        color=[colors[index % len(colors)] for index in range(len(totals))],
    )
    ax.set_ylabel("月間生活費（円）")
    ax.set_title("現在・5年後・10年後の月間生活費")
    ax.grid(axis="y", linestyle="--", alpha=0.7)
    ax.set_ylim(0, max(totals.max() * 1.25, 1))
    for bar, value in zip(bars, totals):
        ax.annotate(
            f"{value:,.0f}円",
            xy=(bar.get_x() + bar.get_width() / 2, value),
            xytext=(0, 5),
            textcoords="offset points",
            ha="center",
            va="bottom",
        )
    fig.tight_layout()
    return fig
