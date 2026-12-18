"""家計簿の入力と保存・読み込み（src/data_io.py と app_pages/kakeibo_input.py）のテスト（担当：メンバーA）。

実行：プロジェクトのルートで  pytest

- CSVの読み込み：UTF-8（BOM付き）・Shift_JIS・列が足りない・読めない値の行
- Excel（家計簿と固定費）：書いて読み戻すと同じ、シートや列が足りない、固定費のシートがない、画面での読み込みとダウンロード
- 表から行を作る・上書きと追加のまとめ方・固定費の重複の確認・固定費CSVの書き出しと読み込み
- 入力済みの表で直す・消す・足す（apply_month_edit）、日付に最初からその月の1日を入れる
- 画面（AppTest）：3通りのデータで例外が出ない、CSVのアップロード、ダウンロードで未ダウンロードの印が消える、
  固定費を入れた表をそのまま保存できる、保存前の下書きが別の画面から戻っても残り、保存すると消える、
  入力済みの表の下書きを「変更を保存」で保存できる
  （AppTest では st.data_editor のセルを編集できないので、表から行を作る処理は関数のテストで確かめ、
   画面のテストでは、直したあとの表を下書きとして session_state に入れて確かめる）
"""

import datetime
import io

import openpyxl
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from src import data_io as d
from src.constants import (
    COL_AMOUNT,
    COL_CATEGORY,
    COL_DATE,
    COL_KIND,
    COL_MEMO,
    DATA_CHOICES,
    DATA_STUDENT,
    DATA_USER,
    ROOT_DIR,
    SAMPLE_FILES,
)
from src.state import (
    DRAFT_EDIT,
    DRAFT_EXPENSE,
    KEY_DATA_CHOICE,
    KEY_DRAFTS,
    KEY_EDITOR_VERSION,
    KEY_FIXED_COSTS,
    KEY_FIXED_UNSAVED,
    KEY_INPUT_MONTH,
    KEY_UNSAVED,
    KEY_USER_KAKEIBO,
    WIDGET_DATA_CHOICE,
    draft_name,
)

MAIN_PATH = ROOT_DIR / "main.py"
INPUT_PAGE = "app_pages/kakeibo_input.py"

HEADER = "日付,区分,費目,金額,メモ\n"


def fixed_costs() -> pd.DataFrame:
    """テスト用の固定費。"""
    return pd.DataFrame({
        COL_KIND: ["支出", "支出", "収入"],
        COL_CATEGORY: ["住居", "交通・通信", "仕送り"],
        COL_AMOUNT: [48000, 3000, 60000],
        COL_MEMO: ["家賃", "スマホ", "実家から"],
    })


def kakeibo(rows: list[tuple]) -> pd.DataFrame:
    """(日付, 区分, 費目, 金額, メモ) のリストから家計簿を作る。"""
    return d.normalize_kakeibo(pd.DataFrame(rows, columns=[COL_DATE, COL_KIND, COL_CATEGORY, COL_AMOUNT, COL_MEMO]))


# ---------------------------------------------------------------------
# read_kakeibo_csv
# ---------------------------------------------------------------------

def test_read_utf8_bom_sample():
    """サンプルのCSV（UTF-8・BOM付き）をそのまま読める（読み飛ばしなし）。"""
    result = d.read_kakeibo_csv(SAMPLE_FILES[DATA_STUDENT])
    assert result.skipped == {}
    assert len(result.df) == len(pd.read_csv(SAMPLE_FILES[DATA_STUDENT], encoding="utf-8-sig"))
    assert result.df[COL_AMOUNT].dtype == "int64"
    assert pd.api.types.is_datetime64_any_dtype(result.df[COL_DATE])


def test_read_shift_jis():
    """Excelで保存した Shift_JIS（cp932）のCSVも読める。日付の "/" やカンマ付きの金額も読む。"""
    text = HEADER + "2026/10/01,支出,食料,\"1,200\",スーパー\n2026/10/25,収入,アルバイト,55000,\n"
    result = d.read_kakeibo_csv(text.encode("cp932"))
    assert result.skipped == {}
    assert result.df[COL_CATEGORY].tolist() == ["食料", "アルバイト"]
    assert result.df[COL_AMOUNT].tolist() == [1200, 55000]
    assert result.df[COL_DATE].dt.strftime("%Y-%m-%d").tolist() == ["2026-10-01", "2026-10-25"]


def test_read_missing_columns():
    """列が足りないときは、分かりやすいエラーにする。"""
    with pytest.raises(ValueError, match="日付・区分・費目・金額・メモの列が必要です"):
        d.read_kakeibo_csv("日付,費目,金額\n2026-10-01,食料,100\n".encode("utf-8"))


def test_read_without_memo_column():
    """メモの列はなくてもよい（空で作る）。"""
    result = d.read_kakeibo_csv("日付,区分,費目,金額\n2026-10-01,支出,食料,100\n".encode("utf-8"))
    assert result.df[COL_MEMO].tolist() == [""]


