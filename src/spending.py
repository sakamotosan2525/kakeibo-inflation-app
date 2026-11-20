"""家計簿の集計（担当：メンバーB）。

移す元のノートブック：notebooks/03_horie_spending_and_cpi.ipynb
移す予定の関数：monthly_summary、category_share など
- 月ごとの収入・支出・収支
- 費目別の割合
- 前月比・前年同月比
使う画面：app_pages/kakeibo_analysis.py、app_pages/home.py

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

# TODO（担当：堀江凌叶）：ここに関数を作る

import pandas as pd

from src.constants import (
    COL_DATE,
    COL_KIND,
    COL_CATEGORY,
    COL_AMOUNT,
    KIND_INCOME,
    KIND_EXPENSE,
)


def monthly_summary(df):
    """月別の収入・支出・収支、前月比・前年同月比を計算する。"""
    if df.empty:
        return pd.DataFrame(
            columns=[
                KIND_INCOME, KIND_EXPENSE, "収支",
                "支出の前月比(%)", "支出の前年同月比(%)",
            ]
        )

    data = df.copy()
    data[COL_DATE] = pd.to_datetime(data[COL_DATE])

    month = data[COL_DATE].dt.to_period("M")

    table = data.pivot_table(
        index=month,
        columns=COL_KIND,
        values=COL_AMOUNT,
        aggfunc="sum",
        fill_value=0,
    )

    table = table.reindex(
        columns=[KIND_INCOME, KIND_EXPENSE],
        fill_value=0,
    )

    # 記録がない月も0円として補う
    months = pd.period_range(
        table.index.min(), table.index.max(), freq="M"
    )
    table = table.reindex(months, fill_value=0)

    table["収支"] = table[KIND_INCOME] - table[KIND_EXPENSE]

    # 前月比・前年同月比を計算する
    previous = table[KIND_EXPENSE].shift(1).replace(0, float("nan"))
    previous_year = table[KIND_EXPENSE].shift(12).replace(0, float("nan"))

    table["支出の前月比(%)"] = (
        table[KIND_EXPENSE] / previous - 1
    ) * 100

    table["支出の前年同月比(%)"] = (
        table[KIND_EXPENSE] / previous_year - 1
    ) * 100

    table.index = table.index.astype(str)
    table.index.name = "月"
    table.columns.name = None

    return table


def category_share(df):
    """費目別の支出合計・割合・月平均を計算する。"""
    if df.empty:
        return pd.DataFrame(columns=["支出の合計", "割合", "月平均"])

    data = df.copy()
    data[COL_DATE] = pd.to_datetime(data[COL_DATE])

    expense = data[data[COL_KIND] == KIND_EXPENSE]

    total = (
        expense.groupby(COL_CATEGORY)[COL_AMOUNT]
        .sum()
        .sort_values(ascending=False)
    )

    n_months = data[COL_DATE].dt.to_period("M").nunique()
    expense_total = total.sum()

    return pd.DataFrame({
        "支出の合計": total,
        "割合": total / expense_total if expense_total else 0.0,
        "月平均": total / n_months if n_months else 0.0,
    })
