"""秘密情報（APIキーなど）の読み込み（担当：メンバーA）。

読む順番
1. st.secrets（手元：.streamlit/secrets.toml、公開時：Community Cloud の Secrets）
2. 環境変数（ノートブックと同じ方法）
3. どちらにもなければ空文字

書き方の見本は .streamlit/secrets.toml.example。secrets.toml は GitHub に上げない。
"""

import os

import streamlit as st

# e-Stat のアプリケーションIDの名前（ノートブックの環境変数と同じ名前で統一する）
ESTAT_APP_ID = "ESTAT_APP_ID"


def get_secret(name: str) -> str:
    """秘密情報を名前で読み込んで返す。

    st.secrets → 環境変数 の順に探し、どちらにもなければ空文字を返す。
    secrets.toml がない（手元で用意していない）場合もエラーにしない。

    Args:
        name: 秘密情報の名前（例："ESTAT_APP_ID"）

    Returns:
        値の文字列。見つからなければ ""。
    """
    try:
        value = st.secrets.get(name, "")
    except Exception:
        # secrets.toml がないと st.secrets を読むときに例外になるので、無視して環境変数を見る
        value = ""
    if value:
        return str(value)
    return os.environ.get(name, "")
