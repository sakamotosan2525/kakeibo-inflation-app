"""家計簿の入力（担当：メンバーA。明細CSVの取り込みはメンバーC）。

- 1か月分のまとめ入力：年月を選び、収入と支出を入れる。上の入力欄（クリックだけで入れられる）で1行ずつ足すか、
  表（st.data_editor）に直接入れる（日付には最初からその月の1日を入れる）
- 入力済みの内容を直す・消す・足す：その月のデータがあるときは、入力済みの表でセルを直したり行を消したりして「変更を保存」
- 固定費の登録：家賃・スマホ代・サブスクなどを登録し、まだ入力していない月の表に最初から入れる
- 保存前の入力は下書きとして session_state に残す（タブや別の画面へ移って戻っても消えない。保存したら下書きを消す）
- ファイルで保存・読み込み：家計簿と固定費を1つのExcel（またはそれぞれCSV）でダウンロード（利用者のPCに保存）、
  次回はアップロードで読み込む（.xlsx と .csv のどちらも読める）
- 編集するのはいつも「自分のデータ」（サンプルは変わらない）。データはサーバーに保存しない

計算（表から行を作る・入力済みの表で置きかえる・上書きと追加でまとめる・固定費の重複の確認・ExcelとCSVの読み書き）は
src/data_io.py、session_state の読み書き（下書きも）は src/state.py の関数を使う。
使う部品：st.selectbox、st.date_input、st.number_input、st.text_input、st.data_editor、st.fragment、st.button、st.radio、
          st.file_uploader、st.download_button
"""

import pandas as pd
import streamlit as st
from streamlit.errors import StreamlitInvalidLayoutContextError

from src.constants import (
    AMOUNT_MAX,
    AMOUNT_MIN,
    COL_AMOUNT,
    COL_CATEGORY,
    COL_DATE,
    COL_KIND,
    COL_MEMO,
    CPI_CATEGORIES,
    DATA_USER,
    INCOME_CATEGORIES,
    KIND_EXPENSE,
    KIND_INCOME,
    KINDS,
)
from src.data_io import (
    EDIT_ID,
    SHEET_FIXED,
    SHEET_KAKEIBO,
    MERGE_APPEND,
    MERGE_MODES,
    add_fixed_costs,
    append_rows,
    apply_month_edit,
    clean_fixed_costs,
    edit_table,
    editor_table,
    fixed_costs_to_csv_bytes,
    input_month_options,
    merge_kakeibo,
    month_rows,
    months_in,
    read_excel,
    read_fixed_costs_csv,
    read_kakeibo_csv,
    rows_from_editor,
    to_csv_bytes,
    to_excel_bytes,
)
from src.state import (
    DRAFT_EDIT,
    DRAFT_EXPENSE,
    DRAFT_FIXED,
    DRAFT_INCOME,
    KEY_INPUT_MONTH,
    WIDGET_INPUT_MONTH,
    bind_widget,
    clear_drafts,
    draft_name,
    draft_version,
    editor_base,
    get_data_choice,
    get_editor_version,
    get_entry_count,
    get_fixed_costs,
    get_input_month,
    get_user_kakeibo,
    has_draft,
    mark_downloaded,
    next_entry,
    mark_fixed_downloaded,
    pop_message,
    reset_editors,
    save_draft,
    set_draft,
    set_fixed_costs,
    set_message,
    set_target_month,
    set_user_kakeibo,
    use_user_data,
)