def test_read_skips_bad_rows_and_counts():
    """読めない値の行は除き、理由ごとの件数を返す。収入の費目は選択肢以外でも残す。"""
    text = HEADER + "\n".join([
        "2026-10-01,支出,食料,100,ok",
        "あいう,支出,食料,100,日付が読めない",
        "2026-10-02,支出,食料,abc,金額が読めない",
        "2026-10-03,支出,食料,0,金額が範囲外",
        "2026-10-04,支出,食料,20000000,金額が範囲外",
        "2026-10-05,入金,給与,100,区分が違う",
        "2026-10-06,支出,ごはん,100,10大費目にない",
        "2026-10-07,収入,ポイント,100,収入の費目は残す",
    ]) + "\n"
    result = d.read_kakeibo_csv(text.encode("utf-8-sig"))
    assert result.df[COL_MEMO].tolist() == ["ok", "収入の費目は残す"]
    assert result.skipped == {
        d.SKIP_DATE: 1,
        d.SKIP_AMOUNT: 1,
        d.SKIP_AMOUNT_RANGE: 2,
        d.SKIP_KIND: 1,
        d.SKIP_CATEGORY_CPI: 1,
    }


def test_read_empty_file():
    """空のファイルはエラーにする。"""
    with pytest.raises(ValueError, match="空のファイル"):
        d.read_kakeibo_csv(b"")


def test_csv_round_trip():
    """to_csv_bytes で書き出したCSVを読み込むと元に戻る。"""
    df = d.load_sample(DATA_STUDENT)
    result = d.read_kakeibo_csv(d.to_csv_bytes(df))
    pd.testing.assert_frame_equal(result.df, df, check_dtype=False)


# ---------------------------------------------------------------------
# 表から行を作る・まとめ方・固定費
# ---------------------------------------------------------------------

def test_input_month_options():
    """年月の選択肢は今月から新しい順に36か月分（2番目が先月）。"""
    options = d.input_month_options(pd.Timestamp("2026-01-15"))
    assert options[:3] == ["2026-01", "2025-12", "2025-11"]
    assert len(options) == 36


def test_rows_from_editor():
    """表から行を作る：日付が空ならその月の1日、金額が空・0の行は除く、費目が空の行は件数を返す。"""
    income = d.editor_table(fixed_costs(), "収入")
    expense = d.editor_table(fixed_costs(), "支出")
    assert income[COL_DATE].isna().all()   # 固定費の行は日付が空
    expense.loc[len(expense)] = [pd.NaT, "食料", 0, "0円は保存しない"]
    expense.loc[len(expense)] = [pd.NaT, "食料", pd.NA, "空も保存しない"]
    expense.loc[len(expense)] = [pd.NaT, None, 500, "費目が空"]
    rows, skipped = d.rows_from_editor(income, expense, "2026-10")
    assert len(rows) == 3
    assert (rows[COL_DATE] == pd.Timestamp("2026-10-01")).all()
    assert rows[COL_KIND].tolist().count("収入") == 1
    assert skipped == {d.SKIP_CATEGORY_EMPTY: 1}


def test_rows_from_editor_with_date():
    """日付を入れた行はその日付で保存し、その月の外の日付の行は除いて件数を返す。"""
    income = d.editor_table(None, "収入")
    expense = d.editor_table(None, "支出")
    expense.loc[len(expense)] = [pd.Timestamp("2026-10-15"), "食料", 800, "スーパー"]
    expense.loc[len(expense)] = [pd.Timestamp("2026-10-31"), "教養娯楽", 1500, "映画"]
    expense.loc[len(expense)] = [pd.Timestamp("2026-11-01"), "食料", 300, "次の月"]
    rows, skipped = d.rows_from_editor(income, expense, "2026-10")
    assert rows[COL_DATE].dt.strftime("%Y-%m-%d").tolist() == ["2026-10-15", "2026-10-31"]
    assert skipped == {d.SKIP_DATE_MONTH: 1}


def test_rows_from_empty_editor():
    """固定費が未登録でも空の表を作れ、何も入れなければ行は0件（エラーにしない）。"""
    income = d.editor_table(None, "収入")
    expense = d.editor_table(d.empty_fixed_costs(), "支出")
    rows, skipped = d.rows_from_editor(income, expense, "2026-10")
    assert rows.empty and skipped == {}


def test_merge_overwrite_and_append():
    """上書き：新しい行にある月の今までの行を消して置きかえる。追加：今までの行を残す。ほかの月はそのまま。"""
    existing = kakeibo([
        ("2026-09-01", "支出", "食料", 100, "9月"),
        ("2026-10-01", "支出", "食料", 200, "10月の前の入力"),
    ])
    new = kakeibo([("2026-10-01", "支出", "食料", 300, "10月の新しい入力")])
    over = d.merge_kakeibo(existing, new, d.MERGE_OVERWRITE)
    assert over[COL_MEMO].tolist() == ["9月", "10月の新しい入力"]
    append = d.merge_kakeibo(existing, new, d.MERGE_APPEND)
    assert append[COL_MEMO].tolist() == ["9月", "10月の前の入力", "10月の新しい入力"]
    assert d.merge_kakeibo(None, new, d.MERGE_OVERWRITE)[COL_MEMO].tolist() == ["10月の新しい入力"]


