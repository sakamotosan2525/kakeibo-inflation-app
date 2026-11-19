"""CPIの取得と物価上昇率（担当：メンバーB）。

移す元のノートブック：notebooks/03_horie_spending_and_cpi.ipynb
移す予定の関数：fetch_estat、make_cpi_table、annual_rate_table、scenario_rates、
                item_median_rates、personal_inflation_rate など
- e-Stat の費目別の消費者物価指数の取得（アプリケーションIDは src/settings.py の get_secret("ESTAT_APP_ID") で読み、
  引数で受け取る。取得の関数には @st.cache_data を付けてよい）
- 物価上昇率（前年同月比、年率）と、低め・ふつう・高めの3パターン
- 自分の物価上昇率（自分の費目の割合で重み付け）
使う画面：app_pages/my_inflation.py、app_pages/living_cost.py、app_pages/home.py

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

# TODO（担当：メンバーB）：ここに関数を作る
