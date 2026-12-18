"""家計簿の読み込みとCSVの変換（担当：メンバーA）。

家計簿は「日付・区分・費目・金額・メモ」の列のDataFrameで扱う。
- 日付：日付型（datetime64）
- 区分：「収入」か「支出」
- 金額：整数（円）。支出もプラスの値
- メモ：文字列（空でもよい）

データはサーバーには保存しない。利用者の家計簿は st.session_state に置き、
ダウンロード（利用者のPCに保存）して、次回はアップロードで読み込む。
- Excel（.xlsx）：家計簿と固定費を1つのファイルにする。to_excel_bytes()・read_excel()
  （シート「家計簿」：日付・区分・費目・金額・メモ、シート「固定費」：区分・費目・金額・メモ）
- CSV：家計簿は to_csv_bytes()・read_kakeibo_csv()、固定費は別のCSV（区分・費目・金額・メモ）で
  fixed_costs_to_csv_bytes()・read_fixed_costs_csv()
読み込んだ行の確かめ方（列が足りない・読めない値の行の読み飛ばし）は、CSVとExcelで同じ関数
（_kakeibo_from_table・_fixed_from_table）を使う。

このファイルの関数は計算だけで、st. は使わない（例外：サンプルを読む load_sample の @st.cache_data）。
入力画面（app_pages/kakeibo_input.py）は、ここの関数で行を作り・まとめてから src/state.py に入れる。
"""

import io
from pathlib import Path
from typing import NamedTuple

import pandas as pd
import streamlit as st

from src.constants import (
    AMOUNT_MAX,
    AMOUNT_MIN,
    COL_AMOUNT,
    COL_CATEGORY,
    COL_DATE,
    COL_KIND,
    COL_MEMO,
    CPI_CATEGORIES,
    CSV_ENCODING,
    FIXED_COST_COLUMNS,
    INPUT_MONTHS_BACK,
    KAKEIBO_COLUMNS,
    KIND_EXPENSE,
    KIND_INCOME,
    KINDS,
    SAMPLE_FILES,
)

# ---- 同じ月のデータがもうあるときのまとめ方 ----
MERGE_OVERWRITE = "上書き"   # その月の今までの行を消して、新しい行に置きかえる
MERGE_APPEND = "追加"        # 今までの行を残して、新しい行を足す
MERGE_MODES = [MERGE_OVERWRITE, MERGE_APPEND]

# ---- 入力の表（st.data_editor）の列：区分は表ごとに決まるので持たない ----
# 固定費から最初に入れる列（固定費には日付がないので、表では日付を空にしておく）
EDITOR_COLUMNS = [COL_CATEGORY, COL_AMOUNT, COL_MEMO]

# ---- 読み飛ばした行の理由（read_kakeibo_csv などの戻り値の skipped のキー） ----
SKIP_DATE = "日付が読めない"
SKIP_AMOUNT = "金額が読めない"
SKIP_AMOUNT_RANGE = f"金額が範囲外（{AMOUNT_MIN:,}円〜{AMOUNT_MAX:,}円）"
SKIP_KIND = "区分が「収入」「支出」以外"
SKIP_CATEGORY_EMPTY = "費目が空"
SKIP_CATEGORY_CPI = "支出の費目が10大費目にない"
SKIP_DATE_MONTH = "日付が入力する年月の外"

# ---- Excel（家計簿と固定費を1つのファイルにする）のシートの名前 ----
SHEET_KAKEIBO = "家計簿"
SHEET_FIXED = "固定費"
SKIP_AMOUNT_EMPTY = "金額が空"

# ---- 入力済みの表（st.data_editor で直す・消す・足す）の、元の行を見分ける列（画面には出さない） ----
EDIT_ID = "_元の行"


class ReadResult(NamedTuple):
    """CSVやExcelのシートを読み込んだ結果（read_kakeibo_csv・read_fixed_costs_csv などの戻り値）。"""

    df: pd.DataFrame          # 読み込めた行（形をそろえたもの）
    skipped: dict[str, int]   # 読み飛ばした行の {理由: 件数}（なければ空）


class ExcelResult(NamedTuple):
    """Excel（家計簿と固定費）を読み込んだ結果（read_excel の戻り値）。"""

    kakeibo: ReadResult        # シート「家計簿」
    fixed: ReadResult | None   # シート「固定費」（シートがなければ None）


