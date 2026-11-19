"""ホーム（今月のまとめ）（担当：メンバーA）。

作る内容（本番は後のホーム画面の作業で作る）
- 選んだ月の収入・支出・収支（前月との差）
- 自分の物価上昇率、10年後の生活費、貯金・投資の試算結果を数値で並べる
- 各画面へのリンク
使う部品：st.metric、st.columns、st.page_link

今は動作確認用に、選んだデータの名前・期間・件数と、対象の月の明細だけを表示する。
"""

import streamlit as st

from src.constants import COL_DATE
from src.state import get_data_choice, get_target_month
from src.ui import require_kakeibo

st.title("ホーム（今月のまとめ）")
df = require_kakeibo()

target_month = get_target_month()
start = df[COL_DATE].min().strftime("%Y-%m-%d")
end = df[COL_DATE].max().strftime("%Y-%m-%d")

st.caption("動作確認用の表示です。本番の内容（今月のまとめ）は後の作業で作ります。")
st.markdown(f"- データ：**{get_data_choice()}**\n- 期間：{start} 〜 {end}\n- 件数：{len(df):,} 件")

st.subheader(f"{target_month} の明細")
month_df = df[df[COL_DATE].dt.strftime("%Y-%m") == target_month]
st.dataframe(
    month_df,
    hide_index=True,
    column_config={
        COL_DATE: st.column_config.DateColumn(format="YYYY-MM-DD"),
        "金額": st.column_config.NumberColumn(format="%,d 円"),
    },
)
