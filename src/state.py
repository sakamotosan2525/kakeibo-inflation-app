"""st.session_state の共通関数（担当：メンバーA）。

各画面は st.session_state を直接さわらず、ここの関数を使う。
（キーの名前のまちがいや、初期化し忘れを防ぐため）

データはサーバーには保存しない。利用者の家計簿は session_state にだけ置き、
ブラウザを閉じると消えるので、閉じる前にCSVでダウンロードしてもらう。
"""

import pandas as pd
import streamlit as st

from src import savings
from src.constants import DATA_STUDENT, DATA_USER, INFLATION_PATTERN_DEFAULT
from src.data_io import empty_fixed_costs, load_sample, months_in

# ---- session_state のキーの名前 ----
KEY_DATA_CHOICE = "data_choice"          # 使うデータ（サンプル：大学生／サンプル：社会人／自分のデータ）
KEY_USER_KAKEIBO = "user_kakeibo"        # 自分のデータ（DataFrame か None）
KEY_TARGET_MONTH = "target_month"        # 対象の月（"YYYY-MM" か None）
KEY_UNSAVED = "has_unsaved_input"        # 自分のデータに未ダウンロードの入力があるか（True / False）
KEY_FIXED_COSTS = "fixed_costs"          # 固定費（区分・費目・金額・メモの DataFrame か None）
KEY_FIXED_UNSAVED = "has_unsaved_fixed"  # 固定費に未ダウンロードの変更があるか（True / False）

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
KEY_SAV_FUND = "sav_fund"                    # 投資先（全世界株式／米国株式／日本株式）
WIDGET_SAV_MONTHLY = "_widget_sav_monthly"
WIDGET_SAV_YEARS = "_widget_sav_years"
WIDGET_SAV_DEPOSIT_PCT = "_widget_sav_deposit_pct"
WIDGET_SAV_RATE_CHOICE = "_widget_sav_rate_choice"
WIDGET_SAV_MANUAL_PCT = "_widget_sav_manual_pct"
WIDGET_SAV_INFLATION = "_widget_sav_inflation"
WIDGET_SAV_FUND = "_widget_sav_fund"

# ---- 家計簿の入力画面（app_pages/kakeibo_input.py） ----
KEY_INPUT_MONTH = "input_month"              # 入力する年月（"YYYY-MM" か None。None なら先月）
WIDGET_INPUT_MONTH = "_widget_input_month"
KEY_EDITOR_VERSION = "editor_version"        # 入力の表を空に戻すための番号（保存したら1つ増やす）
KEY_MESSAGE = "page_message"                 # st.rerun() のあとに出すお知らせ（文字列か None）
# 保存前の入力の下書き（{下書きの名前: DataFrame} か None）。タブや画面を移っても入力を残すため。
# 名前は draft_name() で作る（例："収入/2026-10"、"入力済み/2026-10"、"固定費"）
KEY_DRAFTS = "input_drafts"
# 入力の表に渡した元の表（{下書きの名前: (表の key, DataFrame)} か None）。下書きから表を作り直すときに使う
KEY_DRAFT_BASES = "input_draft_bases"
# 下書きの番号（{下書きの名前: 番号} か None）。入力欄で行を足して下書きを書きかえたら、番号を増やして表を作り直す
KEY_DRAFT_VERSIONS = "input_draft_versions"
# 入力欄（1行ずつ入力）の番号。行を足したら1つ増やし、費目・金額・メモの欄を空に戻す
KEY_ENTRY_COUNT = "input_entry_count"

# 下書きの種類（draft_name の part）
DRAFT_INCOME = "収入"
DRAFT_EXPENSE = "支出"
DRAFT_EDIT = "入力済み"
DRAFT_FIXED = "固定費"