def normalize_kakeibo(df: pd.DataFrame) -> pd.DataFrame:
    """家計簿のDataFrameを決まった形にそろえて返す（共通の関数）。

    - 列の確認：「日付・区分・費目・金額・メモ」がそろっているか（メモはなければ空で作る）
    - 型の変換：日付 → 日付型、金額 → 整数、メモ → 文字列
    - 日付順に並べ替え、行番号を振り直す

    Args:
        df: 家計簿のDataFrame

    Returns:
        形をそろえた新しいDataFrame（元の df は変更しない）

    Raises:
        ValueError: 必要な列が足りないとき
    """
    df = df.copy()
    if COL_MEMO not in df.columns:
        df[COL_MEMO] = ""
    missing = [c for c in KAKEIBO_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"家計簿に必要な列がありません：{'、'.join(missing)}")

    df = df[KAKEIBO_COLUMNS]
    df[COL_DATE] = pd.to_datetime(df[COL_DATE])
    # 金額は円単位の整数にそろえる（"1,200" のようなカンマ付きの文字列にも対応）
    df[COL_AMOUNT] = (
        pd.to_numeric(df[COL_AMOUNT].astype(str).str.replace(",", ""), errors="raise")
        .round()
        .astype("int64")
    )
    df[COL_MEMO] = df[COL_MEMO].fillna("").astype(str)
    # 同じ日付の中では元の順番を保つ（stable）
    df = df.sort_values(COL_DATE, kind="stable").reset_index(drop=True)
    return df


@st.cache_data
def load_sample(name: str) -> pd.DataFrame:
    """サンプル（架空）の家計簿CSVを読み込んで返す。

    Args:
        name: サンプルの名前（src.constants.DATA_STUDENT か DATA_WORKER）

    Returns:
        normalize_kakeibo() で形をそろえたDataFrame
    """
    path = SAMPLE_FILES[name]
    df = pd.read_csv(path, encoding=CSV_ENCODING)
    return normalize_kakeibo(df)


def to_csv_bytes(df: pd.DataFrame) -> bytes:
    """家計簿をダウンロード用のCSVのバイト列にして返す。

    文字コードは UTF-8（BOM付き）。Excelで開いても文字化けしない。
    日付は "YYYY-MM-DD" の文字列で書き出す。

    Args:
        df: 家計簿のDataFrame

    Returns:
        CSVのバイト列（st.download_button の data にそのまま渡せる）
    """
    out = normalize_kakeibo(df)
    out[COL_DATE] = out[COL_DATE].dt.strftime("%Y-%m-%d")
    return out.to_csv(index=False).encode(CSV_ENCODING)


def empty_kakeibo() -> pd.DataFrame:
    """行のない家計簿のDataFrameを返す（列と型だけそろえたもの）。"""
    return normalize_kakeibo(pd.DataFrame(columns=KAKEIBO_COLUMNS))


def months_in(df: pd.DataFrame | None) -> list[str]:
    """家計簿にある月の一覧を "YYYY-MM" の文字列で、古い順に返す（データがなければ空）。"""
    if df is None or df.empty:
        return []
    return sorted(df[COL_DATE].dt.strftime("%Y-%m").unique().tolist())


def month_rows(df: pd.DataFrame | None, month: str) -> pd.DataFrame:
    """家計簿から、ある月（"YYYY-MM"）の行だけを返す（データがなければ行のない家計簿）。"""
    if df is None or df.empty:
        return empty_kakeibo()
    return df[df[COL_DATE].dt.strftime("%Y-%m") == month].reset_index(drop=True)


def input_month_options(today: pd.Timestamp | None = None, months_back: int = INPUT_MONTHS_BACK) -> list[str]:
    """入力画面で選べる年月を、今月から新しい順に "YYYY-MM" で返す。

    Args:
        today: 今日の日付（省略すると今日。テストで日付を決めるときに渡す）
        months_back: 何か月分出すか
    Returns:
        例：["2026-11", "2026-10", ...]（2番目が先月。画面の初期値に使う）
    """
    this_month = (today or pd.Timestamp.today()).to_period("M")
    return [str(this_month - i) for i in range(months_back)]


# ---------------------------------------------------------------------
# 行の確認（CSVの読み込み・入力の表・固定費で共通）
# ---------------------------------------------------------------------

def _to_number(series: pd.Series) -> pd.Series:
    """金額の列を数値にする（"1,200" や "1200円" も読む。読めない値は NaN）。"""
    if pd.api.types.is_numeric_dtype(series):
        return pd.to_numeric(series, errors="coerce").astype(float)
    text = series.fillna("").astype(str).str.replace(",", "").str.replace("円", "").str.strip()
    return pd.to_numeric(text, errors="coerce")