# 部品の key（テストで探しやすいように付ける）。ファイルの選択欄は、読み込んだあとに空に戻すため
# 「key_番号」（番号は get_editor_version()）にする
KEY_SAVE_MODE = "input_save_mode"
KEY_SAVE_MONTH = "input_save_month"
KEY_SAVE_EDIT = "input_save_edit"
KEY_SAVE_FIXED = "input_save_fixed"
KEY_ADD_ROW = "input_add_row"            # 1か月分の入力の「この行を足す」
KEY_ADD_FIXED_ROW = "input_add_fixed_row"  # 固定費の「この行を足す」
ENTRY_MONTH = "entry"                    # 1か月分の入力の入力欄の key の頭
ENTRY_FIXED = "entry_fixed"              # 固定費の入力欄の key の頭
KEY_APPLY_FIXED = "input_apply_fixed"
KEY_DOWNLOAD_EXCEL = "download_excel"
KEY_DOWNLOAD_KAKEIBO = "download_kakeibo"
KEY_DOWNLOAD_FIXED_CSV = "download_fixed_csv"   # 「ファイルで保存・読み込み」の固定費のCSV
KEY_UPLOAD_KAKEIBO = "upload_kakeibo"
KEY_UPLOAD_MODE = "upload_mode"
KEY_LOAD_KAKEIBO = "load_kakeibo"
KEY_DOWNLOAD_FIXED = "download_fixed"
KEY_UPLOAD_FIXED = "upload_fixed"
KEY_LOAD_FIXED = "load_fixed"
# タブにも key を付ける。保存・読み込みのあとに描き直しても、選んでいたタブのままにするため
# （key がないと、上にお知らせが増えたときにタブが作り直され、最初のタブに戻ってしまう）
KEY_INPUT_TABS = "input_tabs"

MODE_HELP = "上書き：その月の今までの内容を消して、新しい内容に置きかえます。追加：今までの内容を残して足します。"
UNSAVED_NOTE = (
    "まだ保存していない入力があります（ほかのタブや画面へ移っても残りますが、ブラウザを閉じると消えます）。"
    "「{button}」を押して保存してください。"
)


def month_label(month: str) -> str:
    """"2026-10" を "2026年10月" にする。"""
    return f"{month[:4]}年{int(month[5:])}月"


def skipped_text(skipped: dict[str, int]) -> str:
    """読み飛ばした行の {理由: 件数} を「◯行を読み飛ばしました（理由：◯行、…）」の文にする。"""
    detail = "、".join(f"{reason}：{n}行" for reason, n in skipped.items())
    return f"{sum(skipped.values())}行を読み飛ばしました（{detail}）。"


def finish(message: str, target_month: str | None = None) -> None:
    """保存・読み込みのあとの共通の処理：使うデータを自分のデータにし、お知らせを入れて描き直す。

    サイドバーは画面より先に描かれるので、st.rerun() で描き直してサイドバーにも反映する。

    Args:
        message: 描き直したあとに出すお知らせ
        target_month: サイドバーの対象の月にする年月（"YYYY-MM"）。
            省略すると自分のデータの一番新しい月にする
    """
    use_user_data()
    if target_month is None:
        user_months = months_in(get_user_kakeibo())
        target_month = user_months[-1] if user_months else None
    set_target_month(target_month)
    set_message(message)
    st.rerun()


def editor_config(categories: list[str]) -> dict:
    """入力の表（st.data_editor）の列の設定：費目はプルダウン、金額は範囲を決めた整数。"""
    return {
        COL_CATEGORY: st.column_config.SelectboxColumn("費目", options=categories),
        COL_AMOUNT: st.column_config.NumberColumn(
            "金額（円）", min_value=AMOUNT_MIN, max_value=AMOUNT_MAX, step=1, format="localized"
        ),
        COL_MEMO: st.column_config.TextColumn("メモ", max_chars=50),
    }


def date_config(month: str) -> dict:
    """入力の表の日付の列の設定：入力する年月の中の日付だけを選べるようにし、最初からその月の1日を入れる。

    default は表の下の「＋」で足した行に入る値（最初から出している行の日付は src/data_io.py の editor_table で入れる）。
    """
    first_day = pd.Timestamp(f"{month}-01")
    last_day = first_day + pd.offsets.MonthEnd(0)   # その月の最後の日
    return {
        COL_DATE: st.column_config.DateColumn(
            "日付", min_value=first_day.date(), max_value=last_day.date(), format="YYYY-MM-DD",
            default=first_day.date(),
            help="最初はその月の1日です。空にしたときも、その月の1日として保存します。",
        )
    }


def draft_editor(name: str, default: pd.DataFrame, key: str, **kwargs) -> pd.DataFrame:
    """下書きを残す入力の表（st.data_editor）を描き、中身を返す。

    表の中身は下書き（src/state.py）に写しておき、別の画面から戻ったときは下書きから表を作り直す。
    入力欄で行を足して下書きを書きかえたときは、下書きの番号が変わるので、表を作り直す。

    Args:
        name: 下書きの名前（draft_name で作る）
        default: 下書きがないときに最初に出す表
        key: st.data_editor の key の頭（後ろに下書きの番号を付ける）
        **kwargs: st.data_editor に渡すほかの引数（column_config など）
    """
    key = f"{key}_{draft_version(name)}"
    edited = st.data_editor(editor_base(name, key, default), key=key, **kwargs)
    save_draft(name, key, edited)
    return edited