def test_add_fixed_costs_skips_same_rows():
    """固定費を足すとき、区分・費目・金額・メモが同じ行がその月にあれば足さない。"""
    existing = kakeibo([
        ("2026-10-01", "支出", "住居", 48000, "家賃"),         # 固定費と同じ
        ("2026-10-05", "支出", "交通・通信", 3500, "スマホ"),   # 金額が違うので別の行
    ])
    merged, added, dup = d.add_fixed_costs(existing, fixed_costs(), "2026-10")
    assert (added, dup) == (2, 1)
    assert len(merged) == 4
    # もう一度押しても、今度は全部同じ行なので足さない
    merged2, added2, dup2 = d.add_fixed_costs(merged, fixed_costs(), "2026-10")
    assert (added2, dup2) == (0, 3)
    assert len(merged2) == 4
    # 別の月には全部足す
    _, added3, _ = d.add_fixed_costs(merged, fixed_costs(), "2026-11")
    assert added3 == 3


def test_fixed_costs_csv_round_trip():
    """固定費CSVを書き出して読み込むと元に戻る（Shift_JIS でも読める）。"""
    fixed = fixed_costs()
    result = d.read_fixed_costs_csv(d.fixed_costs_to_csv_bytes(fixed))
    assert result.skipped == {}
    pd.testing.assert_frame_equal(result.df, fixed, check_dtype=False)
    sjis = d.fixed_costs_to_csv_bytes(fixed).decode("utf-8-sig").encode("cp932")
    pd.testing.assert_frame_equal(d.read_fixed_costs_csv(sjis).df, fixed, check_dtype=False)


def test_clean_fixed_costs():
    """固定費の表：金額が空の行は何も言わずに除き、収入の費目を選んだ支出の行は件数を返す。"""
    table = pd.DataFrame({
        COL_KIND: ["支出", "支出", "支出"],
        COL_CATEGORY: ["住居", "給与", "食料"],
        COL_AMOUNT: pd.array([48000, 100, None], dtype="Int64"),
        COL_MEMO: ["家賃", "まちがい", "空"],
    })
    fixed, skipped = d.clean_fixed_costs(table)
    assert fixed[COL_MEMO].tolist() == ["家賃"]
    assert skipped == {d.SKIP_CATEGORY_CPI: 1}


def test_editor_table_month_default_date():
    """年月を渡すと、日付に最初からその月の1日を入れる。固定費がなければ、日付だけ入れた空の行を1行作る。"""
    empty = d.editor_table(None, "支出", "2026-10")
    assert len(empty) == 1
    assert empty[COL_DATE].tolist() == [pd.Timestamp("2026-10-01")]
    assert empty[COL_AMOUNT].isna().all()
    with_fixed = d.editor_table(fixed_costs(), "支出", "2026-10")
    assert len(with_fixed) == 2
    assert (with_fixed[COL_DATE] == pd.Timestamp("2026-10-01")).all()
    # 日付だけ入れた空の行は、金額が空なので保存しない
    rows, skipped = d.rows_from_editor(d.editor_table(None, "収入", "2026-10"), empty, "2026-10")
    assert rows.empty and skipped == {}


def test_apply_month_edit_counts():
    """入力済みの表で直す・消す・足すと、その月だけを置きかえ、直した・消した・足した行と読み飛ばしを数える。"""
    existing = kakeibo([
        ("2026-09-30", "支出", "食料", 100, "9月はそのまま"),
        ("2026-10-01", "収入", "アルバイト", 50000, "バイト"),
        ("2026-10-05", "支出", "食料", 800, "スーパー"),
        ("2026-10-10", "支出", "教養娯楽", 1500, "映画"),
    ])
    table = d.edit_table(existing, "2026-10")
    assert table[d.EDIT_ID].tolist() == [0, 1, 2]
    table.loc[1, COL_AMOUNT] = 900                      # 直す
    table = table.drop(index=2)                         # 消す（映画）
    added = pd.DataFrame({
        COL_DATE: [pd.Timestamp("2026-10-20"), pd.NaT, pd.Timestamp("2026-10-21"), pd.NaT],
        COL_KIND: ["支出", "支出", "支出", "支出"],
        COL_CATEGORY: ["交通・通信", None, "給与", "食料"],
        COL_AMOUNT: pd.array([3000, pd.NA, 100, pd.NA], dtype="Int64"),
        COL_MEMO: ["スマホ", "", "支出なのに収入の費目", "金額が空"],
        d.EDIT_ID: pd.array([pd.NA] * 4, dtype="Int64"),
    })
    table = pd.concat([table, added], ignore_index=True)
    result = d.apply_month_edit(existing, table, "2026-10")
    assert (result.changed, result.deleted, result.added) == (1, 1, 1)
    # 何も入れていない行は数えず、使えない行は理由ごとに数える
    assert result.skipped == {d.SKIP_CATEGORY_CPI: 1, d.SKIP_AMOUNT_EMPTY: 1}
    assert result.df[COL_MEMO].tolist() == ["9月はそのまま", "バイト", "スーパー", "スマホ"]
    assert result.df[COL_AMOUNT].tolist() == [100, 50000, 900, 3000]