def _text(series: pd.Series) -> pd.Series:
    """文字の列を、前後の空白を除いた文字列にする（空の値は ""）。"""
    return series.astype(object).where(series.notna(), "").astype(str).str.strip()


class _Checked(NamedTuple):
    """_check_rows の結果：行ごとの使えない理由と、型をそろえた列（どれも df と同じ行番号）。"""

    reason: pd.Series     # 使えない理由（空文字なら使える行）
    kind: pd.Series
    category: pd.Series
    amount: pd.Series     # 数値（読めない値は NaN）
    memo: pd.Series
    date: pd.Series | None


def _check_rows(df: pd.DataFrame, with_date: bool) -> _Checked:
    """行を1つずつ確かめ、行ごとの使えない理由と、型をそろえた列を返す（_clean_rows の中身）。

    理由（最初に当てはまったもの1つ）：日付が読めない（with_date のときだけ）、金額が読めない、
    金額が範囲外、区分が「収入」「支出」以外、費目が空、支出の費目が10大費目にない

    Args:
        df: 区分・費目・金額（・メモ・日付）の列があるDataFrame（行番号は 0 からの連番にしておく）
        with_date: True なら日付の列も確かめる（家計簿）。False なら日付なし（固定費）
    """
    memo = _text(df[COL_MEMO]) if COL_MEMO in df.columns else pd.Series("", index=df.index)
    kind = _text(df[COL_KIND])
    category = _text(df[COL_CATEGORY])
    amount = _to_number(df[COL_AMOUNT])

    # 行ごとの理由（空文字なら使える行）。後ろの理由から順に書き、前の理由で上書きする
    reason = pd.Series("", index=df.index, dtype=object)
    reason[(kind == KIND_EXPENSE) & ~category.isin(CPI_CATEGORIES)] = SKIP_CATEGORY_CPI
    reason[category == ""] = SKIP_CATEGORY_EMPTY
    reason[~kind.isin(KINDS)] = SKIP_KIND
    reason[amount.notna() & ((amount < AMOUNT_MIN) | (amount > AMOUNT_MAX))] = SKIP_AMOUNT_RANGE
    reason[amount.isna()] = SKIP_AMOUNT
    date = None
    if with_date:
        # 日付は "2026-11-01" のほか、Excelで保存した "2026/11/01" なども読む
        date = pd.to_datetime(_text(df[COL_DATE]), errors="coerce", format="mixed")
        reason[date.isna()] = SKIP_DATE
    return _Checked(reason, kind, category, amount, memo, date)


def _clean_rows(df: pd.DataFrame, with_date: bool) -> tuple[pd.DataFrame, dict[str, int]]:
    """行を1つずつ確かめ、使える行だけを型をそろえて返す（理由は _check_rows）。

    Args:
        df: 区分・費目・金額（・メモ・日付）の列があるDataFrame
        with_date: True なら日付の列も確かめる（家計簿）。False なら日付なし（固定費）
    Returns:
        (使える行のDataFrame, {理由: 件数})
    """
    df = df.reset_index(drop=True)
    reason, kind, category, amount, memo, date = _check_rows(df, with_date)
    ok = reason == ""
    out = pd.DataFrame({
        COL_KIND: kind[ok],
        COL_CATEGORY: category[ok],
        COL_AMOUNT: amount[ok].round().astype("int64"),   # 円単位の整数にする
        COL_MEMO: memo[ok],
    })
    # 理由ごとの件数（読み飛ばした行がなければ空の dict）
    skipped = {r: int(n) for r, n in reason[~ok].value_counts(sort=False).items()}
    if with_date:
        out.insert(0, COL_DATE, date[ok])
        return normalize_kakeibo(out), skipped
    return out[FIXED_COST_COLUMNS].reset_index(drop=True), skipped


def _file_bytes(file) -> bytes:
    """st.file_uploader が返すファイル、バイト列、またはファイルのパスから、中身のバイト列を返す。"""
    if isinstance(file, bytes):
        return file
    if hasattr(file, "getvalue"):
        return file.getvalue()
    if hasattr(file, "read"):
        return file.read()
    return Path(file).read_bytes()