def entry_fields(prefix: str, month: str | None = None) -> dict:
    """1行ずつ入力する欄（区分・日付・費目・金額・メモ）を描き、入れた値を返す。

    表のセルはダブルクリックしないと入力できないので、クリックだけで入れられるふつうの入力欄も用意する。
    費目・金額・メモの欄の key には入力欄の番号を付け、行を足したら番号を増やして空に戻す
    （区分と日付は、続けて同じ日の行を入れやすいように残す）。

    Args:
        prefix: 欄の key の頭
        month: 入力する年月（"YYYY-MM"）。渡すと日付の欄を出す（固定費は日付なし）
    Returns:
        {区分, 日付（date か None）, 費目（未選択なら None）, 金額（未入力なら None）, メモ}
    """
    n = get_entry_count()
    cols = st.columns([1.2, 1.3, 1.6, 1.3, 2] if month else [1.2, 1.6, 1.3, 2])
    kind = cols[0].radio("区分", KINDS, index=1, horizontal=True, key=f"{prefix}_kind")
    date = None
    if month:
        first_day = pd.Timestamp(f"{month}-01")
        date = cols[1].date_input(
            "日付", value=first_day.date(), min_value=first_day.date(),
            max_value=(first_day + pd.offsets.MonthEnd(0)).date(), format="YYYY/MM/DD",
            key=f"{prefix}_date_{month}",
        )
    rest = cols[-3:]
    category = rest[0].selectbox(
        "費目", INCOME_CATEGORIES if kind == KIND_INCOME else CPI_CATEGORIES, index=None,
        placeholder="選んでください", key=f"{prefix}_category_{kind}_{n}",
    )
    amount = rest[1].number_input(
        "金額（円）", min_value=AMOUNT_MIN, max_value=AMOUNT_MAX, value=None, step=1,
        placeholder="例：1200", key=f"{prefix}_amount_{n}",
    )
    memo = rest[2].text_input("メモ（なくてもよい）", max_chars=50, key=f"{prefix}_memo_{n}")
    return {COL_KIND: kind, COL_DATE: date, COL_CATEGORY: category, COL_AMOUNT: amount, COL_MEMO: memo}


def rerun_section() -> None:
    """入力の部分（st.fragment）だけを動かし直す。

    st.rerun(scope="fragment") は、その部分だけを動かし直しているときにしか使えない
    （画面全体を動かしているときはエラーになる）ので、そのときは画面全体を動かし直す。
    """
    try:
        st.rerun(scope="fragment")
    except StreamlitInvalidLayoutContextError:
        st.rerun()


def entry_error(entry: dict) -> str | None:
    """入力欄の値が足りないときの文を返す（足りていれば None）。"""
    if not entry[COL_CATEGORY]:
        return "費目を選んでください。"
    if entry[COL_AMOUNT] is None:
        return "金額を入れてください。"
    return None


def entry_text(entry: dict) -> str:
    """足した行のお知らせの文（例：「支出に 食料 1,200円 を足しました」）。"""
    return f"{entry[COL_KIND]}に {entry[COL_CATEGORY]} {int(entry[COL_AMOUNT]):,}円 を足しました。"


