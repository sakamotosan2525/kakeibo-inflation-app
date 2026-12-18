"""銀行・カードの明細CSVの取り込み（優先順位2）（担当：メンバーC）。

作る予定の関数：
- 銀行・カードの明細CSV（列の名前や文字コードが会社ごとに違う）を読み込む
- 家計簿の形（日付・区分・費目・金額・メモ）に変換する（費目はメモなどから推定し、画面で直せるようにする）
本物の明細CSVはコミットしない（試すときは data/user/ に置く。.gitignore 済み）。
使う画面：app_pages/kakeibo_input.py

関数の決まり（全員共通。CLAUDE.md にも同じことを書いている）
- 家計簿は「日付・区分・費目・金額・メモ」の列のDataFrameで受け取る
  （日付は日付型、金額は整数、支出もプラスの値。列名は src/constants.py の定数を使う）
- 計算の関数とグラフの関数を分ける。src/ の関数の中では st. を使わない
  （例外：データを取得する関数に付ける @st.cache_data と、Aの共通部分
   src/settings.py・src/state.py・src/ui.py）
- グラフの関数は Altair のグラフ（alt.Chart など）を返すだけにする。
  画面では st.altair_chart(..., width="stretch") で出す。色・字の大きさ・数字の書き方は src/chart_style.py を使う
- ファイルのパスは src/constants.py の定数（DATA_DIR、CACHE_DIR など）を使う
- 関数には日本語のdocstring、計算式には日本語のコメントを書く
- 他人のノートブックのコードはコピーしない（移すのはそのノートブックの担当者）
"""

# TODO（担当：メンバーC）：ここに関数を作る