def _read_csv_text(file) -> pd.DataFrame:
    """CSVをすべて文字列の列として読む。UTF-8（BOM付き）でだめなら Shift_JIS（cp932）で読み直す。

    Args:
        file: st.file_uploader が返すファイル、バイト列、またはCSVのパス
    Raises:
        ValueError: 文字コードを読み取れない・空のファイルのとき
    """
    data = _file_bytes(file)
    for encoding in ("utf-8-sig", "cp932"):   # Excelで保存したCSVは cp932（Shift_JIS）のことが多い
        try:
            text = data.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise ValueError("文字コードを読み取れませんでした。UTF-8 か Shift_JIS で保存したCSVを選んでください。")

    try:
        df = pd.read_csv(io.StringIO(text), dtype=str, keep_default_na=False)
    except pd.errors.EmptyDataError:
        raise ValueError("空のファイルです。") from None
    df.columns = [str(c).strip() for c in df.columns]
    return df


# ---------------------------------------------------------------------
# 家計簿CSVの読み込み・入力の表・まとめ方
# ---------------------------------------------------------------------

def read_kakeibo_csv(file) -> ReadResult:
    """アップロードされた家計簿CSVを読み込んで返す。

    - UTF-8（BOM付き）で読み、だめなら Shift_JIS（Excelで保存したCSV）で読み直す
    - 列が足りないときはエラー。メモの列はなくてもよい（空で作る）
    - 日付・金額が読めない行、金額が範囲外の行、区分が「収入」「支出」以外の行、
      支出の費目が10大費目にない行は除き、理由ごとの件数を返す
      （収入の費目は INCOME_CATEGORIES 以外でも残す。「未分類」として残す処理はまだ作らない）

    Args:
        file: st.file_uploader が返すファイル、バイト列、またはCSVのパス
    Returns:
        ReadResult(df=normalize_kakeibo() で形をそろえたDataFrame, skipped={理由: 件数})
    Raises:
        ValueError: 文字コードを読み取れない・空のファイル・列が足りないとき（画面にそのまま出せる文）
    """
    return _kakeibo_from_table(_read_csv_text(file))


def _kakeibo_from_table(raw: pd.DataFrame, where: str = "") -> ReadResult:
    """読み込んだ表（CSVやExcelのシート。値は文字列）を確かめて、家計簿の行にする（CSVとExcelで共通）。

    Args:
        raw: 読み込んだ表
        where: エラーの文の頭に付ける場所（例：「「家計簿」のシート：」）
    Raises:
        ValueError: 列が足りないとき
    """
    required = [COL_DATE, COL_KIND, COL_CATEGORY, COL_AMOUNT]
    missing = [c for c in required if c not in raw.columns]
    if missing:
        raise ValueError(f"{where}日付・区分・費目・金額・メモの列が必要です（足りない列：{'、'.join(missing)}）")
    df, skipped = _clean_rows(raw, with_date=True)
    return ReadResult(df, skipped)


def _fixed_from_table(raw: pd.DataFrame, where: str = "") -> ReadResult:
    """読み込んだ表（CSVやExcelのシート）を確かめて、固定費の行にする（CSVとExcelで共通）。

    Raises:
        ValueError: 列が足りないとき
    """
    required = [COL_KIND, COL_CATEGORY, COL_AMOUNT]
    missing = [c for c in required if c not in raw.columns]
    if missing:
        raise ValueError(f"{where}区分・費目・金額・メモの列が必要です（足りない列：{'、'.join(missing)}）")
    df, skipped = _clean_rows(raw, with_date=False)
    return ReadResult(df, skipped)


def editor_table(fixed: pd.DataFrame | None, kind: str, month: str | None = None) -> pd.DataFrame:
    """入力の表（st.data_editor）に最初に入れておく行を返す。

    Args:
        fixed: 固定費のDataFrame（区分・費目・金額・メモ）。None や空なら固定費の行はなし
        kind: 表の区分（"収入" か "支出"）。その区分の固定費だけを入れる
        month: 入力する年月（"YYYY-MM"）。渡すと日付にその月の1日を入れ、固定費の行がなければ
            日付だけ入れた空の行を1行作る（入力する年月を選んだので、日付にも最初から年月を入れる）。
            省略すると日付は空（空のまま保存するとその月の1日になる）
    Returns:
        日付・費目・金額・メモの列のDataFrame（金額は空を入れられる整数の型 Int64）
    """
    if fixed is None or fixed.empty:
        rows = pd.DataFrame(columns=EDITOR_COLUMNS)
    else:
        rows = fixed.loc[fixed[COL_KIND] == kind, EDITOR_COLUMNS]
    if month is not None and rows.empty:
        rows = pd.DataFrame({COL_CATEGORY: [None], COL_AMOUNT: [pd.NA], COL_MEMO: [""]})
    first_day = pd.NaT if month is None else pd.Timestamp(f"{month}-01")
    return pd.DataFrame({
        COL_DATE: pd.Series(first_day, index=range(len(rows)), dtype="datetime64[ns]"),
        COL_CATEGORY: rows[COL_CATEGORY].astype(object).to_numpy(),
        COL_AMOUNT: pd.array(rows[COL_AMOUNT].to_numpy(), dtype="Int64"),
        COL_MEMO: rows[COL_MEMO].astype(object).to_numpy(),
    })


