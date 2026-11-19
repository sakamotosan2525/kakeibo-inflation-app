"""家計簿の入力（担当：メンバーA。明細CSVの取り込みはメンバーC）。

作る内容（次の作業で作る）
- 年月を選び、1か月分を表にまとめて入力（費目はプルダウン）
- CSVのダウンロード・アップロード（データはサーバーに保存しない）
- 同じ月の二重入力の確認
- 優先順位2：銀行・カードの明細CSVの取り込み（メンバーC、src/statement_import.py）
使う部品：st.selectbox、st.data_editor、st.form、st.form_submit_button、
          st.file_uploader、st.download_button
"""

import streamlit as st

from src.ui import show_placeholder

st.title("家計簿の入力")
show_placeholder(
    "A（明細CSVの取り込みはC）",
    [
        "年月を選び、1か月分を表にまとめて入力する（費目はプルダウン）",
        "CSVのダウンロード・アップロード（データはサーバーに保存しない）",
        "同じ月の二重入力の確認",
        "優先順位2：銀行・カードの明細CSVの取り込み（メンバーC）",
    ],
)