def test_apply_month_edit_no_change_and_empty_date():
    """何も直さなければ全部0。日付を空にした行はその月の1日、全部消すとその月の行がなくなる。"""
    existing = kakeibo([("2026-10-05", "支出", "食料", 800, "スーパー"), ("2026-11-01", "支出", "食料", 1, "11月")])
    table = d.edit_table(existing, "2026-10")
    result = d.apply_month_edit(existing, table, "2026-10")
    assert (result.changed, result.deleted, result.added, result.skipped) == (0, 0, 0, {})

    table.loc[0, COL_DATE] = pd.NaT
    moved = d.apply_month_edit(existing, table, "2026-10")
    assert moved.changed == 1
    assert moved.df[COL_DATE].dt.strftime("%Y-%m-%d").tolist() == ["2026-10-01", "2026-11-01"]

    removed = d.apply_month_edit(existing, table.iloc[0:0], "2026-10")
    assert removed.deleted == 1
    assert removed.df[COL_MEMO].tolist() == ["11月"]


# ---------------------------------------------------------------------
# 画面（AppTest）
# ---------------------------------------------------------------------

def open_input_page(data_choice: str = DATA_STUDENT, setup=None) -> AppTest:
    """main.py を動かしてデータを選び、家計簿の入力の画面を開いた AppTest を返す。

    Args:
        data_choice: サイドバーで選ぶデータ
        setup: 画面を開く前に session_state を準備する関数（at を受け取る）
    """
    at = AppTest.from_file(str(MAIN_PATH), default_timeout=60)
    at.run()
    at.selectbox(key=WIDGET_DATA_CHOICE).select(data_choice).run()
    if setup:
        setup(at)
    at.switch_page(INPUT_PAGE).run()
    return at


def upload_key(at: AppTest) -> str:
    """家計簿のファイルの選択欄の key（読み込むたびに番号が変わる）。"""
    return f"upload_kakeibo_{at.session_state[KEY_EDITOR_VERSION]}"


@pytest.mark.parametrize("data_choice", DATA_CHOICES)
def test_page_runs(data_choice):
    """3通りのデータで例外が出ない。サンプルのときは「自分のデータに入る」と表示する。"""
    at = open_input_page(data_choice)
    assert not at.exception
    assert at.title[0].value == "家計簿の入力"
    has_note = any("サンプルは変わりません" in i.value for i in at.info)
    assert has_note == (data_choice != DATA_USER)
    # 自分のデータがないので、家計簿のダウンロードは押せない
    assert at.download_button(key="download_kakeibo").disabled


def test_upload_csv_switches_to_user_data():
    """CSVをアップロードして「読み込む」を押すと自分のデータに入り、使うデータも自分のデータになる。"""
    at = open_input_page(DATA_STUDENT)
    csv = SAMPLE_FILES[DATA_STUDENT].read_bytes()
    at.file_uploader(key=upload_key(at)).upload("kakeibo.csv", csv, "text/csv").run()
    assert not at.exception
    # ボタンを押すまでは読み込まない
    assert at.session_state[KEY_USER_KAKEIBO] is None
    at.button(key="load_kakeibo").click().run()
    assert not at.exception
    assert len(at.session_state[KEY_USER_KAKEIBO]) == len(d.load_sample(DATA_STUDENT))
    assert at.session_state[KEY_DATA_CHOICE] == DATA_USER
    assert at.selectbox(key=WIDGET_DATA_CHOICE).value == DATA_USER   # サイドバーにも反映
    assert at.session_state[KEY_UNSAVED] is False   # 手元のファイルと同じなので未ダウンロードの印は付けない
    assert "読み込みました" in at.success[0].value
    # 読み込んだあとはファイルの選択欄が空に戻り、ダウンロードできるようになる
    assert at.file_uploader(key=upload_key(at)).value is None
    assert not at.download_button(key="download_kakeibo").disabled


def test_upload_overlapping_months_asks_overwrite_or_append():
    """読み込む月が自分のデータにもうあるときは、上書きか追加かを選んでから読み込む。"""
    existing = kakeibo([
        ("2026-09-01", "支出", "食料", 100, "前の9月"),
        ("2026-08-01", "支出", "食料", 100, "8月"),
    ])

    def setup(at):
        at.session_state[KEY_USER_KAKEIBO] = existing

    at = open_input_page(DATA_USER, setup)
    csv = (HEADER + "2026-09-10,支出,食料,500,新しい9月\nxx,支出,食料,1,読めない\n").encode("utf-8-sig")
    at.file_uploader(key=upload_key(at)).upload("k.csv", csv, "text/csv").run()
    assert not at.exception
    assert any("1行を読み飛ばしました" in w.value for w in at.warning)
    assert any("もうある月が1か月" in w.value for w in at.warning)
    at.radio(key="upload_mode").set_value(d.MERGE_OVERWRITE).run()
    at.button(key="load_kakeibo").click().run()
    assert not at.exception
    assert sorted(at.session_state[KEY_USER_KAKEIBO][COL_MEMO]) == ["8月", "新しい9月"]
    assert at.session_state[KEY_UNSAVED] is True