def append_rows(table: pd.DataFrame, rows: pd.DataFrame) -> pd.DataFrame:
    """入力の表の最後に行を足して返す（入力欄の「この行を足す」で使う）。

    何も入れていない行（金額・費目・メモが空。最初から出している、日付だけの行など）は先に除く。

    Args:
        table: 今の表（st.data_editor の中身）
        rows: 足す行（table と同じ列）
    Returns:
        行を足した表（金額は空を入れられる整数の型 Int64）
    """
    amount = _to_number(table[COL_AMOUNT])
    blank = amount.isna() & (_text(table[COL_CATEGORY]) == "")
    if COL_MEMO in table.columns:
        blank &= _text(table[COL_MEMO]) == ""
    out = pd.concat([table[~blank], rows], ignore_index=True)
    out[COL_AMOUNT] = pd.array(_to_number(out[COL_AMOUNT]).round().to_numpy(), dtype="Int64")
    if COL_DATE in out.columns:
        out[COL_DATE] = pd.to_datetime(out[COL_DATE])
    return out


def rows_from_editor(
    income: pd.DataFrame, expense: pd.DataFrame, month: str
) -> tuple[pd.DataFrame, dict[str, int]]:
    """収入の表と支出の表（st.data_editor の結果）から、家計簿の行を作る。

    - 日付が空の行はその月の1日にする（固定費など、日付を決めない行のため）
    - 日付がその月の外の行は除く（画面では月の中しか選べないが、念のため確かめる）
    - 金額が空・0の行は、入力しなかった行として何も言わずに除く
    - 費目が空など、使えない行は除いて理由ごとの件数を返す

    AppTest では st.data_editor のセルを編集できないので、表から行を作る処理はこの関数に分けて
    関数のテストで確かめる。

    Args:
        income: 収入の表（日付・費目・金額・メモ。日付の列がなければ全部その月の1日）
        expense: 支出の表（日付・費目・金額・メモ）
        month: 年月（"YYYY-MM"）
    Returns:
        (家計簿の行のDataFrame, {理由: 件数})
    """
    parts = []
    for kind, table in [(KIND_INCOME, income), (KIND_EXPENSE, expense)]:
        amount = _to_number(table[COL_AMOUNT])
        table = table[amount.notna() & (amount != 0)].copy()   # 金額が空・0の行は保存しない
        table[COL_KIND] = kind
        parts.append(table)
    rows = pd.concat(parts, ignore_index=True)
    if rows.empty:
        return empty_kakeibo(), {}

    # 日付：空ならその月の1日にする
    first_day = pd.Timestamp(f"{month}-01")
    if COL_DATE in rows.columns:
        date = pd.to_datetime(rows[COL_DATE], errors="coerce").fillna(first_day)
    else:
        date = pd.Series(first_day, index=rows.index)
    # その月の外の日付の行は除き、件数を数える
    outside = date.dt.strftime("%Y-%m") != month
    rows[COL_DATE] = date.dt.strftime("%Y-%m-%d")
    out, skipped = _clean_rows(rows[~outside], with_date=True)
    if outside.any():
        skipped[SKIP_DATE_MONTH] = int(outside.sum())
    return out, skipped


class MonthEdit(NamedTuple):
    """入力済みの表を保存した結果（apply_month_edit の戻り値）。"""

    df: pd.DataFrame          # 保存したあとの自分のデータ（ほかの月はそのまま）
    changed: int              # 直した行の数
    deleted: int              # 消した行の数
    added: int                # 足した行の数
    skipped: dict[str, int]   # 読み飛ばした行の {理由: 件数}（なければ空）


