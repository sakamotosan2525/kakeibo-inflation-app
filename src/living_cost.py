"""将来の生活費（担当：メンバーC）。

移す元のノートブック：notebooks/living_cost_forecast.ipynb
作る予定の関数：
- 直近12か月の平均支出（費目別）
- 物価上昇率のパターン（低め・ふつう・高め）から、今・5年後・10年後の生活費を計算する
- 今・5年後・10年後の生活費の棒グラフ、費目別の内訳
物価上昇率は src/cpi.py（B）の関数の結果を受け取る。
使う画面：app_pages/living_cost.py、app_pages/home.py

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
