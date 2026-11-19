"""家計簿の読み込みとCSVの変換（担当：メンバーA）。

家計簿は「日付・区分・費目・金額・メモ」の列のDataFrameで扱う。
- 日付：日付型（datetime64）
- 区分：「収入」か「支出」
- 金額：整数（円）。支出もプラスの値
- メモ：文字列（空でもよい）

データはサーバーには保存しない。利用者の家計簿は st.session_state に置き、
to_csv_bytes() でダウンロード（利用者のPCに保存）、次回は read_kakeibo_csv() でアップロードして読み込む。
"""

import pandas as pd
import streamlit as st

from src.constants import (
    COL_AMOUNT,
    COL_DATE,
    COL_MEMO,
    CSV_ENCODING,
    KAKEIBO_COLUMNS,
    SAMPLE_FILES,
)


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


def read_kakeibo_csv(file) -> pd.DataFrame:
    """アップロードされた家計簿CSVを読み込んで返す。

    Args:
        file: st.file_uploader が返すファイル（または CSV のパス）

    Returns:
        normalize_kakeibo() で形をそろえたDataFrame

    TODO（次の作業「データの保存・読み込み」でメンバーAが作る）:
        - UTF-8（BOM付き）で読み、だめなら Shift_JIS（Excelで保存したCSV）で読み直す
        - 列が足りない・金額が数字でない・区分が「収入」「支出」以外 などのときに、
          画面に出せる分かりやすいエラーにする
        - normalize_kakeibo() で形をそろえる
    """
    raise NotImplementedError("CSVの読み込みは次の作業で作ります")