def edit_table(df: pd.DataFrame | None, month: str) -> pd.DataFrame:
    """ある月の入力済みの行を、直す・消す・足すための表（st.data_editor）にして返す。

    元の行を見分けるために、元の行番号を EDIT_ID の列に入れる（画面では隠す。足した行は空になる）。

    Args:
        df: 自分のデータ（None ならまだない）
        month: 年月（"YYYY-MM"）
    Returns:
        日付・区分・費目・金額・メモ・EDIT_ID の列のDataFrame（金額は空を入れられる整数の型 Int64）
    """
    rows = month_rows(df, month)
    table = rows[[COL_DATE, COL_KIND, COL_CATEGORY, COL_AMOUNT, COL_MEMO]].copy()
    table[COL_AMOUNT] = pd.array(table[COL_AMOUNT].to_numpy(), dtype="Int64")
    table[EDIT_ID] = pd.array(range(len(table)), dtype="Int64")
    return table


def apply_month_edit(df: pd.DataFrame | None, edited: pd.DataFrame, month: str) -> MonthEdit:
    """入力済みの表（edit_table を st.data_editor で直したもの）で、その月の行を置きかえる。

    - ほかの月の行は変えない
    - 何も入れていない行（「＋」で足して何も書かなかった行）は何も言わずに除く
    - 金額が空の行、支出なのに収入の費目を選んだ行など、使えない行は除いて理由ごとの件数を返す
      （固定費の clean_fixed_costs と同じ考え方。除いた行は保存しないので、元の行なら消える）
    - 日付が空の行はその月の1日にし、その月の外の日付の行は除く
    - 直した行・消した行・足した行の数を数える
      （直した行＝元の行のうち、日付・区分・費目・金額・メモのどれかが変わった行）

    Args:
        df: 今の自分のデータ（None ならまだない）
        edited: 直したあとの表（日付・区分・費目・金額・メモ・EDIT_ID）
        month: 年月（"YYYY-MM"）
    Returns:
        MonthEdit(保存したあとの自分のデータ, 直した数, 消した数, 足した数, {理由: 件数})
    """
    original = month_rows(df, month)
    table = edited.reset_index(drop=True).copy()
    if EDIT_ID not in table.columns:
        table[EDIT_ID] = pd.NA
    ids = pd.to_numeric(table[EDIT_ID], errors="coerce")
    amount = _to_number(table[COL_AMOUNT])
    category = _text(table[COL_CATEGORY])
    memo = _text(table[COL_MEMO]) if COL_MEMO in table.columns else pd.Series("", index=table.index)

    # 何も入れていない足した行は、入力しなかった行として何も言わずに除く
    blank = ids.isna() & amount.isna() & (category == "") & (memo == "")
    # 金額が空の行は読み飛ばして数える
    no_amount = ~blank & amount.isna()

    # 日付：空ならその月の1日にする。その月の外の日付の行は除く
    first_day = pd.Timestamp(f"{month}-01")
    date = pd.to_datetime(table[COL_DATE], errors="coerce").fillna(first_day)
    outside = ~blank & ~no_amount & (date.dt.strftime("%Y-%m") != month)
    table[COL_DATE] = date.dt.strftime("%Y-%m-%d")

    # 区分・費目・金額などを確かめる（理由は _check_rows）
    checked = _check_rows(table, with_date=True)
    reason = checked.reason.copy()
    reason[outside] = SKIP_DATE_MONTH
    reason[no_amount] = SKIP_AMOUNT_EMPTY
    reason[blank] = ""
    ok = (reason == "") & ~blank

    new_rows = pd.DataFrame({
        COL_DATE: checked.date[ok],
        COL_KIND: checked.kind[ok],
        COL_CATEGORY: checked.category[ok],
        COL_AMOUNT: checked.amount[ok].round().astype("int64"),
        COL_MEMO: checked.memo[ok],
    })
    skipped = {r: int(n) for r, n in reason[~ok & ~blank].value_counts(sort=False).items()}

    # 数える：消した行＝元の行のうち表からなくなった行、足した行＝使える行のうち元の行番号がない行、
    # 直した行＝使える行のうち元の行番号があり、元の行と値が違う行
    original_ids = set(range(len(original)))
    kept_ids = set(ids.dropna().astype(int)) & original_ids
    deleted = len(original_ids - kept_ids)
    added = int((ok & ids.isna()).sum())
    changed = 0
    for i in new_rows.index[ids[ok].notna().to_numpy()]:
        before = original.loc[int(ids[i])]
        after = new_rows.loc[i]
        if (
            before[COL_DATE] != after[COL_DATE] or before[COL_KIND] != after[COL_KIND]
            or before[COL_CATEGORY] != after[COL_CATEGORY] or int(before[COL_AMOUNT]) != int(after[COL_AMOUNT])
            or before[COL_MEMO] != after[COL_MEMO]
        ):
            changed += 1

    # その月の行を、表の使える行に置きかえる（ほかの月はそのまま）
    others = empty_kakeibo() if df is None or df.empty else df[df[COL_DATE].dt.strftime("%Y-%m") != month]
    merged = normalize_kakeibo(pd.concat([others, new_rows], ignore_index=True))
    return MonthEdit(merged, changed, deleted, added, skipped)