@st.fragment
def month_input_section(month: str, prefill: pd.DataFrame | None, has_month: bool) -> None:
    """1か月分の入力：収入と支出の表と、保存のボタン。

    st.fragment にして、表を1回直したときに、この部分だけを動かし直す（画面全体を動かすと重いため）。
    """
    label = month_label(month)
    version = get_editor_version()
    income_name = draft_name(DRAFT_INCOME, month)
    expense_name = draft_name(DRAFT_EXPENSE, month)

    # 1行ずつ入力する欄（足した行は下の表に入る）
    st.markdown("**1行ずつ入力**")
    entry = entry_fields(ENTRY_MONTH, month)
    add_clicked = st.button("この行を足す", key=KEY_ADD_ROW, icon=":material/add:")
    entry_message = st.empty()   # 入力欄の値が足りないときの注意

    note = st.empty()   # 下書きがあるときの注意（表を描いたあとで中身を入れる）
    st.markdown(f"**{label}の収入**")
    income = draft_editor(
        income_name,
        editor_table(prefill, KIND_INCOME, month),
        key=f"income_editor_{month}_{version}",
        num_rows="dynamic",
        hide_index=True,
        column_config={**date_config(month), **editor_config(INCOME_CATEGORIES)},
    )
    st.markdown(f"**{label}の支出**")
    expense = draft_editor(
        expense_name,
        editor_table(prefill, KIND_EXPENSE, month),
        key=f"expense_editor_{month}_{version}",
        num_rows="dynamic",
        hide_index=True,
        column_config={**date_config(month), **editor_config(CPI_CATEGORIES)},
    )
    st.caption(
        "上の入力欄で足した行は、この表に入ります。表のセルはダブルクリック（またはクリックしてEnter）で直せます。"
        "金額が空・0の行は保存しません。"
    )
    if has_draft(income_name, expense_name):
        note.warning(UNSAVED_NOTE.format(button="この月の分を保存"))

    if add_clicked:
        error = entry_error(entry)
        if error:
            entry_message.warning(error)
        else:
            # 区分に合う表（収入か支出）の下書きに1行足し、表を作り直す
            name, table = (income_name, income) if entry[COL_KIND] == KIND_INCOME else (expense_name, expense)
            row = pd.DataFrame({
                COL_DATE: [pd.Timestamp(entry[COL_DATE])],
                COL_CATEGORY: [entry[COL_CATEGORY]],
                COL_AMOUNT: [int(entry[COL_AMOUNT])],
                COL_MEMO: [entry[COL_MEMO]],
            })
            set_draft(name, append_rows(table, row))
            next_entry()   # 費目・金額・メモの欄を空に戻す
            st.toast(entry_text(entry) + "最後に「この月の分を保存」を押してください。")
            rerun_section()

    mode = MERGE_APPEND
    if has_month:
        st.warning(f"{label}のデータがもうあります。保存のしかたを選んでください。")
        mode = st.radio("同じ月のデータの扱い", MERGE_MODES, index=1, horizontal=True,
                        help=MODE_HELP, key=KEY_SAVE_MODE)
    if st.button("この月の分を保存", type="primary", key=KEY_SAVE_MONTH):
        rows, skipped = rows_from_editor(income, expense, month)
        if rows.empty:
            st.warning("保存する行がありません（金額を入れた行がありません）。")
        else:
            set_user_kakeibo(merge_kakeibo(get_user_kakeibo(), rows, mode))
            # この月の入力の下書きと、入力済みの表の下書き（中身が変わったので）を消す
            clear_drafts(income_name, expense_name, draft_name(DRAFT_EDIT, month))
            reset_editors()
            text = f"{label}の{len(rows)}件を「自分のデータ」に保存しました（{mode}）。"
            if skipped:
                text += skipped_text(skipped)
            finish(text + "閉じる前に「ファイルで保存・読み込み」からダウンロードしてください。", month)