def test_upload_bad_csv_shows_error():
    """列が足りないCSVは st.error で知らせる（例外にしない）。"""
    at = open_input_page(DATA_USER)
    at.file_uploader(key=upload_key(at)).upload("bad.csv", "日付,金額\n2026-10-01,100\n".encode(), "text/csv").run()
    assert not at.exception
    assert "日付・区分・費目・金額・メモの列が必要です" in at.error[0].value


def test_download_clears_unsaved_flag():
    """家計簿のダウンロードボタンを押すと、未ダウンロードの印が消える。"""
    def setup(at):
        at.session_state[KEY_USER_KAKEIBO] = d.load_sample(DATA_STUDENT)
        at.session_state[KEY_UNSAVED] = True

    at = open_input_page(DATA_USER, setup)
    assert any("まだダウンロードしていない入力" in w.value for w in at.sidebar.warning)
    at.download_button(key="download_kakeibo").click().run()
    assert not at.exception
    assert at.session_state[KEY_UNSAVED] is False
    assert not any("まだダウンロードしていない入力" in w.value for w in at.sidebar.warning)


def test_fixed_costs_prefill_and_save():
    """固定費を登録していれば、まだ入力していない月の表に最初から入り、そのまま保存できる。"""
    def setup(at):
        at.session_state[KEY_FIXED_COSTS] = fixed_costs()
        at.session_state[KEY_INPUT_MONTH] = "2026-10" if "2026-10" in d.input_month_options() else None

    at = open_input_page(DATA_STUDENT, setup)
    month = at.session_state[KEY_INPUT_MONTH]
    assert len(at.data_editor) >= 2
    at.button(key="input_save_month").click().run()
    assert not at.exception
    saved = at.session_state[KEY_USER_KAKEIBO]
    assert len(saved) == 3
    assert (saved[COL_DATE] == pd.Timestamp(f"{month}-01")).all()
    assert at.session_state[KEY_DATA_CHOICE] == DATA_USER
    assert at.session_state[KEY_UNSAVED] is True
    assert "3件を「自分のデータ」に保存しました" in at.success[0].value
    # 同じ月にはもうデータがあるので、上書き・追加を選ぶ欄と「固定費を反映」ボタンが出る
    assert at.radio(key="input_save_mode").value == d.MERGE_APPEND
    at.button(key="input_apply_fixed").click().run()
    assert not at.exception
    assert len(at.session_state[KEY_USER_KAKEIBO]) == 3   # 同じ行があるので足さない
    assert any("足す固定費はありません" in i.value for i in at.info)


def test_fixed_costs_upload_and_download_flag():
    """固定費のCSVを読み込めて、固定費のダウンロードで固定費の未ダウンロードの印が消える。"""
    at = open_input_page(DATA_USER)
    key = f"upload_fixed_{at.session_state[KEY_EDITOR_VERSION]}"
    at.file_uploader(key=key).upload("fixed.csv", d.fixed_costs_to_csv_bytes(fixed_costs()), "text/csv").run()
    at.button(key="load_fixed").click().run()
    assert not at.exception
    assert len(at.session_state[KEY_FIXED_COSTS]) == 3
    assert at.session_state[KEY_FIXED_UNSAVED] is False

    at.session_state[KEY_FIXED_UNSAVED] = True   # 固定費を変えたことにする
    at.run()
    assert any("まだダウンロードしていない入力" in w.value for w in at.sidebar.warning)
    at.download_button(key="download_fixed").click().run()
    assert at.session_state[KEY_FIXED_UNSAVED] is False


def last_month() -> str:
    """入力画面の年月の初期値（先月）。"""
    return d.input_month_options()[1]


def editor_amounts(at: AppTest) -> list[list]:
    """画面の入力の表（st.data_editor）ごとの金額の一覧。"""
    return [ed.value[COL_AMOUNT].dropna().astype(int).tolist() for ed in at.data_editor]


def test_draft_survives_page_switch_and_is_saved():
    """保存前の入力（下書き）は、別の画面へ行って戻っても表に残り、保存すると自分のデータに入って下書きは消える。"""
    month = last_month()
    draft = d.editor_table(None, "支出", month)
    draft.loc[0, [COL_CATEGORY, COL_AMOUNT, COL_MEMO]] = ["食料", 1200, "下書き"]
    name = draft_name(DRAFT_EXPENSE, month)

    def setup(at):
        # 支出の表に入力して、まだ保存していない状態にする
        at.session_state[KEY_DRAFTS] = {name: draft}

    at = open_input_page(DATA_USER, setup)
    assert not at.exception
    assert any("まだ保存していない入力があります" in w.value for w in at.warning)
    assert [1200] in editor_amounts(at)

    # 別の画面へ行って戻っても残る
    at.switch_page("app_pages/home.py").run()
    at.switch_page(INPUT_PAGE).run()
    assert not at.exception
    assert [1200] in editor_amounts(at)
    assert any("まだ保存していない入力があります" in w.value for w in at.warning)

    # 保存すると自分のデータに入り、下書きは消える
    at.button(key="input_save_month").click().run()
    assert not at.exception
    saved = at.session_state[KEY_USER_KAKEIBO]
    assert saved[COL_MEMO].tolist() == ["下書き"]
    assert saved[COL_DATE].tolist() == [pd.Timestamp(f"{month}-01")]
    assert name not in at.session_state[KEY_DRAFTS]
    assert not any("まだ保存していない入力があります" in w.value for w in at.warning)


