"""グラフの関数のテスト：費目別の支出割合（src/spending_charts.py）と将来の生活費（src/living_cost.py）。

どちらも Altair のグラフを返し、データがないときも落ちないことを確かめる。
実行：プロジェクトのルートで  pytest
"""

import altair as alt
import pandas as pd

from src.chart_style import COLOR_MINUS, COLOR_TEXT, style_chart
from src.living_cost import calculate_living_costs, plot_living_costs
from src.spending import category_share
from src.spending_charts import plot_category_pie


def make_kakeibo(rows):
    """(日付, 区分, 費目, 金額) の一覧から、家計簿の DataFrame を作る。"""
    df = pd.DataFrame(rows, columns=["日付", "区分", "費目", "金額"])
    df["日付"] = pd.to_datetime(df["日付"])
    df["メモ"] = ""
    return df


def test_category_pie_returns_chart():
    """支出があれば、ドーナツと真ん中の合計を重ねたグラフを返し、凡例は「費目 割合」の形で金額の大きい順に並ぶ。"""
    df = make_kakeibo([
        ("2025-01-05", "支出", "食料", 30000),
        ("2025-01-10", "支出", "交通・通信", 10000),
        ("2025-01-20", "支出", "住居", 60000),
        ("2025-01-25", "収入", "給与", 200000),
    ])
    chart = plot_category_pie(category_share(df))
    assert isinstance(chart, alt.LayerChart)
    donut, *texts = chart.to_dict()["layer"]
    assert donut["mark"]["type"] == "arc"
    assert "innerRadius" in donut["mark"]                  # ドーナツ型（穴がある）
    assert donut["encoding"]["color"]["sort"] == ["住居 60.0%", "食料 30.0%", "交通・通信 10.0%"]
    # 真ん中に支出の合計を出す
    rows = [row for rows in chart.to_dict()["datasets"].values() for row in rows]
    assert any(row.get("下") == "100,000円" for row in rows)


def test_category_pie_no_expense():
    """支出がないとき（空の集計・0円だけ）も落ちず、「表示できる支出がありません」と出す。"""
    empty = category_share(make_kakeibo([("2025-01-25", "収入", "給与", 200000)]))
    zero = pd.DataFrame({"支出の合計": [0]}, index=["食料"])
    for summary in (empty, zero, pd.DataFrame(columns=["支出の合計", "割合", "月平均"])):
        chart = plot_category_pie(summary)
        assert isinstance(chart, alt.Chart)
        values = chart.to_dict()["datasets"]
        assert any(row.get("文") == "表示できる支出がありません" for rows in values.values() for row in rows)


def test_living_costs_returns_chart():
    """将来の生活費は、1色の棒・今の点線・「◯◯円」と今との差を重ねた Altair のグラフを返す。"""
    costs = calculate_living_costs({"食料": 30000, "住居": 50000}, 0.02).rename(index={"0年後": "今"})
    chart = plot_living_costs(costs)
    assert isinstance(chart, alt.LayerChart)
    bars, line, amounts, diffs, rates = chart.to_dict()["layer"]
    assert bars["mark"]["type"] == "bar"
    assert "color" not in bars["encoding"]                 # 時点ごとの色分けはしない（1色）
    assert line["mark"]["type"] == "rule"
    assert {amounts["mark"]["type"], diffs["mark"]["type"], rates["mark"]["type"]} == {"text"}
    rows = next(rows for rows in chart.to_dict()["datasets"].values() if "時点" in rows[0])
    assert [row["時点"] for row in rows] == ["今", "5年後", "10年後"]
    assert rows[0]["表示"] == "80,000円"
    assert rows[0]["差の表示"] == ""                         # 今には差を出さない
    # 5年後 = 80,000 × 1.02^5 ≒ 88,326円 → 今より +8,326円（+10.4%）。増えるのは悪い変化なので赤
    assert rows[1]["差の表示"] == "今より +8,326円"
    assert rows[1]["差の割合"] == "（+10.4%）"
    assert rows[1]["差の色"] == COLOR_MINUS


def test_living_costs_zero():
    """生活費が0円でも落ちない。"""
    costs = calculate_living_costs({"食料": 0}, 0.02)
    assert isinstance(plot_living_costs(costs), alt.LayerChart)


def test_style_chart_sets_font_sizes():
    """style_chart で、目盛り・軸の名前・凡例・題名の字の大きさと色が付く。"""
    spec = style_chart(alt.Chart(pd.DataFrame({"x": [1]})).mark_point().encode(x="x:Q")).to_dict()
    assert spec["config"]["axis"]["labelFontSize"] == 16
    assert spec["config"]["axis"]["titleFontSize"] == 16
    assert spec["config"]["legend"]["labelFontSize"] == 16
    assert spec["config"]["title"]["fontSize"] == 18
    # 字の色は薄い灰色ではなく濃い色
    assert spec["config"]["axis"]["labelColor"] == COLOR_TEXT
    assert spec["config"]["legend"]["labelColor"] == COLOR_TEXT