@st.fragment
def edit_section(month: str) -> None:
    """入力済みの内容を直す・消す・足す表と、「変更を保存」のボタン（st.fragment にする理由は month_input_section と同じ）。"""
    label = month_label(month)
    user_df = get_user_kakeibo()
    name = draft_name(DRAFT_EDIT, month)
    table = edit_table(user_df, month)
    # 費目のプルダウン：収入と支出の費目をあわせたもの（CSVで読み込んだほかの収入の費目も選べるようにする）
    categories = INCOME_CATEGORIES + CPI_CATEGORIES
    categories += sorted(set(table[COL_CATEGORY]) - set(categories))
    note = st.empty()

    edited = draft_editor(
        name,
        table,
        key=f"edit_editor_{month}_{get_editor_version()}",
        num_rows="dynamic",
        hide_index=True,
        column_config={
            **date_config(month),
            COL_KIND: st.column_config.SelectboxColumn("区分", options=KINDS, default=KIND_EXPENSE),
            **editor_config(categories),
            EDIT_ID: None,   # 元の行を見分ける列は画面に出さない
        },
    )
    st.caption(
        "セルをダブルクリックすると直せます。行を消すときは、左はしのますで行を選んでから、"
        "表の右上のごみ箱を押します。行は表の下の「＋」で足せます。"
    )
    if has_draft(name):
        note.warning(UNSAVED_NOTE.format(button="変更を保存"))

    if st.button("変更を保存", type="primary", key=KEY_SAVE_EDIT):
        result = apply_month_edit(user_df, edited, month)
        if not (result.changed or result.deleted or result.added or result.skipped):
            st.info("変更はありません。")
            return
        # 全部の行を消して自分のデータが空になったときは、ダウンロードするものがないので未ダウンロードの印を付けない
        set_user_kakeibo(result.df, unsaved=not result.df.empty)
        clear_drafts(name)
        reset_editors()
        text = (f"{label}の内容を保存しました（直した行：{result.changed}、消した行：{result.deleted}、"
                f"足した行：{result.added}）。")
        if result.skipped:
            text += skipped_text(result.skipped)
        finish(text + "閉じる前に「ファイルで保存・読み込み」からダウンロードしてください。", month)


@st.fragment
def fixed_section() -> None:
    """固定費の表と、保存のボタン（st.fragment にする理由は month_input_section と同じ）。"""
    fixed = get_fixed_costs()
    name = draft_name(DRAFT_FIXED)

    st.markdown("**1行ずつ入力**")
    entry = entry_fields(ENTRY_FIXED)
    add_clicked = st.button("この行を足す", key=KEY_ADD_FIXED_ROW, icon=":material/add:")
    entry_message = st.empty()

    note = st.empty()
    st.markdown("**登録する固定費**")
    fixed_editor = draft_editor(
        name,
        fixed.assign(**{COL_AMOUNT: pd.array(fixed[COL_AMOUNT].to_numpy(), dtype="Int64")}),
        key=f"fixed_editor_{get_editor_version()}",
        num_rows="dynamic",
        hide_index=True,
        column_config={
            COL_KIND: st.column_config.SelectboxColumn("区分", options=KINDS),
            **editor_config(INCOME_CATEGORIES + CPI_CATEGORIES),
        },
    )
    st.caption(
        "上の入力欄で足した行は、この表に入ります。表のセルはダブルクリック（またはクリックしてEnter）で直せます。"
        "支出の費目は10大費目から選んでください（収入の費目を選んだ支出の行は保存しません）。"
    )
    if has_draft(name):
        note.warning(UNSAVED_NOTE.format(button="固定費を保存"))

    if add_clicked:
        error = entry_error(entry)
        if error:
            entry_message.warning(error)
        else:
            row = pd.DataFrame({
                COL_KIND: [entry[COL_KIND]],
                COL_CATEGORY: [entry[COL_CATEGORY]],
                COL_AMOUNT: [int(entry[COL_AMOUNT])],
                COL_MEMO: [entry[COL_MEMO]],
            })
            set_draft(name, append_rows(fixed_editor, row))
            next_entry()
            st.toast(entry_text(entry) + "最後に「固定費を保存」を押してください。")
            rerun_section()

    if st.button("固定費を保存", type="primary", key=KEY_SAVE_FIXED):
        new_fixed, skipped = clean_fixed_costs(fixed_editor)
        set_fixed_costs(new_fixed)
        clear_drafts(name)
        reset_editors()
        text = f"固定費を{len(new_fixed)}件保存しました。"
        if skipped:
            text += skipped_text(skipped)
        set_message(text + "閉じる前に「ファイルで保存・読み込み」から、家計簿と一緒にExcelでダウンロードしてください。")
        st.rerun()


st.title("家計簿の入力")
# 画面の使い方（ボタンの名前は下のタブ・ボタンと同じにする）
st.markdown(
    "年月を選んで収入と支出を入れ（「1行ずつ入力」の欄か、下の表に直接）、「この月の分を保存」を押します。"
    "閉じる前に「ファイルで保存・読み込み」からダウンロードしてください。"
)
if get_data_choice() != DATA_USER:
    st.info("入力した内容は「自分のデータ」に入ります（サンプルは変わりません）。")

message = pop_message()
if message:
    st.success(message)