def test_edit_existing_rows_and_save():
    """入力済みの表を直した内容（下書き）を「変更を保存」で保存すると、その月だけが置きかわり、数をお知らせに出す。"""
    month = last_month()
    existing = kakeibo([
        (f"{month}-03", "支出", "食料", 800, "スーパー"),
        (f"{month}-10", "支出", "教養娯楽", 1500, "映画"),
    ])
    edited = d.edit_table(existing, month)
    edited.loc[0, COL_AMOUNT] = 950          # 直す
    edited = edited.drop(index=1)            # 消す

    def setup(at):
        at.session_state[KEY_USER_KAKEIBO] = existing
        at.session_state[KEY_DRAFTS] = {draft_name(DRAFT_EDIT, month): edited}

    at = open_input_page(DATA_USER, setup)
    assert not at.exception
    assert any("入力済みの内容" in m.value for m in at.markdown)
    assert any("「変更を保存」を押して" in w.value for w in at.warning)
    at.button(key="input_save_edit").click().run()
    assert not at.exception
    saved = at.session_state[KEY_USER_KAKEIBO]
    assert saved[COL_AMOUNT].tolist() == [950]
    assert at.session_state[KEY_UNSAVED] is True
    assert at.session_state[KEY_DATA_CHOICE] == DATA_USER
    assert "直した行：1、消した行：1、足した行：0" in at.success[0].value


def test_edit_existing_without_change():
    """入力済みの表を何も直さずに「変更を保存」を押すと、「変更はありません」と出して何も変えない。"""
    month = last_month()
    existing = kakeibo([(f"{month}-03", "支出", "食料", 800, "スーパー")])

    def setup(at):
        at.session_state[KEY_USER_KAKEIBO] = existing
        at.session_state[KEY_UNSAVED] = False

    at = open_input_page(DATA_USER, setup)
    at.button(key="input_save_edit").click().run()
    assert not at.exception
    assert any("変更はありません" in i.value for i in at.info)
    assert at.session_state[KEY_UNSAVED] is False


def test_append_rows_drops_blank_rows():
    """表に行を足すとき、何も入れていない行（日付だけの最初の行など）は除く。"""
    table = d.editor_table(None, "支出", "2026-10")            # 日付だけの空の行
    row = pd.DataFrame({COL_DATE: [pd.Timestamp("2026-10-05")], COL_CATEGORY: ["食料"],
                        COL_AMOUNT: [800], COL_MEMO: [""]})
    out = d.append_rows(table, row)
    assert out[COL_AMOUNT].tolist() == [800]
    out2 = d.append_rows(out, row.assign(**{COL_AMOUNT: 300}))
    assert out2[COL_AMOUNT].tolist() == [800, 300]


def test_entry_fields_add_rows_and_save():
    """入力欄（クリックで入れられる欄）で1行ずつ足すと表の下書きに入り、「この月の分を保存」で保存できる。"""
    month = last_month()
    at = open_input_page(DATA_USER)

    # 費目を選ばずに足そうとすると注意を出す
    at.number_input(key="entry_amount_0").set_value(1200).run()
    at.button(key="input_add_row").click().run()
    assert not at.exception
    assert any("費目を選んでください" in w.value for w in at.warning)

    # 支出：食料 1,200円
    at.selectbox(key="entry_category_支出_0").select("食料").run()
    at.button(key="input_add_row").click().run()
    assert not at.exception
    assert [1200] in editor_amounts(at)
    assert any("まだ保存していない入力があります" in w.value for w in at.warning)
    # 足したあとは費目・金額・メモの欄が空に戻る（番号が変わる）
    assert at.number_input(key="entry_amount_1").value is None

    # 収入：アルバイト 50,000円（10日）
    at.radio(key="entry_kind").set_value("収入").run()
    at.date_input(key=f"entry_date_{month}").set_value(pd.Timestamp(f"{month}-10").date()).run()
    at.selectbox(key="entry_category_収入_1").select("アルバイト").run()
    at.number_input(key="entry_amount_1").set_value(50000).run()
    at.text_input(key="entry_memo_1").input("バイト代").run()
    at.button(key="input_add_row").click().run()
    assert not at.exception
    assert [50000] in editor_amounts(at) and [1200] in editor_amounts(at)

    at.button(key="input_save_month").click().run()
    assert not at.exception
    saved = at.session_state[KEY_USER_KAKEIBO]
    assert sorted(saved[COL_AMOUNT].tolist()) == [1200, 50000]
    income = saved[saved[COL_KIND] == "収入"].iloc[0]
    assert income[COL_DATE] == pd.Timestamp(f"{month}-10")
    assert income[COL_MEMO] == "バイト代"


