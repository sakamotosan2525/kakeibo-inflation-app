"""CPIと物価上昇率の計算機能のテスト（担当：メンバーB）。"""

import pandas as pd
import pytest

from src.cpi import (
    annual_rate_table,
    yearly_rate_table,
    scenario_rates,
    item_median_rates,
    personal_inflation_rate,
)


def test_annual_rate_table():
    """前年同月比が正しく計算されることを確認する。"""
    df = pd.DataFrame({
        "年月": ["2025-10", "2026-10"],
        "費目": ["食料", "食料"],
        "CPI指数": [100.0, 104.3],
    })

    result = annual_rate_table(df)

    assert result.iloc[-1]["前年同月比(%)"] == pytest.approx(4.3)


def test_yearly_rate_table():
    """年間物価上昇率が正しく計算されることを確認する。"""
    df = pd.DataFrame({
        "年月": pd.date_range(
            "2024-01-01", periods=24, freq="MS"
        ).strftime("%Y-%m"),
        "費目": ["総合"] * 24,
        "CPI指数": [100.0] * 12 + [103.0] * 12,
    })

    result = yearly_rate_table(df)

    assert result.loc[2025, "総合"] == pytest.approx(0.03)


def test_scenario_rates():
    """3種類の物価上昇率が正しく計算されることを確認する。"""
    rates = pd.Series([0.01, 0.02, 0.03, 0.04, 0.05])

    result = scenario_rates(rates)

    assert result["低め"] == pytest.approx(0.02)
    assert result["ふつう"] == pytest.approx(0.03)
    assert result["高め"] == pytest.approx(0.04)


def test_item_median_rates():
    """費目別の上昇率の中央値を確認する。"""
    rates = pd.DataFrame({
        "総合": [0.01, 0.02, 0.03],
        "食料": [0.02, 0.04, 0.06],
        "住居": [0.01, 0.02, 0.03],
    })

    result = item_median_rates(rates)

    assert result["食料"] == pytest.approx(0.04)
    assert result["住居"] == pytest.approx(0.02)
    assert "総合" not in result.index


def test_personal_inflation_rate():
    """個人の物価上昇率の加重平均を確認する。"""
    share = pd.Series({
        "食料": 0.5,
        "住居": 0.3,
        "光熱・水道": 0.2,
    })

    rates = pd.Series({
        "食料": 0.0156,
        "住居": 0.0059,
        "光熱・水道": 0.0251,
    })

    rate, detail = personal_inflation_rate(share, rates)

    assert rate == pytest.approx(0.01459)
    assert detail["支出割合"].sum() == pytest.approx(1.0)
    assert detail["影響（割合×上昇率）"].sum() == pytest.approx(rate)


def test_personal_inflation_rate_empty():
    """支出データがない場合の処理を確認する。"""
    share = pd.Series(dtype=float)
    rates = pd.Series({"食料": 0.02})

    rate, detail = personal_inflation_rate(share, rates)

    assert pd.isna(rate)
    assert detail.empty

# ---- グラフの関数（担当Aが追加：グラフを src/chart_style.py の規格にそろえたため） ----

def test_plot_yoy_rates_returns_chart():
    """前年同月比の折れ線は Altair のグラフを返し、費目ごとに色を分ける。"""
    import altair as alt

    from src.cpi import plot_yoy_rates

    table = pd.DataFrame(
        {"総合": [1.0, 2.5, float("nan")], "食料": [3.0, -0.5, 4.2]},
        index=pd.to_datetime(["2026-08", "2026-09", "2026-10"]),
    )
    chart = plot_yoy_rates(table)
    assert isinstance(chart, alt.LayerChart)
    spec = chart.to_dict()
    line = [layer for layer in spec["layer"] if layer["mark"]["type"] == "line"][0]
    assert line["encoding"]["color"]["scale"]["domain"] == ["総合", "食料"]


def test_plot_yoy_rates_empty():
    """データがなくても落ちない。"""
    import altair as alt

    from src.cpi import plot_yoy_rates

    empty = pd.DataFrame(index=pd.DatetimeIndex([], name="年月"), columns=["総合"], dtype=float)
    assert isinstance(plot_yoy_rates(empty), alt.LayerChart)
    plot_yoy_rates(empty).to_dict()


def test_plot_inflation_impact_colors_and_order():
    """影響の横棒は大きい順に並び、プラスは赤、0以下は緑にする。"""
    import altair as alt

    from src.chart_style import COLOR_MINUS, COLOR_PLUS
    from src.cpi import plot_inflation_impact

    impact = pd.Series({"住居": 0.10, "食料": 0.45, "交通・通信": -0.05})
    chart = plot_inflation_impact(impact)
    assert isinstance(chart, alt.LayerChart)
    spec = chart.to_dict()
    bar = [layer for layer in spec["layer"] if layer["mark"]["type"] == "bar"][0]
    assert bar["encoding"]["y"]["sort"] == ["食料", "住居", "交通・通信"]
    color = bar["encoding"]["color"]
    assert color["condition"]["value"] == COLOR_MINUS
    assert color["value"] == COLOR_PLUS


def test_plot_inflation_impact_empty():
    """データがなくても落ちない。"""
    import altair as alt

    from src.cpi import plot_inflation_impact

    chart = plot_inflation_impact(pd.Series(dtype=float))
    assert isinstance(chart, alt.LayerChart)
    chart.to_dict()
