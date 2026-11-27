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

# TODO（担当：織井）：ここに関数を作る

"""家計簿の集計関数（担当：メンバーB）"""

from pathlib import Path
import numpy as np
import pandas as pd


def load_kakeibo(csv_path: str | Path) -> pd.DataFrame:
    """家計簿CSVを読み込む（列：日付・区分・費目・金額・メモ）。"""
    return pd.read_csv(csv_path, encoding="utf-8-sig", parse_dates=["日付"])


def monthly_summary(df: pd.DataFrame) -> pd.DataFrame:
    """月ごとの収入・支出・収支と、支出の前月比・前年同月比を計算する。"""
    month = pd.to_datetime(df["日付"]).dt.to_period("M")
    table = df.pivot_table(index=month, columns="区分", values="金額", aggfunc="sum", fill_value=0)
    table = table.reindex(columns=["収入", "支出"], fill_value=0)
    # 月が飛んでいても前月・前年同月の位置がずれないように、全部の月をそろえる
    table = table.reindex(pd.period_range(table.index.min(), table.index.max(), freq="M"), fill_value=0)
    table["収支"] = table["収入"] - table["支出"]
    table["支出の前月比(%)"] = (table["支出"] / table["支出"].shift(1) - 1) * 100
    table["支出の前年同月比(%)"] = (table["支出"] / table["支出"].shift(12) - 1) * 100
    table.index = table.index.astype(str)
    table.index.name = "月"
    table.columns.name = None
    return table


def category_share(df: pd.DataFrame) -> pd.DataFrame:
    """費目別の支出の合計・割合・月平均を計算する（大きい順）。"""
    expense = df[df["区分"] == "支出"]
    total = expense.groupby("費目")["金額"].sum().sort_values(ascending=False)
    n_months = pd.to_datetime(df["日付"]).dt.to_period("M").nunique()
    return pd.DataFrame({
        "支出の合計": total,
        "割合": total / total.sum(),
        "月平均": total / n_months,
    })


def calc_category_comparison(
    kakeibo_df: pd.DataFrame, target_ym: str
) -> tuple[pd.DataFrame, str, str]:
    """指定した年月の費目別の「前月比」「前年同月比」を計算する。"""
    expense_df = kakeibo_df[kakeibo_df["区分"] == "支出"].copy()
    if expense_df.empty:
        return pd.DataFrame(), "データ不足", "データ不足"

    ym_series = pd.to_datetime(kakeibo_df["日付"]).dt.to_period("M")
    all_months = pd.period_range(ym_series.min(), ym_series.max(), freq="M").astype(str)

    expense_df["年月"] = pd.to_datetime(expense_df["日付"]).dt.to_period("M").astype(str)
    pivot = (
        expense_df.pivot_table(
            index="年月", columns="費目", values="金額", aggfunc="sum", fill_value=0
        )
        .reindex(all_months, fill_value=0)
    )

    if target_ym not in pivot.index:
        return pd.DataFrame(), "データ不足", "データ不足"

    current_series = pivot.loc[target_ym]
    target_period = pd.Period(target_ym, freq="M")

    def _compare_with(offset_months: int):
        comp_ym = str(target_period - offset_months)
        if comp_ym in pivot.index:
            comp_series = pivot.loc[comp_ym]
            diff = current_series - comp_series
            pct = np.where(
                comp_series == 0,
                np.where(current_series == 0, 0.0, np.nan),
                (current_series - comp_series) / comp_series * 100,
            )
            return comp_series, diff, pct, "OK"
        nan_series = pd.Series(np.nan, index=pivot.columns)
        return nan_series, nan_series, np.full(len(pivot.columns), np.nan), "データ不足"

    prev_month_series, mom_diff, mom_pct, mom_status = _compare_with(1)
    prev_year_series, yoy_diff, yoy_pct, yoy_status = _compare_with(12)

    result_df = pd.DataFrame({
        "費目": pivot.columns,
        "当月金額": current_series.values,
        "前月金額": prev_month_series.values,
        "前月差_円": mom_diff.values,
        "前月比_pct": mom_pct,
        "前年同月金額": prev_year_series.values,
        "前年同月差_円": yoy_diff.values,
        "前年同月比_pct": yoy_pct,
    })

    def _fmt_pct(curr, prev, pct, status):
        if status == "データ不足":
            return "データ不足"
        if (prev == 0 and curr > 0) or pd.isna(pct):
            return "-"
        if round(pct, 1) == 0:
            return "0.0%"
        return f"{pct:+.1f}%"

    result_df["前月比_表示"] = [
        _fmt_pct(c, p, r, mom_status)
        for c, p, r in zip(result_df["当月金額"], result_df["前月金額"], result_df["前月比_pct"])
    ]
    result_df["前年同月比_表示"] = [
        _fmt_pct(c, p, r, yoy_status)
        for c, p, r in zip(result_df["当月金額"], result_df["前年同月金額"], result_df["前年同月比_pct"])
    ]

    return result_df, mom_status, yoy_status
