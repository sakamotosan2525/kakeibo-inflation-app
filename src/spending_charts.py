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
- グラフの関数は matplotlib の Figure を返すだけにする（PNGの保存はしない）。
  日本語の表示は matplotlib_fontja（import matplotlib_fontja）を使う
- ファイルのパスは src/constants.py の定数（DATA_DIR、CACHE_DIR など）を使う
- 関数には日本語のdocstring、計算式には日本語のコメントを書く
- 他人のノートブックのコードはコピーしない（移すのはそのノートブックの担当者）
"""

import matplotlib.pyplot as plt
import matplotlib_fontja
import pandas as pd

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


def plot_category_pie(category_summary: pd.DataFrame) -> plt.Figure:
    """費目別の支出割合を円グラフにする。"""
    if "支出の合計" not in category_summary.columns:
        raise ValueError("費目別集計に「支出の合計」列がありません")

    figure, axis = plt.subplots(figsize=(5, 5))
    if category_summary.empty:
        axis.text(0.5, 0.5, "表示できる支出がありません", ha="center", va="center")
        axis.set_axis_off()
        return figure

    amounts = category_summary["支出の合計"].fillna(0)
    amounts = amounts.loc[amounts > 0]
    if amounts.empty:
        axis.text(0.5, 0.5, "表示できる支出がありません", ha="center", va="center")
        axis.set_axis_off()
        return figure

    # 割合が小さい扇形（3%未満）は費目名と％が重なって読めないので表示しない（数字は下の表で見られる）
    min_label_pct = 3.0
    shares = amounts / amounts.sum() * 100  # 各費目の割合（%）＝ 費目の支出 ÷ 支出の合計 × 100
    labels = [name if pct >= min_label_pct else "" for name, pct in shares.items()]

    axis.pie(
        amounts,
        labels=labels,
        autopct=lambda value: f"{value:.1f}%" if value >= min_label_pct else "",
        textprops={"fontsize": 9},
        startangle=90,
        counterclock=False,
    )
    axis.set_title("費目別の支出割合")
    axis.axis("equal")
    figure.tight_layout()
    return figure