def test_fixed_entry_fields_add_row():
    """固定費のタブでも、入力欄で1行足して「固定費を保存」で保存できる。"""
    at = open_input_page(DATA_USER)
    at.selectbox(key="entry_fixed_category_支出_0").select("住居").run()
    at.number_input(key="entry_fixed_amount_0").set_value(48000).run()
    at.button(key="input_add_fixed_row").click().run()
    assert not at.exception
    at.button(key="input_save_fixed").click().run()
    assert not at.exception
    fixed = at.session_state[KEY_FIXED_COSTS]
    assert fixed[COL_CATEGORY].tolist() == ["住居"]
    assert fixed[COL_AMOUNT].tolist() == [48000]


# ---------------------------------------------------------------------
# Excel（家計簿と固定費を1つのファイルにする）
# ---------------------------------------------------------------------

def excel_bytes(sheets: dict[str, pd.DataFrame]) -> bytes:
    """テスト用：{シート名: 表} から .xlsx のバイト列を作る（Excelで直したファイルの代わり）。"""
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        for name, table in sheets.items():
            table.to_excel(writer, sheet_name=name, index=False)
    return buffer.getvalue()


def test_excel_round_trip():
    """家計簿と固定費をExcelに書いて読み戻すと、同じ内容になる。日付はExcelの日付、金額は数値で書く。"""
    df = d.load_sample(DATA_STUDENT)
    data = d.to_excel_bytes(df, fixed_costs())
    result = d.read_excel(data)
    assert result.kakeibo.skipped == {} and result.fixed.skipped == {}
    pd.testing.assert_frame_equal(result.kakeibo.df, df, check_dtype=False)
    pd.testing.assert_frame_equal(result.fixed.df, fixed_costs(), check_dtype=False)

    # 書いたファイルの中身：シート名、見出しの行の固定、日付と金額の型
    book = openpyxl.load_workbook(io.BytesIO(data))
    assert book.sheetnames == [d.SHEET_KAKEIBO, d.SHEET_FIXED]
    sheet = book[d.SHEET_KAKEIBO]
    assert sheet.freeze_panes == "A2"
    assert [c.value for c in sheet[1]] == [COL_DATE, COL_KIND, COL_CATEGORY, COL_AMOUNT, COL_MEMO]
    assert isinstance(sheet["A2"].value, datetime.datetime)
    assert isinstance(sheet["D2"].value, int)


def test_excel_empty_data():
    """家計簿も固定費もないときは、見出しだけのシートのファイルになり、読み戻すと0件。"""
    result = d.read_excel(d.to_excel_bytes(None, None))
    assert result.kakeibo.df.empty
    assert result.fixed is not None and result.fixed.df.empty


def test_excel_edited_rows_are_checked_like_csv():
    """Excelで直した行も、CSVと同じ確かめ方で読み飛ばし、理由ごとの件数を返す。"""
    kakeibo_sheet = pd.DataFrame({
        COL_DATE: [pd.Timestamp("2026-10-01"), "2026/10/02", "あいう"],
        COL_KIND: ["支出", "収入", "支出"],
        COL_CATEGORY: ["食料", "アルバイト", "食料"],
        COL_AMOUNT: [1200, "55,000", 300],
        COL_MEMO: ["", "", "日付が読めない"],
    })
    fixed_sheet = pd.DataFrame({COL_KIND: ["支出", "支出"], COL_CATEGORY: ["住居", "ごはん"],
                                COL_AMOUNT: [48000, 100], COL_MEMO: ["家賃", "10大費目にない"]})
    result = d.read_excel(excel_bytes({d.SHEET_KAKEIBO: kakeibo_sheet, d.SHEET_FIXED: fixed_sheet}))
    assert result.kakeibo.df[COL_AMOUNT].tolist() == [1200, 55000]
    assert result.kakeibo.skipped == {d.SKIP_DATE: 1}
    assert result.fixed.df[COL_CATEGORY].tolist() == ["住居"]
    assert result.fixed.skipped == {d.SKIP_CATEGORY_CPI: 1}


def test_excel_without_fixed_sheet():
    """「固定費」のシートがなくても、家計簿だけ読める（固定費は None）。"""
    sheet = pd.DataFrame({COL_DATE: ["2026-10-01"], COL_KIND: ["支出"], COL_CATEGORY: ["食料"],
                          COL_AMOUNT: [500], COL_MEMO: [""]})
    result = d.read_excel(excel_bytes({d.SHEET_KAKEIBO: sheet}))
    assert len(result.kakeibo.df) == 1
    assert result.fixed is None


def test_excel_missing_sheet_or_columns():
    """「家計簿」のシートがない・列が足りない・Excelでないときは、分かりやすいエラーにする。"""
    with pytest.raises(ValueError, match="「家計簿」のシートがありません"):
        d.read_excel(excel_bytes({"Sheet1": pd.DataFrame({"a": [1]})}))
    with pytest.raises(ValueError, match="「家計簿」のシート：日付・区分・費目・金額・メモの列が必要です（足りない列：区分）"):
        d.read_excel(excel_bytes({d.SHEET_KAKEIBO: pd.DataFrame({COL_DATE: ["2026-10-01"], COL_CATEGORY: ["食料"],
                                                                 COL_AMOUNT: [1]})}))
    good = pd.DataFrame({COL_DATE: ["2026-10-01"], COL_KIND: ["支出"], COL_CATEGORY: ["食料"], COL_AMOUNT: [1]})
    with pytest.raises(ValueError, match="「固定費」のシート：区分・費目・金額・メモの列が必要です（足りない列：金額）"):
        d.read_excel(excel_bytes({d.SHEET_KAKEIBO: good,
                                  d.SHEET_FIXED: pd.DataFrame({COL_KIND: ["支出"], COL_CATEGORY: ["住居"]})}))
    with pytest.raises(ValueError, match="Excelファイルを読み取れませんでした"):
        d.read_excel("日付,区分\n".encode("utf-8"))


