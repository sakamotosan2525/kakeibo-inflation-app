"""グラフの決まり：色・字の大きさ・数字の書き方（担当：メンバーA）。

アプリのグラフは Streamlit のグラフ（Altair）にそろえる。全員がこのファイルの定数と関数を使う。

- 色：家計にとって良い変化は緑（COLOR_PLUS）、悪い変化は赤（COLOR_MINUS）。
  1色で足りるグラフは COLOR_MAIN。費目など、区別するためだけの色は CATEGORY_COLORS（10色まで）
- 字の大きさ：目盛り16px、軸の名前と凡例16px、題名18px。字の色は薄い灰色ではなく濃い色（COLOR_TEXT）
  （どちらも style_chart で付く）
- 数字：金額は3けたごとのカンマ（FORMAT_YEN）で、軸の名前に「（円）」を付ける（yen_title）。
  割合は FORMAT_PCT（例：32.1%）
- グラフの関数は Altair のグラフを返すだけにする。画面では st.altair_chart(..., width="stretch") で出す
- style_chart は、できあがったグラフに最後に1回だけ付ける（layer などで重ねたときは一番外に付ける。
  Altair の configure は一番外のグラフにしか付けられないため）

使う画面：app_pages/kakeibo_analysis.py、app_pages/living_cost.py、app_pages/savings.py
（アプリのグラフはすべて Altair。app_pages/ と src/ では matplotlib を使わない。ノートブックは matplotlib のまま）
- 凡例をグラフの下に出すときは、properties(height=...) を凡例も含めた全体の高さにする
  （画面で width="stretch" にすると、題名・軸・凡例も含めた全体がこの高さに収まるため）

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

import altair as alt

# ---- 色 ----
COLOR_PLUS = "#1a9e5a"    # 家計にとって良い変化（収入、黒字、増えた貯金など）：緑
COLOR_MINUS = "#d64545"   # 家計にとって悪い変化（支出、赤字、目減りなど）：赤
COLOR_MAIN = "#4c78a8"    # 1色で足りるグラフの色：青（良い・悪いの意味を持たない）
COLOR_TEXT = "#31333f"    # 目盛り・軸の名前・凡例・数字の字の色（Streamlit の本文と同じ濃い色。薄い灰色だと読みにくいため）

# 区別するためだけの色の並び（費目など。10色まで）。
# 良い・悪いと読まれないように、緑と赤に近い色は入れていない
CATEGORY_COLORS = [
    "#4c78a8",  # 青
    "#f58518",  # オレンジ
    "#72b7b2",  # 青緑
    "#b279a2",  # 紫
    "#eeca3b",  # 黄
    "#9d755d",  # 茶
    "#ff9da6",  # ピンク
    "#9ecae9",  # 水色
    "#2f4b7c",  # 紺
    "#bab0ac",  # 灰
]

# ---- 字の大きさ（px） ----
FONT_TICK = 16     # 軸の目盛り
FONT_AXIS = 16     # 軸の名前
FONT_LEGEND = 16   # 凡例
FONT_TITLE = 18    # 題名
FONT_LABEL = 18    # 棒の上などに書く数字（mark_text の fontSize に使う。太字にする）

# ---- 数字の書き方（d3-format の書き方。alt.Axis(format=...)、alt.Tooltip(format=...) に使う） ----
FORMAT_YEN = ",.0f"   # 金額：3けたごとのカンマ（例：133,000）
FORMAT_PCT = ".1%"    # 割合：小数1けたの％（例：32.1%）


def yen_title(name: str) -> str:
    """金額の軸の名前に「（円）」を付けて返す。例：yen_title("金額") → "金額（円）"。"""
    return f"{name}（円）"


def style_chart(chart):
    """Altair のグラフに、共通の見た目（字の大きさなど）を付けて返す。

    できあがったグラフに最後に1回だけ付ける。layer などで重ねたグラフは、重ねたあとの一番外に付ける
    （Altair の configure は一番外のグラフにしか付けられないため）。

    Args:
        chart: Altair のグラフ（alt.Chart、alt.LayerChart など）

    Returns:
        見た目を付けたグラフ
    """
    return (
        chart
        # 軸：目盛りと軸の名前の字を大きく、濃い色にする（Streamlit の初期設定は小さく薄い灰色）
        .configure_axis(labelFontSize=FONT_TICK, titleFontSize=FONT_AXIS,
                        labelColor=COLOR_TEXT, titleColor=COLOR_TEXT)
        # 凡例：字を大きく、濃い色にし、長い名前（「食料 32.1%」など）が「…」で切れないように幅の上限をなくす
        .configure_legend(labelFontSize=FONT_LEGEND, titleFontSize=FONT_LEGEND,
                          labelColor=COLOR_TEXT, titleColor=COLOR_TEXT, labelLimit=0)
        # 題名：字を大きく、濃い色にし、左にそろえる
        .configure_title(fontSize=FONT_TITLE, color=COLOR_TEXT, anchor="start")
    )