user_df = get_user_kakeibo()
fixed = get_fixed_costs()
version = get_editor_version()

tab_month, tab_fixed, tab_csv = st.tabs(
    ["1か月分の入力", "固定費の登録", "ファイルで保存・読み込み"], key=KEY_INPUT_TABS, on_change="rerun"
)

# =====================================================================
# 1か月分のまとめ入力
# =====================================================================
with tab_month:
    # 年月（初期値は先月。月初めに先月分を入力する使い方のため）
    month_options = input_month_options()
    st.selectbox(
        "入力する年月",
        month_options,
        format_func=month_label,
        **bind_widget(KEY_INPUT_MONTH, WIDGET_INPUT_MONTH, options=month_options, default=month_options[1]),
    )
    month = get_input_month()
    label = month_label(month)
    existing = month_rows(user_df, month)
    has_month = not existing.empty

    # その月のデータがまだないときだけ、表に固定費を最初から入れておく
    prefill = None if has_month else fixed
    if not has_month and not fixed.empty:
        st.caption("登録した固定費を最初から入れています。金額が違う月は直してください。")

    month_input_section(month, prefill, has_month)

    if has_month:
        st.divider()
        st.markdown(f"**{label}に入力済みの内容**")
        income_total = existing.loc[existing[COL_KIND] == KIND_INCOME, COL_AMOUNT].sum()
        expense_total = existing.loc[existing[COL_KIND] == KIND_EXPENSE, COL_AMOUNT].sum()
        st.caption(f"保存済み（{len(existing)}件）：収入 {income_total:,}円 ／ 支出 {expense_total:,}円 ／ "
                   f"収支 {income_total - expense_total:+,}円")
        edit_section(month)

        # その月のデータがもうあるときは自動で入れず、ボタンを押したときだけ固定費を足す
        if not fixed.empty:
            if st.button("固定費を反映", key=KEY_APPLY_FIXED,
                         help="登録した固定費のうち、この月にまだない行（区分・費目・金額・メモが同じ行がない）を足します。"):
                new_df, added, dup = add_fixed_costs(user_df, fixed, month)
                if added:
                    set_user_kakeibo(new_df)
                    clear_drafts(draft_name(DRAFT_EDIT, month))   # 入力済みの表の中身が変わるので下書きを消す
                    reset_editors()
                    finish(f"{label}に固定費を{added}件足しました（{dup}件は同じ行があったので足しませんでした）。", month)
                else:
                    st.info(f"同じ行がもうあるので、足す固定費はありません（{dup}件）。")

# =====================================================================
# 固定費の登録（「ファイルで保存・読み込み」のExcelに家計簿と一緒に入る。固定費だけのCSVでも保存できる）
# =====================================================================
with tab_fixed:
    st.caption(
        "家賃・スマホ代・サブスク・仕送りなど、毎月決まった金額を登録しておくと、"
        "まだ入力していない月の表に最初から入ります。固定費は「ファイルで保存・読み込み」のExcelに"
        "家計簿と一緒に入ります（下のボタンで、固定費だけをCSVでダウンロードすることもできます）。"
    )
    fixed_section()

    st.download_button(
        "固定費をCSVでダウンロード",
        data=fixed_costs_to_csv_bytes(fixed),
        file_name=f"fixed_costs_{pd.Timestamp.today():%Y%m%d}.csv",
        mime="text/csv",
        on_click=mark_fixed_downloaded,
        disabled=fixed.empty,
        key=KEY_DOWNLOAD_FIXED,
    )

    fixed_file = st.file_uploader("固定費のCSVを読み込む（今の固定費と置きかえます）", type=["csv"],
                                  key=f"{KEY_UPLOAD_FIXED}_{version}")
    if fixed_file is not None:
        try:
            fixed_result = read_fixed_costs_csv(fixed_file)
        except ValueError as e:
            st.error(str(e))
        else:
            if fixed_result.skipped:
                st.warning(skipped_text(fixed_result.skipped))
            if fixed_result.df.empty:
                st.error("読み込める行がありません。")
            else:
                st.success(f"CSVを確認しました。固定費 {len(fixed_result.df)}件を読み込めます。"
                           "「この固定費を読み込む」を押すと反映します。")
            # 画面が動き直すたびに読み込まないように、ボタンを押したときだけ反映する
            if st.button("この固定費を読み込む", key=KEY_LOAD_FIXED, disabled=fixed_result.df.empty):
                set_fixed_costs(fixed_result.df, unsaved=False)
                clear_drafts(DRAFT_FIXED)   # 固定費を置きかえるので、固定費の表の下書きも消す
                reset_editors()
                set_message(f"固定費を{len(fixed_result.df)}件読み込みました。")
                st.rerun()

