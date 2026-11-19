"""st.session_state の共通関数（担当：メンバーA）。

各画面は st.session_state を直接さわらず、ここの関数を使う。
（キーの名前のまちがいや、初期化し忘れを防ぐため）

データはサーバーには保存しない。利用者の家計簿は session_state にだけ置き、
ブラウザを閉じると消えるので、閉じる前にCSVでダウンロードしてもらう。
"""

import pandas as pd
import streamlit as st

from src.constants import COL_DATE, DATA_STUDENT, DATA_USER
from src.data_io import load_sample

# ---- session_state のキーの名前 ----
KEY_DATA_CHOICE = "data_choice"          # 使うデータ（サンプル：大学生／サンプル：社会人／自分のデータ）
KEY_USER_KAKEIBO = "user_kakeibo"        # 自分のデータ（DataFrame か None）
KEY_TARGET_MONTH = "target_month"        # 対象の月（"YYYY-MM" か None）
KEY_UNSAVED = "has_unsaved_input"        # 未ダウンロードの入力があるか（True / False）

# サイドバーのウィジェット用のキー。
# 画面を切り替えるとウィジェットに直結したキーは消えることがあるので、
# 値はウィジェットとは別のキー（上の KEY_DATA_CHOICE・KEY_TARGET_MONTH）に保存し、
# ウィジェットが変わったときに on_change でそちらへ写す。
WIDGET_DATA_CHOICE = "_widget_data_choice"
WIDGET_TARGET_MONTH = "_widget_target_month"

# キー → 初期値
_DEFAULTS = {
    KEY_DATA_CHOICE: DATA_STUDENT,
    KEY_USER_KAKEIBO: None,
    KEY_TARGET_MONTH: None,
    KEY_UNSAVED: False,
}


def init_state() -> None:
    """session_state にまだないキーへ初期値を入れる（main.py で毎回呼ぶ）。"""
    for key, value in _DEFAULTS.items():
        if key not in st.session_state:
            st.session_state[key] = value


def sync_from_widget(widget_key: str, state_key: str) -> None:
    """ウィジェットの値を保存用のキーへ写す（selectbox などの on_change に渡す）。"""
    st.session_state[state_key] = st.session_state[widget_key]


def get_data_choice() -> str:
    """選ばれている「使うデータ」の名前を返す。"""
    return st.session_state[KEY_DATA_CHOICE]


def get_kakeibo() -> pd.DataFrame | None:
    """選ばれているデータの家計簿のDataFrameを返す。

    Returns:
        サンプルならサンプルのDataFrame。自分のデータなら入力済みのDataFrame、
        まだ入力していなければ None。
    """
    choice = get_data_choice()
    if choice == DATA_USER:
        return st.session_state[KEY_USER_KAKEIBO]
    return load_sample(choice)


def set_user_kakeibo(df: pd.DataFrame) -> None:
    """自分のデータを入れ、「未ダウンロードの入力あり」の印を付ける。"""
    st.session_state[KEY_USER_KAKEIBO] = df
    st.session_state[KEY_UNSAVED] = True


def mark_downloaded() -> None:
    """「未ダウンロードの入力あり」の印を消す（ダウンロードしたときに呼ぶ）。"""
    st.session_state[KEY_UNSAVED] = False


def has_unsaved_input() -> bool:
    """未ダウンロードの入力があれば True を返す。"""
    return bool(st.session_state[KEY_UNSAVED])


def get_target_month() -> str | None:
    """サイドバーで選んだ対象の月を "YYYY-MM" の文字列で返す（データがなければ None）。"""
    return st.session_state[KEY_TARGET_MONTH]


def available_months(df: pd.DataFrame | None) -> list[str]:
    """家計簿にある月の一覧を "YYYY-MM" の文字列で、古い順に返す。"""
    if df is None or df.empty:
        return []
    return sorted(df[COL_DATE].dt.strftime("%Y-%m").unique().tolist())
