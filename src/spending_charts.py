"""家計簿のグラフ（担当：メンバーC）。

移す元：メンバーCのノートブック（notebooks/living_cost_forecast.ipynb）のグラフ
作る予定の関数：
- 月ごとの収入・支出・収支の折れ線グラフ
- 費目別の割合の円グラフ
集計は src/spending.py（B）の関数の結果を受け取って描く。
使う画面：app_pages/kakeibo_analysis.py

関数の決まり（全員共通。CLAUDE.md にも同じことを書いている）
- 家計簿は「日付・区分・費目・金額・メモ」の列のDataFrameで受け取る
  （日付は日付型、金額は整数、支出もプラスの値。列名は src/constants.py の定数を使う）
- 計算の関数とグラフの関数を分ける。src/ の関数の中では st. を使わない
  （例外：データを取得する関数に付ける @st.cache_data と、Aの共通部分
   src/settings.py・src/state.py・src/ui.py）
- グラフの関数は matplotlib の Figure を返すだけにする（PNGの保存はしない）。
  日本語の表示は matplotlib_fontja（import matplotlib_fontja）を使う
- ファイルのパスは src/constants.py の定数（DATA_DIR、CACHE_DIR など）を使う
- 関数には日本語のdocstring、計算式には日本語のコメントを書く
- 他人のノートブックのコードはコピーしない（移すのはそのノートブックの担当者）
"""

# TODO（担当：メンバーC）：ここに関数を作る
