"""共通の表示（担当：メンバーA）。

どの画面でも使う表示をまとめる。このファイルは画面の部品なので st. を使ってよい。
"""

import streamlit as st

from src.constants import DISCLAIMER_FORECAST, DISCLAIMER_INVEST
from src.state import get_kakeibo

# 家計簿の入力画面のファイル（st.page_link のリンク先）
INPUT_PAGE = "app_pages/kakeibo_input.py"


# 全画面に効く見た目（apply_common_style で出す CSS）
COMMON_CSS = """
<style>
/* 横の余白を少しせまくして、列の幅を広げる */
[data-testid="stMainBlockContainer"] { padding-left: 2.5rem; padding-right: 2.5rem; }
/* 金額カードの数字：数字の枠を、幅を測る基準（コンテナ）にする */
[data-testid="stMetricValue"] { container-type: inline-size; }
/* 金額カードの数字：枠の幅に合わせて字を小さくする（広いときは今の大きさのまま） */
[data-testid="stMetricValue"] p { font-size: min(2.25rem, 17cqi); }
/* 見出し・数字・差を「…」で省略せず、入りきらないときは折り返す */
[data-testid="stMetric"] [data-testid="stMarkdownContainer"],
[data-testid="stMetric"] p { white-space: normal; overflow: visible; text-overflow: clip; overflow-wrap: anywhere; }
/* 差（矢印の数字）も折り返せるようにし、高さを中身に合わせる */
[data-testid="stMetricDelta"] { white-space: normal; height: auto; }
/* 差の説明（delta_description）がせまいときに消えないように、差の下に回す */
[data-testid="stMetric"] div:has(> [data-testid="stMetricDelta"]) { flex-wrap: wrap; row-gap: 0.25rem; }
</style>
"""


def apply_common_style() -> None:
    """全画面に効く見た目（CSS）を出す。main.py の st.set_page_config のすぐあとで1回呼ぶ。

    幅のせまい画面で金額カード（st.metric）の数字・見出し・差が「…」で切れないようにする。
    style だけの st.html は画面の場所を取らない。
    """
    st.html(COMMON_CSS)


def require_kakeibo():
    """家計簿のデータを返す。データがなければ案内を出して画面の処理を止める。

    家計簿のデータを使う画面の最初に呼ぶ（設計書の例外対応の1行目）。

        df = require_kakeibo()   # ここから下は df があるときだけ動く

    Returns:
        家計簿のDataFrame
    """
    df = get_kakeibo()
    if df is None or df.empty:
        st.info("先に家計簿を入力するか、サンプルデータを選んでください。")
        st.page_link(INPUT_PAGE, label="家計簿の入力へ", icon="✏️")
        st.stop()
    return df


def show_placeholder(owner: str, items: list[str]) -> None:
    """まだできていない画面に「準備中」と、作る内容の一覧を表示する。

    Args:
        owner: 担当の記号（例："B"、"B（集計）・C（グラフ）"）
        items: この画面で作る内容の一覧
    """
    st.warning(f"準備中（担当：メンバー{owner}）")
    st.markdown("この画面で作る内容：")
    st.markdown("\n".join(f"- {item}" for item in items))


def show_disclaimer(invest: bool = False) -> None:
    """試算の注意書きを表示する。

    Args:
        invest: True なら投資の注意書きも出す
    """
    st.caption(DISCLAIMER_FORECAST)
    if invest:
        st.caption(DISCLAIMER_INVEST)