# キー → 初期値
_DEFAULTS = {
    KEY_DATA_CHOICE: DATA_STUDENT,
    KEY_USER_KAKEIBO: None,
    KEY_TARGET_MONTH: None,
    KEY_UNSAVED: False,
    KEY_FIXED_COSTS: None,
    KEY_FIXED_UNSAVED: False,
    KEY_INPUT_MONTH: None,
    KEY_EDITOR_VERSION: 0,
    KEY_MESSAGE: None,
    KEY_DRAFTS: None,
    KEY_DRAFT_BASES: None,
    KEY_DRAFT_VERSIONS: None,
    KEY_ENTRY_COUNT: 0,
    KEY_SAV_MONTHLY: savings.DEFAULT_MONTHLY,
    KEY_SAV_YEARS: savings.DEFAULT_YEARS,
    KEY_SAV_DEPOSIT_PCT: savings.DEFAULT_DEPOSIT_RATE_PCT,
    KEY_SAV_RATE_CHOICE: savings.RATE_FULL,
    KEY_SAV_MANUAL_PCT: savings.DEFAULT_MANUAL_RATE_PCT,
    KEY_SAV_INFLATION: INFLATION_PATTERN_DEFAULT,
    KEY_SAV_FUND: savings.DEFAULT_FUND,
}


def init_state() -> None:
    """session_state にまだないキーへ初期値を入れる（main.py で毎回呼ぶ）。"""
    for key, value in _DEFAULTS.items():
        if key not in st.session_state:
            st.session_state[key] = value


def sync_from_widget(widget_key: str, state_key: str) -> None:
    """ウィジェットの値を保存用のキーへ写す（selectbox などの on_change に渡す）。"""
    st.session_state[state_key] = st.session_state[widget_key]


def bind_widget(state_key: str, widget_key: str, options: list | None = None, default=None) -> dict:
    """保存した値をウィジェットへ戻し、ウィジェットに渡す引数（key・on_change・args）を返す。

    画面の入力欄で、画面を切り替えても値が残るようにするために使う（サイドバーと同じ方式）。
    ウィジェットには value を渡さず、この関数の戻り値を ** で渡す。

        st.number_input("毎月の積立額（円）", min_value=0, step=1000,
                        **bind_widget(KEY_SAV_MONTHLY, WIDGET_SAV_MONTHLY))

    Args:
        state_key: 保存用のキー
        widget_key: ウィジェット用のキー
        options: 選択肢のあるウィジェット（radio など）の選択肢。保存した値が選択肢にないときは
            default（なければ最初の選択肢）に戻す（データが変わって選択肢が減ったときにエラーにしないため）
        default: 保存した値が選択肢にないときに使う値（options のどれか）
    Returns:
        {"key": widget_key, "on_change": sync_from_widget, "args": (widget_key, state_key)}
    """
    if options is not None and st.session_state[state_key] not in options:
        st.session_state[state_key] = default if default in options else options[0]
    st.session_state[widget_key] = st.session_state[state_key]
    return {"key": widget_key, "on_change": sync_from_widget, "args": (widget_key, state_key)}


