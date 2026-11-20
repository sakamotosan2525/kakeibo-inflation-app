"""家計簿の読み込みとCSVの変換（担当：メンバーA）。

家計簿は「日付・区分・費目・金額・メモ」の列のDataFrameで扱う。
- 日付：日付型（datetime64）
- 区分：「収入」か「支出」
- 金額：整数（円）。支出もプラスの値
- メモ：文字列（空でもよい）

データはサーバーには保存しない。利用者の家計簿は st.session_state に置き、
to_csv_bytes() でダウンロード（利用者のPCに保存）、次回は read_kakeibo_csv() でアップロードして読み込む。
固定費は家計簿とは別のCSV（区分・費目・金額・メモ）で、fixed_costs_to_csv_bytes()・read_fixed_costs_csv() を使う。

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


class ReadResult(NamedTuple):
    """CSVを読み込んだ結果（read_kakeibo_csv・read_fixed_costs_csv の戻り値）。"""

    df: pd.DataFrame          # 読み込めた行（形をそろえたもの）
    skipped: dict[str, int]   # 読み飛ばした行の {理由: 件数}（なければ空）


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


def _clean_rows(df: pd.DataFrame, with_date: bool) -> tuple[pd.DataFrame, dict[str, int]]:
    """行を1つずつ確かめ、使える行だけを型をそろえて返す。

    除く行（理由は最初に当てはまったもの1つを数える）：
    日付が読めない（with_date のときだけ）、金額が読めない、金額が範囲外、
    区分が「収入」「支出」以外、費目が空、支出の費目が10大費目にない

    Args:
        df: 区分・費目・金額（・メモ・日付）の列があるDataFrame
        with_date: True なら日付の列も確かめる（家計簿）。False なら日付なし（固定費）
    Returns:
        (使える行のDataFrame, {理由: 件数})
    """
    df = df.reset_index(drop=True)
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
    if with_date:
        # 日付は "2026-11-01" のほか、Excelで保存した "2026/11/01" なども読む
        date = pd.to_datetime(_text(df[COL_DATE]), errors="coerce", format="mixed")
        reason[date.isna()] = SKIP_DATE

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


def _read_csv_text(file) -> pd.DataFrame:
    """CSVをすべて文字列の列として読む。UTF-8（BOM付き）でだめなら Shift_JIS（cp932）で読み直す。

    Args:
        file: st.file_uploader が返すファイル、バイト列、またはCSVのパス
    Raises:
        ValueError: 文字コードを読み取れない・空のファイルのとき
    """
    if isinstance(file, bytes):
        data = file
    elif hasattr(file, "getvalue"):
        data = file.getvalue()
    elif hasattr(file, "read"):
        data = file.read()
    else:
        data = Path(file).read_bytes()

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
    raw = _read_csv_text(file)
    required = [COL_DATE, COL_KIND, COL_CATEGORY, COL_AMOUNT]
    missing = [c for c in required if c not in raw.columns]
    if missing:
        raise ValueError(f"日付・区分・費目・金額・メモの列が必要です（足りない列：{'、'.join(missing)}）")
    df, skipped = _clean_rows(raw, with_date=True)
    return ReadResult(df, skipped)


def editor_table(fixed: pd.DataFrame | None, kind: str) -> pd.DataFrame:
    """入力の表（st.data_editor）に最初に入れておく行を返す。

    Args:
        fixed: 固定費のDataFrame（区分・費目・金額・メモ）。None や空なら空の表
        kind: 表の区分（"収入" か "支出"）。その区分の固定費だけを入れる
    Returns:
        日付・費目・金額・メモの列のDataFrame（日付は空。金額は空を入れられる整数の型 Int64）
    """
    if fixed is None or fixed.empty:
        rows = pd.DataFrame(columns=EDITOR_COLUMNS)
    else:
        rows = fixed.loc[fixed[COL_KIND] == kind, EDITOR_COLUMNS]
    return pd.DataFrame({
        # 日付は空にしておく（空のまま保存するとその月の1日になる）
        COL_DATE: pd.Series(pd.NaT, index=range(len(rows)), dtype="datetime64[ns]"),
        COL_CATEGORY: rows[COL_CATEGORY].astype(object).to_numpy(),
        COL_AMOUNT: pd.array(rows[COL_AMOUNT].to_numpy(), dtype="Int64"),
        COL_MEMO: rows[COL_MEMO].astype(object).to_numpy(),
    })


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
    raw = _read_csv_text(file)
    required = [COL_KIND, COL_CATEGORY, COL_AMOUNT]
    missing = [c for c in required if c not in raw.columns]
    if missing:
        raise ValueError(f"区分・費目・金額・メモの列が必要です（足りない列：{'、'.join(missing)}）")
    df, skipped = _clean_rows(raw, with_date=False)
    return ReadResult(df, skipped)
