"""ホーム（今月のまとめ）（担当：メンバーA）。

- 画面の上に使い方（1〜2行）
- 一番伝えたい数字：その月の収支を、タイトルのすぐ下に大きな字で「◯月は ◯◯円の黒字」（赤字なら赤い字）と出す
- 選んだ月の収入・支出・収支を、前月との差（金額と割合）付きで並べる
- 収入のうち使った割合のバー、支出の多い費目
- 対象の月の明細（折りたたみ。収入は緑、支出は赤の文字）と、各画面へのリンク
使う部品：st.header、st.metric、st.columns、st.progress、st.page_link
集計は B の src/spending.py（monthly_summary、category_share）を使う。

（後の作業で、自分の物価上昇率・10年後の生活費・貯金・投資の試算結果も並べる）
"""

import pandas as pd
import streamlit as st

from src.constants import COL_AMOUNT, COL_DATE, COL_KIND, KIND_EXPENSE, KIND_INCOME
from src.spending import category_share, monthly_summary
from src.state import get_data_choice, get_target_month
from src.ui import require_kakeibo

# 支出の多い費目を何個出すか
TOP_CATEGORIES = 5
BALANCE = "収支"

st.title("ホーム（今月のまとめ）")
# 画面の使い方（家計簿がなくて require_kakeibo で止まるときも出す）
st.markdown(
    "サイドバーで使うデータと対象の月を選ぶと、その月の収入・支出・収支が出ます。"
    "くわしくは、左のメニューや下のリンクから各画面へ進めます。"
)
df = require_kakeibo()

target_month = get_target_month()
summary = monthly_summary(df)
months = list(summary.index)
pos = months.index(target_month)
now = summary.iloc[pos]
prev = summary.iloc[pos - 1] if pos > 0 else None
prev_month = months[pos - 1] if pos > 0 else None

year, month = target_month.split("-")

# ---- 一番伝えたい数字：その月の収支（黒字は緑、赤字は赤の大きな字） ----
balance = now[BALANCE]
if balance > 0:
    headline = f"{int(month)}月は :green[{balance:,.0f}円の黒字]"
elif balance < 0:
    headline = f"{int(month)}月は :red[{-balance:,.0f}円の赤字]"
else:
    headline = f"{int(month)}月は 収入と支出が同じ（収支 0円）"
st.header(headline, anchor=False)
st.caption(f"{int(year)}年{int(month)}月のまとめ（データ：{get_data_choice()}）")


def format_diff(diff: float, base: float) -> str:
    """前月との差を「+12,000円（+5.3%）」の形にする。

    割合 = 前月との差 ÷ 前月の金額の大きさ（前月が0円のときは割合を出さない）
    """
    text = f"{diff:+,.0f}円"
    if base != 0:
        text += f"（{diff / abs(base):+.1%}）"
    return text


def show_metric(container, label: str, column: str) -> None:
    """金額の st.metric を枠付きで出す。前月があれば前月との差を色付きの矢印で出す。

    色は家計にとって良い変化が緑、悪い変化が赤：収入と収支は増えると緑、支出は減ると緑
    （支出だけ delta_color="inverse" で色の向きを逆にする）。

    Args:
        container: 表示する場所（st.columns の1つ）
        label: 見出し
        column: monthly_summary の列名（収入・支出・収支）
    """
    diff = None if prev is None else now[column] - prev[column]
    delta = None if diff is None else format_diff(diff, prev[column])
    container.metric(
        label,
        f"{now[column]:,.0f}円",
        delta=delta,
        # 色の意味もカードに書く（支出は減ると緑、収入と収支は増えると緑）
        delta_description=None if prev is None else (
            "前月との差（減ると緑）" if column == KIND_EXPENSE else "前月との差（増えると緑）"
        ),
        # 支出は増えると家計に悪いので、増えたら赤・減ったら緑にする
        delta_color="inverse" if column == KIND_EXPENSE else "normal",
        border=True,
    )


# ---- 収入・支出・収支 ----
c1, c2, c3 = st.columns(3)
show_metric(c1, "収入", KIND_INCOME)
show_metric(c2, "支出", KIND_EXPENSE)
show_metric(c3, "収支（収入 − 支出）", BALANCE)

if prev is None:
    st.caption("前月のデータがないため、前月との差は出していません。")
else:
    st.caption(
        f"矢印の数字は前月（{prev_month}）との差（かっこ内は前月に対する割合）です。"
        "家計にとって良い変化を緑、悪い変化を赤で示します。"
    )

# ---- 収入のうち使った割合（黒字か赤字かは、上の大きな字で出している） ----
income = now[KIND_INCOME]
expense = now[KIND_EXPENSE]

if income > 0:
    # 使った割合 = 支出 ÷ 収入（100%をこえたら赤字。バーは100%で止める）
    used = expense / income
    st.progress(min(used, 1.0), text=f"収入のうち使った割合：**{used:.0%}**")
else:
    st.caption("この月は収入の記録がないため、使った割合は出していません。")

# ---- 支出の多い費目 ----
month_df = df[df[COL_DATE].dt.strftime("%Y-%m") == target_month]
share = category_share(month_df)
st.subheader(f"支出の多い費目（上位{TOP_CATEGORIES}つ）")
if share.empty:
    st.info("この月は支出の記録がありません。")
else:
    top = share.head(TOP_CATEGORIES)
    st.dataframe(
        pd.DataFrame({"金額": top["支出の合計"], "支出に占める割合": top["割合"]}),
        column_config={
            "金額": st.column_config.NumberColumn(format="%,d 円"),
            "支出に占める割合": st.column_config.ProgressColumn(format="percent", min_value=0, max_value=1),
        },
    )
    st.page_link("app_pages/kakeibo_analysis.py", label="家計簿の分析でくわしく見る", icon=":material/bar_chart:")

# ---- 明細 ----
# 区分と金額の文字の色（収入は緑、支出は赤。明るい画面でも暗い画面でも読める濃さ）
KIND_COLORS = {KIND_INCOME: "#1a9e5a", KIND_EXPENSE: "#d64545"}


def color_by_kind(row: pd.Series) -> list[str]:
    """明細の1行について、区分と金額の列だけ区分の色にする（Styler.apply に渡す）。"""
    css = f"color: {KIND_COLORS[row[COL_KIND]]}" if row[COL_KIND] in KIND_COLORS else ""
    return [css if col in (COL_KIND, COL_AMOUNT) else "" for col in row.index]


with st.expander(f"{target_month} の明細（{len(month_df):,} 件）"):
    styled = month_df.style.apply(color_by_kind, axis=1).format(
        {COL_DATE: lambda d: d.strftime("%Y-%m-%d"), COL_AMOUNT: "{:,} 円"}
    )
    st.dataframe(styled, hide_index=True)