# =====================================================================
# ファイルで保存（ダウンロード）・読み込み（アップロード）：Excel（家計簿と固定費）と CSV
# =====================================================================
def mark_all_downloaded() -> None:
    """Excel（家計簿と固定費）をダウンロードしたとき、家計簿と固定費の両方の未ダウンロードの印を消す。"""
    mark_downloaded()
    mark_fixed_downloaded()


def overlap_mode(new_months: list[str]) -> str:
    """読み込む家計簿の月が自分のデータにもうあれば、上書きか追加かを選ぶ欄を出し、選んだ方を返す。"""
    overlap = sorted(set(new_months) & set(months_in(user_df)))
    if not overlap:
        return MERGE_APPEND
    st.warning(
        f"自分のデータにもうある月が{len(overlap)}か月あります"
        f"（{'、'.join(month_label(m) for m in overlap[:6])}{' など' if len(overlap) > 6 else ''}）。"
        "読み込みのしかたを選んでください。"
    )
    return st.radio("同じ月のデータの扱い", MERGE_MODES, index=1, horizontal=True,
                    help=MODE_HELP, key=KEY_UPLOAD_MODE)


def kakeibo_summary(df: pd.DataFrame) -> str:
    """家計簿の件数と期間の文（例：「家計簿 120件（2026年1月〜2026年10月、10か月分）」）。"""
    months = months_in(df)
    return f"家計簿 {len(df)}件（{month_label(months[0])}〜{month_label(months[-1])}、{len(months)}か月分）"


def load_files(kakeibo_df: pd.DataFrame, fixed_df: pd.DataFrame | None, mode: str) -> None:
    """読み込んだ家計簿（と固定費）を反映して描き直す（「読み込む」を押したとき）。

    - 家計簿：自分のデータがなければそのまま入れる（手元のファイルと同じなので未ダウンロードの印は付けない）。
      あれば、上書きか追加でまとめる。行がなければ家計簿は変えない
    - 固定費：行があれば今の固定費と置きかえる（ファイルと同じなので未ダウンロードの印は付けない）。
      None（CSV・固定費のシートがない）や空なら、今の固定費はそのまま
    """
    reset_editors()   # ファイルの選択欄と入力の表を新しくする
    parts = []
    if fixed_df is not None and not fixed_df.empty:
        set_fixed_costs(fixed_df, unsaved=False)
        clear_drafts(DRAFT_FIXED)   # 固定費を置きかえるので、固定費の表の下書きも消す
        parts.append(f"固定費 {len(fixed_df)}件")
    if kakeibo_df.empty:
        set_message(f"{'・'.join(parts)}を読み込みました。")
        st.rerun()
    clear_drafts(DRAFT_EDIT)   # 自分のデータが変わるので、入力済みの表の下書きを消す
    if no_user_data:
        set_user_kakeibo(kakeibo_df, unsaved=False)
        finish(f"{'・'.join([f'家計簿 {len(kakeibo_df)}件'] + parts)}を読み込みました。")
    else:
        set_user_kakeibo(merge_kakeibo(user_df, kakeibo_df, mode))
        finish(f"{'・'.join([f'家計簿 {len(kakeibo_df)}件（{mode}）'] + parts)}を読み込みました。")


