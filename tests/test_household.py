"""世帯人数の変化（src/household.py）の計算のテスト。

実行：プロジェクトのルートで  pytest
"""

import math

import altair as alt
import pandas as pd
import pytest

from src.constants import COL_CATEGORY
from src.household import (
    CHILD_STAGE_MONTHLY_COSTS,
    DEFAULT_ADULT_MULTIPLIERS,
    PET_MONTHLY_COSTS,
    calculate_household_forecast,
    get_child_stage_options,
    plot_household_comparison,
)

# 今の費目別の月平均（教育は0円にして、0円の費目の扱いも確かめる）
CURRENT = pd.Series({"食料": 40000, "住居": 60000, "教育": 0, "交通・通信": 10000})


def forecast(**kwargs):
    """変えたい条件だけ指定して試算する（ほかは変化なし・物価上昇なし）。"""
    params = dict(
        current_monthly=CURRENT,
        current_adults=1,
        target_adults=1,
        child_stages=[],
        dog_count=0,
        cat_count=0,
        years_ahead=5,
        annual_inflation_rate=0.0,
        # e-Stat に取りに行かないよう、予備の目安係数を渡す
        adult_multipliers=DEFAULT_ADULT_MULTIPLIERS,
    )
    params.update(kwargs)
    df, col = calculate_household_forecast(**params)
    return df.set_index(COL_CATEGORY), col


def test_no_change_keeps_current_amounts():
    """家族構成も物価も変わらなければ、今と同じ金額になる。"""
    df, col = forecast()
    assert col == "5年後の試算"
    assert (df[col] == CURRENT.astype(float)).all()
    assert (df["増減額"] == 0).all()


def test_adult_multiplier():
    """大人が1人→2人になると、費目ごとの倍率を掛けた金額になる。"""
    df, col = forecast(target_adults=2)
    assert df.loc["食料", col] == pytest.approx(40000 * DEFAULT_ADULT_MULTIPLIERS["食料"][2])
    assert df.loc["住居", col] == pytest.approx(60000 * DEFAULT_ADULT_MULTIPLIERS["住居"][2])


def test_adults_out_of_range_are_clipped():
    """大人の人数は1〜4人に収める（0人や5人でもエラーにならない）。"""
    df_low, col = forecast(current_adults=0, target_adults=1)
    assert df_low.loc["食料", col] == pytest.approx(40000)
    df_high, col = forecast(current_adults=1, target_adults=5)
    assert df_high.loc["食料", col] == pytest.approx(40000 * DEFAULT_ADULT_MULTIPLIERS["食料"][4])


def test_child_and_pet_addons():
    """子供と犬・猫の分は、目安の金額を人数・匹数分だけ足す。"""
    stage = "小学校（公立）"
    df, col = forecast(child_stages=[stage, stage], dog_count=1, cat_count=2)
    food = (
        40000
        + CHILD_STAGE_MONTHLY_COSTS[stage]["食料"] * 2
        + PET_MONTHLY_COSTS["dog"]["食料"]
        + PET_MONTHLY_COSTS["cat"]["食料"] * 2
    )
    assert df.loc["食料", col] == pytest.approx(food)
    # 教育は今0円なので、増減率は計算できない（NaN）
    assert df.loc["教育", col] == pytest.approx(CHILD_STAGE_MONTHLY_COSTS[stage]["教育"] * 2)
    assert math.isnan(df.loc["教育", "増減率"])


def test_inflation_is_compounded():
    """物価上昇率は経過年数分を複利で掛ける。"""
    df, col = forecast(years_ahead=10, annual_inflation_rate=0.02)
    assert df.loc["住居", col] == pytest.approx(60000 * 1.02**10)


def test_zero_category_without_change_is_zero_percent():
    """0円の費目が0円のままなら、増減率は0%。"""
    df, _ = forecast()
    assert df.loc["教育", "増減率"] == 0.0


def test_all_stages_can_be_used():
    """選択肢にあるライフステージは、どれを選んでも試算できる。"""
    df, col = forecast(child_stages=get_child_stage_options())
    assert df[col].notna().all()


def test_plot_returns_chart():
    """グラフの関数は Altair のグラフを返す。費目ごとに今と試算を並べ、試算は大人・子供・犬・猫の分を積み上げる。"""
    df, col = calculate_household_forecast(
        CURRENT, 1, 2, ["赤ちゃん期（0〜2歳）"], 1, 1, 5, 0.02,
        adult_multipliers=DEFAULT_ADULT_MULTIPLIERS,
    )
    chart = plot_household_comparison(df, col)
    assert isinstance(chart, alt.Chart)
    spec = chart.to_dict()
    assert spec["mark"]["type"] == "bar"
    assert spec["encoding"]["xOffset"]["field"] == "時点"
    assert spec["encoding"]["color"]["scale"]["domain"] == [
        "今", f"{col}（大人の分）", f"{col}（子供の分）", f"{col}（犬・猫の分）",
    ]
    # 試算の棒の内訳を足すと、試算の合計になる（円未満の四捨五入のずれは費目ごとに1円まで）
    rows = pd.DataFrame(next(iter(spec["datasets"].values())))
    future = rows[rows["時点"] == col].groupby(COL_CATEGORY)["金額"].sum()
    expected = df.set_index(COL_CATEGORY)[col]
    for category, total in future.items():
        assert abs(total - expected[category]) <= 2


def test_plot_handles_zero_and_no_change():
    """0円の費目や、家族構成が変わらないときもグラフを作れる。"""
    df, col = calculate_household_forecast(CURRENT, 1, 1, [], 0, 0, 1, 0.0,
                                            adult_multipliers=DEFAULT_ADULT_MULTIPLIERS)
    assert isinstance(plot_household_comparison(df, col), alt.Chart)


def test_plot_shows_all_category_labels():
    """x軸の費目名を間引かない（labelOverlap=False）。間引くと10個のうち5個しか出ないため。"""
    df, col = calculate_household_forecast(CURRENT, 1, 2, [], 0, 0, 5, 0.02,
                                            adult_multipliers=DEFAULT_ADULT_MULTIPLIERS)
    axis = plot_household_comparison(df, col).to_dict()["encoding"]["x"]["axis"]
    assert axis["labelOverlap"] is False
