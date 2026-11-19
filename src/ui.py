"""共通の表示（担当：メンバーA）。

どの画面でも使う表示をまとめる。このファイルは画面の部品なので st. を使ってよい。
"""

import streamlit as st

from src.constants import DISCLAIMER_FORECAST, DISCLAIMER_INVEST
from src.state import get_kakeibo

# 家計簿の入力画面のファイル（st.page_link のリンク先）
INPUT_PAGE = "app_pages/kakeibo_input.py"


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