def merge_kakeibo(existing: pd.DataFrame | None, new: pd.DataFrame, mode: str = MERGE_APPEND) -> pd.DataFrame:
    """自分のデータに、新しい行（入力・読み込んだCSV）をまとめる。

    Args:
        existing: 今の自分のデータ（None ならまだない）
        new: 新しい行
        mode: MERGE_OVERWRITE（new にある月の今までの行を消してから足す）か
              MERGE_APPEND（今までの行を残して足す）
    Returns:
        まとめた家計簿（日付順）
    """
    if existing is None or existing.empty:
        return normalize_kakeibo(new)
    if mode == MERGE_OVERWRITE:
        keep = ~existing[COL_DATE].dt.strftime("%Y-%m").isin(months_in(new))
        existing = existing[keep]
    return normalize_kakeibo(pd.concat([existing, new], ignore_index=True))


def add_fixed_costs(
    existing: pd.DataFrame | None, fixed: pd.DataFrame, month: str
) -> tuple[pd.DataFrame, int, int]:
    """固定費を、ある月の自分のデータに足す（同じ行がもうあれば足さない）。

    同じ行＝区分・費目・金額・メモがすべて同じ行。日付はその月の1日にする。

    Args:
        existing: 今の自分のデータ（None ならまだない）
        fixed: 固定費（区分・費目・金額・メモ）
        month: 年月（"YYYY-MM"）
    Returns:
        (足したあとの家計簿, 足した件数, 同じ行があったので足さなかった件数)
    """
    already = set(month_rows(existing, month)[FIXED_COST_COLUMNS].itertuples(index=False, name=None))
    add_rows = []
    skipped = 0
    for row in fixed[FIXED_COST_COLUMNS].itertuples(index=False, name=None):
        if row in already:
            skipped += 1
            continue
        already.add(row)   # 固定費の中に同じ行が2つあっても1つだけ足す
        add_rows.append(row)
    if not add_rows:
        return (existing if existing is not None else empty_kakeibo()), 0, skipped
    new = pd.DataFrame(add_rows, columns=FIXED_COST_COLUMNS)
    new.insert(0, COL_DATE, pd.Timestamp(f"{month}-01"))
    return merge_kakeibo(existing, new, MERGE_APPEND), len(add_rows), skipped


# ---------------------------------------------------------------------
# 固定費（家計簿とは別のCSV：区分・費目・金額・メモ）
# ---------------------------------------------------------------------

def empty_fixed_costs() -> pd.DataFrame:
    """行のない固定費のDataFrameを返す。"""
    return pd.DataFrame({
        COL_KIND: pd.Series(dtype=object),
        COL_CATEGORY: pd.Series(dtype=object),
        COL_AMOUNT: pd.Series(dtype="int64"),
        COL_MEMO: pd.Series(dtype=object),
    })