def get_savings_conditions() -> dict:
    """貯金・投資の試算の条件を返す（ホームなど、試算の画面以外から読むときに使う）。

    Returns:
        monthly_amount（毎月の積立額、円）、years（期間、年）、
        deposit_rate（預金金利、小数。例：0.005）、rate_choice（投資の年率の選び方）、
        manual_rate（自分で入力した投資の年率、小数）、inflation_pattern（物価上昇率のパターン名）、
        fund（投資先の名前）の dict
    """
    return {
        "monthly_amount": st.session_state[KEY_SAV_MONTHLY],
        "years": st.session_state[KEY_SAV_YEARS],
        # 画面では % で入力するので、計算に使う小数に直す（0.5% → 0.005）
        "deposit_rate": st.session_state[KEY_SAV_DEPOSIT_PCT] / 100,
        "rate_choice": st.session_state[KEY_SAV_RATE_CHOICE],
        "manual_rate": st.session_state[KEY_SAV_MANUAL_PCT] / 100,
        "inflation_pattern": st.session_state[KEY_SAV_INFLATION],
        "fund": st.session_state[KEY_SAV_FUND],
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


def get_user_kakeibo() -> pd.DataFrame | None:
    """サイドバーでどれを選んでいても、いつも「自分のデータ」を返す（まだなければ None）。

    入力画面では、編集するのはいつも自分のデータなので、get_kakeibo() ではなくこちらを使う。
    """
    return st.session_state[KEY_USER_KAKEIBO]


def set_user_kakeibo(df: pd.DataFrame, unsaved: bool = True) -> None:
    """自分のデータを入れる。

    Args:
        df: 自分のデータ（家計簿のDataFrame）
        unsaved: True なら「未ダウンロードの入力あり」の印を付ける。
            CSVを読み込んだだけで、手元のファイルと同じ内容のときは False にする
    """
    st.session_state[KEY_USER_KAKEIBO] = df
    st.session_state[KEY_UNSAVED] = unsaved


def use_user_data() -> None:
    """使うデータを「自分のデータ」に切り替える。

    サイドバーは画面より先に描かれるので、画面の中で切り替えたあとは st.rerun() で描き直す。
    """
    st.session_state[KEY_DATA_CHOICE] = DATA_USER


def mark_downloaded() -> None:
    """自分のデータの「未ダウンロードの入力あり」の印を消す（ダウンロードしたときに呼ぶ）。"""
    st.session_state[KEY_UNSAVED] = False


def get_fixed_costs() -> pd.DataFrame:
    """固定費（区分・費目・金額・メモ）を返す。まだ登録していなければ行のない表を返す。"""
    fixed = st.session_state[KEY_FIXED_COSTS]
    return empty_fixed_costs() if fixed is None else fixed


def set_fixed_costs(df: pd.DataFrame, unsaved: bool = True) -> None:
    """固定費を入れる（unsaved が True なら「未ダウンロードの変更あり」の印を付ける）。"""
    st.session_state[KEY_FIXED_COSTS] = df
    st.session_state[KEY_FIXED_UNSAVED] = unsaved


def mark_fixed_downloaded() -> None:
    """固定費の「未ダウンロードの変更あり」の印を消す（固定費CSVをダウンロードしたときに呼ぶ）。"""
    st.session_state[KEY_FIXED_UNSAVED] = False


def has_unsaved_input() -> bool:
    """自分のデータか固定費に、未ダウンロードの入力があれば True を返す（サイドバーの注意に使う）。"""
    return bool(st.session_state[KEY_UNSAVED] or st.session_state[KEY_FIXED_UNSAVED])


def get_input_month() -> str | None:
    """入力画面で選んでいる年月（"YYYY-MM"）を返す。"""
    return st.session_state[KEY_INPUT_MONTH]


def set_message(text: str) -> None:
    """st.rerun() のあとに画面に出すお知らせを入れる（rerun すると、その前に出した表示は消えるため）。"""
    st.session_state[KEY_MESSAGE] = text


def pop_message() -> str | None:
    """お知らせを取り出して消す（1回だけ表示するため）。なければ None。"""
    text = st.session_state[KEY_MESSAGE]
    st.session_state[KEY_MESSAGE] = None
    return text


def get_editor_version() -> int:
    """入力の表の番号を返す（st.data_editor の key に付け、保存したら表を空に戻すため）。"""
    return st.session_state[KEY_EDITOR_VERSION]


def reset_editors() -> None:
    """入力の表を空（または固定費だけ）に戻す（番号を1つ増やすと、新しい表として描かれる）。"""
    st.session_state[KEY_EDITOR_VERSION] += 1


def get_target_month() -> str | None:
    """サイドバーで選んだ対象の月を "YYYY-MM" の文字列で返す（データがなければ None）。"""
    return st.session_state[KEY_TARGET_MONTH]


def set_target_month(month: str | None) -> None:
    """サイドバーの対象の月を変える（保存・読み込みのあとに、その月を見られるようにするため）。

    サイドバーは画面より先に描かれるので、変えたあとは st.rerun() で描き直す。
    データにない月を入れても、main.py が最新の月に直す。
    """
    st.session_state[KEY_TARGET_MONTH] = month


def available_months(df: pd.DataFrame | None) -> list[str]:
    """家計簿にある月の一覧を "YYYY-MM" の文字列で、古い順に返す。"""
    return months_in(df)


# ---------------------------------------------------------------------
# 保存前の入力の下書き（家計簿の入力画面の表）
# ---------------------------------------------------------------------
# st.data_editor の編集中の中身は、その表が描かれている間だけ残る。
# 別の画面へ行くと Streamlit が表の中身を消すので、表の中身を下書きとして別のキーに写しておき、
# 戻ってきたときは下書きから表を作り直す。

def _dict(key: str) -> dict:
    """session_state の dict を返す（まだなければ空の dict を入れる。利用者ごとに別の dict にするため）。"""
    if st.session_state[key] is None:
        st.session_state[key] = {}
    return st.session_state[key]


def draft_name(part: str, month: str | None = None) -> str:
    """下書きの名前を返す。例：draft_name(DRAFT_INCOME, "2026-10") → "収入/2026-10"、draft_name(DRAFT_FIXED) → "固定費"。"""
    return part if month is None else f"{part}/{month}"


def editor_base(name: str, editor_key: str, default: pd.DataFrame) -> pd.DataFrame:
    """入力の表（st.data_editor）に渡す元の表を返す。

    表がこの画面で描かれ続けている間は、前と同じ元の表を返す
    （st.data_editor は、元の表に「直したところ」を足して中身を作るので、元の表を変えると直したところがずれる）。
    表の中身が消えたとき（別の画面から戻った・表の key が変わった）は、下書きがあれば下書きから、
    なければ default から作り直す。

    Args:
        name: 下書きの名前（draft_name で作る）
        editor_key: st.data_editor の key
        default: 下書きがないときの表（固定費を入れた表など）
    Returns:
        st.data_editor に渡す表
    """
    bases = _dict(KEY_DRAFT_BASES)
    stored = bases.get(name)
    if stored is None or stored[0] != editor_key or editor_key not in st.session_state:
        draft = _dict(KEY_DRAFTS).get(name)
        base = default if draft is None else draft
        bases[name] = (editor_key, base)
        return base
    return stored[1]


def save_draft(name: str, editor_key: str, edited: pd.DataFrame) -> None:
    """st.data_editor の中身を下書きに写す（表で何か直したとき、または下書きがもうあるとき）。

    Args:
        name: 下書きの名前
        editor_key: st.data_editor の key（直したところがあるかを調べる）
        edited: st.data_editor が返した表
    """
    widget = st.session_state.get(editor_key) or {}
    changed = any(widget.get(k) for k in ("edited_rows", "added_rows", "deleted_rows"))
    drafts = _dict(KEY_DRAFTS)
    if changed or name in drafts:
        drafts[name] = edited.copy()


def draft_version(name: str) -> int:
    """下書きの番号を返す（入力の表の key に付ける。set_draft で下書きを書きかえると増える）。"""
    return _dict(KEY_DRAFT_VERSIONS).get(name, 0)


def set_draft(name: str, df: pd.DataFrame) -> None:
    """下書きを書きかえる（入力欄で行を足したとき）。番号を増やし、表を下書きから作り直す。"""
    _dict(KEY_DRAFTS)[name] = df.copy()
    _dict(KEY_DRAFT_BASES).pop(name, None)
    versions = _dict(KEY_DRAFT_VERSIONS)
    versions[name] = versions.get(name, 0) + 1


def get_entry_count() -> int:
    """入力欄の番号を返す（費目・金額・メモの欄の key に付ける）。"""
    return st.session_state[KEY_ENTRY_COUNT]


def next_entry() -> None:
    """入力欄の番号を1つ増やす（行を足したあとに、費目・金額・メモの欄を空に戻すため）。"""
    st.session_state[KEY_ENTRY_COUNT] += 1


def has_draft(*names: str) -> bool:
    """名前のどれかの下書きがあれば True を返す。"""
    drafts = _dict(KEY_DRAFTS)
    return any(name in drafts for name in names)


def clear_drafts(*prefixes: str) -> None:
    """名前が prefixes のどれかで始まる下書きを消す（保存したとき）。

    例：clear_drafts(draft_name(DRAFT_INCOME, "2026-10")) はその月の収入の下書きだけ、
    clear_drafts(DRAFT_EDIT) は全部の月の入力済みの下書きを消す。
    """
    for key in (KEY_DRAFTS, KEY_DRAFT_BASES):
        table = _dict(key)
        for name in [n for n in table if n.startswith(prefixes)]:
            del table[name]
