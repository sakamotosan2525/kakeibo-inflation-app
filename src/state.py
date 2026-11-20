"""st.session_state の共通関数（担当：メンバーA）。

各画面は st.session_state を直接さわらず、ここの関数を使う。
（キーの名前のまちがいや、初期化し忘れを防ぐため）

データはサーバーには保存しない。利用者の家計簿は session_state にだけ置き、
ブラウザを閉じると消えるので、閉じる前にCSVでダウンロードしてもらう。
"""

import pandas as pd
import streamlit as st

from src import savings
from src.constants import COL_DATE, DATA_STUDENT, DATA_USER, INFLATION_PATTERN_DEFAULT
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

# ---- 貯金・投資の試算の条件（app_pages/savings.py の入力。ホームからも読む） ----
# サイドバーと同じく、保存用のキーとウィジェット用のキーを分ける（画面を切り替えても値を残すため）
KEY_SAV_MONTHLY = "sav_monthly"              # 毎月の積立額（円）
KEY_SAV_YEARS = "sav_years"                  # 期間（年）
KEY_SAV_DEPOSIT_PCT = "sav_deposit_pct"      # 預金金利（年%）
KEY_SAV_RATE_CHOICE = "sav_rate_choice"      # 投資の年率の選び方（全期間／直近10年／直近5年／自分で入力）
KEY_SAV_MANUAL_PCT = "sav_manual_pct"        # 自分で入力した投資の年率（年%）
KEY_SAV_INFLATION = "sav_inflation"          # 物価上昇率のパターン（低め／ふつう／高め）
WIDGET_SAV_MONTHLY = "_widget_sav_monthly"
WIDGET_SAV_YEARS = "_widget_sav_years"
WIDGET_SAV_DEPOSIT_PCT = "_widget_sav_deposit_pct"
WIDGET_SAV_RATE_CHOICE = "_widget_sav_rate_choice"
WIDGET_SAV_MANUAL_PCT = "_widget_sav_manual_pct"
WIDGET_SAV_INFLATION = "_widget_sav_inflation"

# キー → 初期値
_DEFAULTS = {
    KEY_DATA_CHOICE: DATA_STUDENT,
    KEY_USER_KAKEIBO: None,
    KEY_TARGET_MONTH: None,
    KEY_UNSAVED: False,
    KEY_SAV_MONTHLY: savings.DEFAULT_MONTHLY,
    KEY_SAV_YEARS: savings.DEFAULT_YEARS,
    KEY_SAV_DEPOSIT_PCT: savings.DEFAULT_DEPOSIT_RATE_PCT,
    KEY_SAV_RATE_CHOICE: savings.RATE_FULL,
    KEY_SAV_MANUAL_PCT: savings.DEFAULT_MANUAL_RATE_PCT,
    KEY_SAV_INFLATION: INFLATION_PATTERN_DEFAULT,
}


def init_state() -> None:
    """session_state にまだないキーへ初期値を入れる（main.py で毎回呼ぶ）。"""
    for key, value in _DEFAULTS.items():
        if key not in st.session_state:
            st.session_state[key] = value


def sync_from_widget(widget_key: str, state_key: str) -> None:
    """ウィジェットの値を保存用のキーへ写す（selectbox などの on_change に渡す）。"""
    st.session_state[state_key] = st.session_state[widget_key]


def bind_widget(state_key: str, widget_key: str, options: list | None = None) -> dict:
    """保存した値をウィジェットへ戻し、ウィジェットに渡す引数（key・on_change・args）を返す。

    画面の入力欄で、画面を切り替えても値が残るようにするために使う（サイドバーと同じ方式）。
    ウィジェットには value を渡さず、この関数の戻り値を ** で渡す。

        st.number_input("毎月の積立額（円）", min_value=0, step=1000,
                        **bind_widget(KEY_SAV_MONTHLY, WIDGET_SAV_MONTHLY))

    Args:
        state_key: 保存用のキー
        widget_key: ウィジェット用のキー
        options: 選択肢のあるウィジェット（radio など）の選択肢。保存した値が選択肢にないときは
            最初の選択肢に戻す（データが変わって選択肢が減ったときにエラーにしないため）
    Returns:
        {"key": widget_key, "on_change": sync_from_widget, "args": (widget_key, state_key)}
    """
    if options is not None and st.session_state[state_key] not in options:
        st.session_state[state_key] = options[0]
    st.session_state[widget_key] = st.session_state[state_key]
    return {"key": widget_key, "on_change": sync_from_widget, "args": (widget_key, state_key)}


def get_savings_conditions() -> dict:
    """貯金・投資の試算の条件を返す（ホームなど、試算の画面以外から読むときに使う）。

    Returns:
        monthly_amount（毎月の積立額、円）、years（期間、年）、
        deposit_rate（預金金利、小数。例：0.005）、rate_choice（投資の年率の選び方）、
        manual_rate（自分で入力した投資の年率、小数）、inflation_pattern（物価上昇率のパターン名）の dict
    """
    return {
        "monthly_amount": st.session_state[KEY_SAV_MONTHLY],
        "years": st.session_state[KEY_SAV_YEARS],
        # 画面では % で入力するので、計算に使う小数に直す（0.5% → 0.005）
        "deposit_rate": st.session_state[KEY_SAV_DEPOSIT_PCT] / 100,
        "rate_choice": st.session_state[KEY_SAV_RATE_CHOICE],
        "manual_rate": st.session_state[KEY_SAV_MANUAL_PCT] / 100,
        "inflation_pattern": st.session_state[KEY_SAV_INFLATION],
    }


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
