"""貯金・投資の計算とグラフ（担当：メンバーA）。

移す元のノートブック：notebooks/02_savings_investment_simulation.ipynb
移す予定の関数（次の作業で移す）：load_price_data、to_monthly_jpy、cagr_table、
  simulate_savings、to_real_value、build_simulation、plot_simulation など
- 毎月積立の複利計算（numpy）、実質の価値
- yfinance の過去データから投資の仮の年率を決める（取得データは CACHE_DIR に置く）
使う画面：app_pages/savings.py、app_pages/home.py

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

# TODO（担当：メンバーA）：ここに関数を作る
