"""みんなの銀行：アプリの入口（担当：メンバーA）。

起動：streamlit run main.py

- st.navigation で画面を切り替える（メニューの日本語名は st.Page の title で付ける）
- 全画面で共通のサイドバー（使うデータ、対象の月、注意の表示）を出す
- データはサーバーに保存しない。家計簿は st.session_state に置き、CSVのダウンロード・アップロードで受け渡す
"""

import streamlit as st

from src.constants import DATA_CHOICES, DATA_USER
from src.state import (
    KEY_DATA_CHOICE,
    KEY_TARGET_MONTH,
    WIDGET_DATA_CHOICE,
    WIDGET_TARGET_MONTH,
    available_months,
    get_data_choice,
    get_kakeibo,
    has_unsaved_input,
    init_state,
    sync_from_widget,
)
from src.ui import apply_common_style

st.set_page_config(page_title="みんなの銀行", page_icon="🏦", layout="wide")
apply_common_style()  # 金額カードが「…」で切れないようにする CSS（全画面に効く）
init_state()


def render_sidebar() -> None:
    """全画面で共通のサイドバーを表示する。"""
    with st.sidebar:
        st.markdown("### 🏦 みんなの銀行")

        # 使うデータ（選んだ値は on_change で KEY_DATA_CHOICE に保存する。
        # 画面を切り替えても値が消えないように、描く前に保存した値をウィジェットへ戻す）
        st.session_state[WIDGET_DATA_CHOICE] = get_data_choice()
        st.selectbox(
            "使うデータ",
            DATA_CHOICES,
            key=WIDGET_DATA_CHOICE,
            on_change=sync_from_widget,
            args=(WIDGET_DATA_CHOICE, KEY_DATA_CHOICE),
        )
        if get_data_choice() != DATA_USER:
            st.caption("架空のデータです。")

        # 対象の月（選んだデータにある月の一覧。初期値は最新の月）
        months = available_months(get_kakeibo())
        if months:
            # 保存した月がこのデータにない（初回・データを切り替えた）ときは最新の月にする
            if st.session_state[KEY_TARGET_MONTH] not in months:
                st.session_state[KEY_TARGET_MONTH] = months[-1]
            st.session_state[WIDGET_TARGET_MONTH] = st.session_state[KEY_TARGET_MONTH]
            st.selectbox(
                "対象の月",
                months,
                key=WIDGET_TARGET_MONTH,
                on_change=sync_from_widget,
                args=(WIDGET_TARGET_MONTH, KEY_TARGET_MONTH),
            )
        else:
            st.session_state[KEY_TARGET_MONTH] = None

        if has_unsaved_input():
            st.warning(
                "まだダウンロードしていない入力があります。閉じる前に「家計簿の入力」の"
                "「ファイルで保存・読み込み」から、Excel（またはCSV）でダウンロードしてください。"
            )


render_sidebar()

# 画面の一覧（メニューに出る順）。ファイル名は英数字、メニュー名は title で付ける
pg = st.navigation(
    [
        st.Page("app_pages/home.py", title="ホーム（今月のまとめ）", icon=":material/home:", default=True),
        st.Page("app_pages/kakeibo_input.py", title="家計簿の入力", icon=":material/edit_note:"),
        st.Page("app_pages/kakeibo_analysis.py", title="家計簿の分析", icon=":material/bar_chart:"),
        st.Page("app_pages/my_inflation.py", title="自分の物価上昇率", icon=":material/trending_up:"),
        st.Page("app_pages/living_cost.py", title="将来の生活費", icon=":material/payments:"),
        st.Page("app_pages/savings.py", title="貯金・投資の試算", icon=":material/savings:"),
        st.Page("app_pages/guide.py", title="使い方・出典", icon=":material/help:"),
    ]
)
pg.run()