with tab_csv:
    today = pd.Timestamp.today()
    no_user_data = user_df is None or user_df.empty

    st.markdown("**ダウンロード（自分のPCに保存）**")
    if no_user_data:
        st.caption("自分のデータはまだありません。入力するか、前にダウンロードしたファイルを読み込んでください。")
    else:
        st.caption(
            f"自分のデータ：{kakeibo_summary(user_df)}、固定費 {len(fixed)}件。"
            "データはサーバーに保存されないので、閉じる前にダウンロードしてください。"
        )
    # いちばん上：家計簿と固定費を1つのExcelファイルで
    st.download_button(
        "家計簿と固定費をExcelでダウンロード",
        data=to_excel_bytes(user_df, fixed),
        file_name=f"kakeibo_{today:%Y%m%d}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        on_click=mark_all_downloaded,
        disabled=no_user_data and fixed.empty,
        type="primary",
        icon=":material/download:",
        key=KEY_DOWNLOAD_EXCEL,
    )
    st.caption(f"シート「{SHEET_KAKEIBO}」と「{SHEET_FIXED}」が入った1つのファイルです。Excelで直して、また読み込めます。")

    # これまでのCSV（家計簿と固定費は別のファイル）
    st.markdown("CSVでダウンロード（家計簿と固定費は別のファイル）")
    csv_kakeibo, csv_fixed = st.columns(2)
    csv_kakeibo.download_button(
        "家計簿をCSVでダウンロード",
        data=b"" if no_user_data else to_csv_bytes(user_df),
        file_name=f"kakeibo_{today:%Y%m%d}.csv",
        mime="text/csv",
        on_click=mark_downloaded,
        disabled=no_user_data,
        key=KEY_DOWNLOAD_KAKEIBO,
    )
    csv_fixed.download_button(
        "固定費をCSVでダウンロード",
        data=fixed_costs_to_csv_bytes(fixed),
        file_name=f"fixed_costs_{today:%Y%m%d}.csv",
        mime="text/csv",
        on_click=mark_fixed_downloaded,
        disabled=fixed.empty,
        key=KEY_DOWNLOAD_FIXED_CSV,
    )

    st.markdown("**読み込み（前にダウンロードしたファイル）**")
    uploaded = st.file_uploader(
        "Excel（.xlsx：家計簿と固定費）か、家計簿のCSV（日付・区分・費目・金額・メモの列。UTF-8 か Shift_JIS）を選ぶ",
        type=["xlsx", "csv"],
        key=f"{KEY_UPLOAD_KAKEIBO}_{version}",
    )
    if uploaded is not None:
        is_excel = uploaded.name.lower().endswith(".xlsx")
        try:
            if is_excel:
                excel = read_excel(uploaded)
                kakeibo_result, fixed_result = excel.kakeibo, excel.fixed
            else:
                kakeibo_result, fixed_result = read_kakeibo_csv(uploaded), None
        except ValueError as e:
            st.error(str(e))
        else:
            # 読み飛ばした行（シートごと）
            for sheet, res in [(SHEET_KAKEIBO, kakeibo_result), (SHEET_FIXED, fixed_result)]:
                if res is not None and res.skipped:
                    st.warning(f"{sheet}：{skipped_text(res.skipped)}" if is_excel else skipped_text(res.skipped))
            fixed_rows = None if fixed_result is None else fixed_result.df
            has_fixed = fixed_rows is not None and not fixed_rows.empty
            if kakeibo_result.df.empty and not has_fixed:
                st.error("読み込める行がありません。")
            else:
                # 読み込む前に、家計簿◯件・固定費◯件を読み込めることを出す
                parts = []
                if not kakeibo_result.df.empty:
                    parts.append(kakeibo_summary(kakeibo_result.df))
                if is_excel:
                    parts.append(f"固定費 {len(fixed_rows)}件" if has_fixed else "固定費 0件（今の固定費はそのまま）")
                text = f"{'Excel' if is_excel else 'CSV'}を確認しました。{'・'.join(parts)}を読み込めます。"
                text += "「読み込む」を押すと、家計簿は「自分のデータ」に入ります。"
                if has_fixed:
                    text += "固定費は今の固定費と置きかえます。"
                st.success(text)
                mode = MERGE_APPEND if kakeibo_result.df.empty else overlap_mode(months_in(kakeibo_result.df))
                # 画面が動き直すたびに同じファイルを何度も読み込まないように、ボタンを押したときだけ反映する
                if st.button("読み込む", key=KEY_LOAD_KAKEIBO, type="primary"):
                    load_files(kakeibo_result.df, fixed_rows, mode)

    # TODO（Cの明細CSVの取り込みができたらつなぐ）：銀行・カードの明細CSVの取り込み（src/statement_import.py）