def test_upload_excel_loads_kakeibo_and_fixed():
    """Excelをアップロードすると家計簿◯件・固定費◯件を読み込めると出し、「読み込む」で両方が入る。"""
    data = d.to_excel_bytes(d.load_sample(DATA_STUDENT), fixed_costs())
    at = open_input_page(DATA_STUDENT)
    at.file_uploader(key=upload_key(at)).upload("kakeibo.xlsx", data,
                                                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet").run()
    assert not at.exception
    n = len(d.load_sample(DATA_STUDENT))
    assert f"家計簿 {n}件" in at.success[0].value and "固定費 3件" in at.success[0].value
    assert at.session_state[KEY_USER_KAKEIBO] is None   # ボタンを押すまでは読み込まない
    at.button(key="load_kakeibo").click().run()
    assert not at.exception
    assert len(at.session_state[KEY_USER_KAKEIBO]) == n
    assert len(at.session_state[KEY_FIXED_COSTS]) == 3
    assert at.session_state[KEY_DATA_CHOICE] == DATA_USER
    # 手元のファイルと同じ内容なので、未ダウンロードの印は付けない
    assert at.session_state[KEY_UNSAVED] is False and at.session_state[KEY_FIXED_UNSAVED] is False


def test_upload_excel_with_empty_fixed_keeps_fixed():
    """Excelの固定費のシートが空なら、今の固定費はそのまま（家計簿だけ読み込む）。"""
    def setup(at):
        at.session_state[KEY_FIXED_COSTS] = fixed_costs()

    at = open_input_page(DATA_USER, setup)
    data = d.to_excel_bytes(kakeibo([("2026-10-01", "支出", "食料", 500, "")]), None)
    at.file_uploader(key=upload_key(at)).upload("k.xlsx", data, "application/octet-stream").run()
    assert "固定費 0件（今の固定費はそのまま）" in at.success[0].value
    at.button(key="load_kakeibo").click().run()
    assert not at.exception
    assert len(at.session_state[KEY_USER_KAKEIBO]) == 1
    assert len(at.session_state[KEY_FIXED_COSTS]) == 3


def test_excel_download_clears_both_flags():
    """「家計簿と固定費をExcelでダウンロード」を押すと、家計簿と固定費の両方の未ダウンロードの印が消える。"""
    def setup(at):
        at.session_state[KEY_USER_KAKEIBO] = d.load_sample(DATA_STUDENT)
        at.session_state[KEY_FIXED_COSTS] = fixed_costs()
        at.session_state[KEY_UNSAVED] = True
        at.session_state[KEY_FIXED_UNSAVED] = True

    at = open_input_page(DATA_USER, setup)
    assert any("Excel（またはCSV）でダウンロード" in w.value for w in at.sidebar.warning)
    at.download_button(key="download_excel").click().run()
    assert not at.exception
    assert at.session_state[KEY_UNSAVED] is False and at.session_state[KEY_FIXED_UNSAVED] is False
    assert not any("まだダウンロードしていない入力" in w.value for w in at.sidebar.warning)


# ---------------------------------------------------------------------
# ホーム：一番伝えたい数字（その月の収支）を大きな字で出す
# ---------------------------------------------------------------------

def open_home(rows):
    """自分のデータに rows の家計簿を入れて、ホームを開く。"""
    def setup(at):
        at.session_state[KEY_USER_KAKEIBO] = kakeibo(rows)

    at = open_input_page(DATA_USER, setup)
    at.switch_page("app_pages/home.py").run()
    assert not at.exception
    return at


def test_home_headline_surplus_and_deficit():
    """ホームのタイトルのすぐ下に、黒字は緑・赤字は赤の大きな字で「◯月は ◯◯円の黒字／赤字」と出し、使い方も出す。"""
    at = open_home([("2026-10-01", "収入", "アルバイト", 80000, ""), ("2026-10-05", "支出", "食料", 30000, "")])
    assert at.header[0].value == "10月は :green[50,000円の黒字]"
    assert any("サイドバーで使うデータと対象の月を選ぶ" in m.value for m in at.markdown)
    assert len(at.metric) == 3   # 収入・支出・収支のカードは残す

    at = open_home([("2026-10-01", "収入", "アルバイト", 20000, ""), ("2026-10-05", "支出", "食料", 30000, "")])
    assert at.header[0].value == "10月は :red[10,000円の赤字]"


def test_input_page_shows_usage():
    """家計簿の入力の画面の上に、ボタンの名前に合わせた使い方が出る。"""
    at = open_input_page(DATA_USER)
    usage = " ".join(m.value for m in at.markdown)
    assert "「この月の分を保存」" in usage and "「ファイルで保存・読み込み」" in usage
