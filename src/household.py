"""世帯人数の変化（優先順位2）（担当：メンバーD）。

作る予定の関数：
- 世帯人数（例：一人暮らし → 二人暮らし）が変わったときの費目別の生活費の変化を計算する
  （金額の目安の出典を明記する）
使う画面：app_pages/living_cost.py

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

# TODO（担当：メンバーD）：ここに関数を作る