def clean_fixed_costs(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    """固定費の表（st.data_editor の結果など）から、使える行だけを返す。

    金額が空・0の行は何も言わずに除き、そのほかの使えない行は理由ごとの件数を返す。

    Returns:
        (固定費のDataFrame, {理由: 件数})
    """
    df = df.copy()
    if COL_MEMO not in df.columns:
        df[COL_MEMO] = ""
    amount = _to_number(df[COL_AMOUNT])
    df = df[amount.notna() & (amount != 0)]
    if df.empty:
        return empty_fixed_costs(), {}
    return _clean_rows(df, with_date=False)


def fixed_costs_to_csv_bytes(df: pd.DataFrame) -> bytes:
    """固定費をダウンロード用のCSVのバイト列にして返す（UTF-8（BOM付き）、列は区分・費目・金額・メモ）。"""
    return df[FIXED_COST_COLUMNS].to_csv(index=False).encode(CSV_ENCODING)


def read_fixed_costs_csv(file) -> ReadResult:
    """アップロードされた固定費CSVを読み込んで返す（文字コードの扱いは read_kakeibo_csv と同じ）。

    Returns:
        ReadResult(df=固定費のDataFrame, skipped={理由: 件数})
    Raises:
        ValueError: 文字コードを読み取れない・空のファイル・列が足りないとき
    """
    return _fixed_from_table(_read_csv_text(file))


# ---------------------------------------------------------------------
# Excel（家計簿と固定費を1つのファイルにする）
# ---------------------------------------------------------------------

# Excelの列の幅（文字数のめやす。日本語は1文字で2くらい）
_EXCEL_WIDTHS = {COL_DATE: 13, COL_KIND: 8, COL_CATEGORY: 18, COL_AMOUNT: 13, COL_MEMO: 40}


def to_excel_bytes(kakeibo: pd.DataFrame | None, fixed: pd.DataFrame | None) -> bytes:
    """家計簿と固定費を1つのExcelファイル（.xlsx）にして、バイト列で返す（st.download_button の data に渡す）。

    - シート「家計簿」：日付・区分・費目・金額・メモ。日付はExcelの日付（yyyy-mm-dd）、金額は数値（3けたごとのカンマ）
    - シート「固定費」：区分・費目・金額・メモ
    - どちらのシートも見出しの行を固定し、列の幅を読みやすくする

    Args:
        kakeibo: 家計簿（None や空なら見出しだけのシート）
        fixed: 固定費（None や空なら見出しだけのシート）
    """
    k = empty_kakeibo() if kakeibo is None or kakeibo.empty else normalize_kakeibo(kakeibo)
    f = empty_fixed_costs() if fixed is None or fixed.empty else fixed[FIXED_COST_COLUMNS]
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl", date_format="yyyy-mm-dd", datetime_format="yyyy-mm-dd") as writer:
        k.to_excel(writer, sheet_name=SHEET_KAKEIBO, index=False)
        f.to_excel(writer, sheet_name=SHEET_FIXED, index=False)
        for sheet_name, columns in [(SHEET_KAKEIBO, KAKEIBO_COLUMNS), (SHEET_FIXED, FIXED_COST_COLUMNS)]:
            sheet = writer.sheets[sheet_name]
            sheet.freeze_panes = "A2"   # 見出しの行を固定する（下へ動かしても見出しが見える）
            for i, column in enumerate(columns, start=1):
                letter = sheet.cell(row=1, column=i).column_letter
                sheet.column_dimensions[letter].width = _EXCEL_WIDTHS[column]
                if column == COL_AMOUNT:
                    for (cell,) in sheet.iter_rows(min_row=2, min_col=i, max_col=i):
                        cell.number_format = "#,##0"   # 金額は3けたごとのカンマ
    return buffer.getvalue()


def read_excel(file) -> ExcelResult:
    """アップロードされたExcel（to_excel_bytes で作ったもの、またはそれをExcelで直したもの）を読み込んで返す。

    - シート「家計簿」は必ず読む。シート「固定費」はなくてもよい（なければ fixed は None）
    - 行の確かめ方は CSV と同じ（列が足りないときはエラー、読めない値の行は読み飛ばして理由ごとの件数を返す）

    Args:
        file: st.file_uploader が返すファイル、バイト列、またはExcelのパス
    Returns:
        ExcelResult(kakeibo=ReadResult, fixed=ReadResult か None)
    Raises:
        ValueError: Excelとして読めない・「家計簿」のシートがない・列が足りないとき（画面にそのまま出せる文）
    """
    try:
        # 値はいったん文字列で読み、CSVと同じ関数で確かめる（日付は "2026-10-01 00:00:00" の形で読める）
        sheets = pd.read_excel(io.BytesIO(_file_bytes(file)), sheet_name=None, dtype=str,
                               keep_default_na=False, engine="openpyxl")
    except Exception:
        raise ValueError("Excelファイルを読み取れませんでした。.xlsx のファイルを選んでください。") from None
    sheets = {str(name).strip(): table for name, table in sheets.items()}
    if SHEET_KAKEIBO not in sheets:
        raise ValueError(f"「{SHEET_KAKEIBO}」のシートがありません（シート：{'、'.join(sheets) or 'なし'}）。")

    def clean(table: pd.DataFrame) -> pd.DataFrame:
        table = table.copy()
        table.columns = [str(c).strip() for c in table.columns]
        return table

    kakeibo = _kakeibo_from_table(clean(sheets[SHEET_KAKEIBO]), f"「{SHEET_KAKEIBO}」のシート：")
    fixed = None
    if SHEET_FIXED in sheets:
        fixed = _fixed_from_table(clean(sheets[SHEET_FIXED]), f"「{SHEET_FIXED}」のシート：")
    return ExcelResult(kakeibo, fixed)
