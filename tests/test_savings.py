"""貯金・投資の試算（src/savings.py と app_pages/savings.py）のテスト（担当：メンバーA）。

実行：プロジェクトのルートで  pytest

- 計算の関数：答えが分かる簡単な値で確かめる
- データの取得：yfinance の部分（_fetch_from_yahoo）を monkeypatch で差し替え、ネットにつながずに
  「保存済みを使う／取り直す／古いのを使う／どちらもない」を確かめる
- 画面（AppTest）：AppTest は同じプロセスで画面を動かすので、monkeypatch の差し替えが画面にも効く。
  load_market_data は @st.cache_data で結果を覚えているので、前のテストの結果が残らないように
  テストの前後で st.cache_data.clear() を呼ぶ
"""

import os
import time

import altair as alt
import numpy as np
import pandas as pd
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from src import savings as sv
from src.constants import ROOT_DIR
from src.state import (
    KEY_SAV_INFLATION,
    KEY_SAV_MONTHLY,
    KEY_SAV_YEARS,
    WIDGET_SAV_FUND,
    WIDGET_SAV_INFLATION,
    WIDGET_SAV_MANUAL_PCT,
    WIDGET_SAV_MONTHLY,
    WIDGET_SAV_YEARS,
)

MAIN_PATH = ROOT_DIR / "main.py"
SAVINGS_PAGE = "app_pages/savings.py"


# ---------------------------------------------------------------------
# テスト用のデータ
# ---------------------------------------------------------------------

def make_daily(years: int = 12, start_price: float = 100.0, annual_growth: float = 0.05) -> pd.DataFrame:
    """load_price_data と同じ形の、偽の日次データを作る（平日だけ、毎日少しずつ上がる）。"""
    index = pd.bdate_range(end="2026-10-30", periods=years * 260, name="date")
    t = np.arange(len(index)) / 260                    # 経過年数
    price = start_price * (1 + annual_growth) ** t     # 価格 = 最初の価格 × (1 + 年率)^経過年数
    return pd.DataFrame({"close_price": price, "close_total": price, "dividend": 0.0}, index=index)


def fake_fetch(ticker: str, years: int) -> pd.DataFrame:
    """_fetch_from_yahoo の代わり（通信せずに偽のデータを返す。ドル円は150円で一定）。"""
    if ticker == sv.FX_TICKER:
        df = make_daily(annual_growth=0.0, start_price=150.0)
        return df
    return make_daily()


# 偽の年ごとの物価上昇率（25%・50%・75%分位点が 1%・2%・3% になる）
FAKE_CPI_RATES = pd.Series([0.0, 0.01, 0.02, 0.03, 0.04], index=[2021, 2022, 2023, 2024, 2025])


@pytest.fixture(autouse=True)
def fake_estat(monkeypatch):
    """全部のテストで e-Stat に通信しないようにする（アプリケーションIDがあることにして、偽の物価上昇率を返す）。

    物価上昇率の3パターンは 低め1%・ふつう2%・高め3% になる。
    IDがないときや取得に失敗するときのテストでは、テストの中でもう一度差し替える。
    """
    monkeypatch.setattr(sv, "get_secret", lambda name: "dummy-app-id")
    monkeypatch.setattr(sv, "_fetch_cpi_total_rates", lambda app_id: FAKE_CPI_RATES)


def failing_fetch(ticker: str, years: int) -> pd.DataFrame:
    """_fetch_from_yahoo の代わり（いつも取得に失敗する）。"""
    raise ConnectionError("テスト：取得できない")


# ---------------------------------------------------------------------
# 計算の関数
# ---------------------------------------------------------------------

def test_zero_rate_balance_equals_principal():
    """年率0%なら、残高は元本（積立額 × 月数）と同じ。"""
    sim = sv.simulate_savings(10_000, 0.0, 3)
    assert len(sim) == 36
    assert sim["principal"].iloc[-1] == 360_000
    assert np.allclose(sim["balance"], sim["principal"])


def test_monthly_rate_compounds_to_annual_rate():
    """月利を12回複利にすると年率に戻る：(1 + 月利)^12 − 1 = 年率。"""
    for annual in [0.005, 0.05, -0.05]:
        r = sv.monthly_rate(annual)
        assert (1 + r) ** 12 - 1 == pytest.approx(annual)


def test_simulate_savings_first_month():
    """1か月目の残高 = 積立額 × (1 + 月利)（月初に積み立てて1か月分の利息が付く）。"""
    sim = sv.simulate_savings(10_000, 0.12, 1)
    assert sim["balance"].iloc[0] == pytest.approx(10_000 * (1 + sv.monthly_rate(0.12)))


def test_to_real_value():
    """実質 = 名目 ÷ (1 + 物価上昇率)^経過年数。物価上昇率0%なら名目のまま。"""
    assert sv.to_real_value(1_000_000, 10, 0.0) == pytest.approx(1_000_000)
    assert sv.to_real_value(1_000_000, 10, 0.02) == pytest.approx(1_000_000 / 1.02 ** 10)
    assert sv.to_real_value(1_000_000, 1, -0.05) == pytest.approx(1_000_000 / 0.95)


def test_calc_cagr_doubling_in_one_year():
    """1年でちょうど2倍になる系列の年率は100%。"""
    series = pd.Series([100.0, 200.0], index=pd.to_datetime(["2021-01-01", "2022-01-01"]))
    # calc_cagr は1年を365.25日として数えるので、365日だとほんの少し（0.1%ほど）ずれる
    assert sv.calc_cagr(series) == pytest.approx(1.0, abs=0.01)


def test_backtest_constant_price_value_equals_principal():
    """値段がずっと同じなら、評価額は元本と同じで、元本割れもしない。"""
    prices = pd.Series(1_000.0, index=pd.date_range("2020-01-31", periods=24, freq="ME"))
    bt = sv.backtest_dca(prices, 10_000)
    assert len(bt) == 23   # 最初の月は「前の月末の価格」がないので買わない
    assert np.allclose(bt["value"], bt["principal"])
    assert not bt["below_principal"].any()
    summary = sv.summarize_backtest(bt)
    assert summary["below_months"] == 0
    assert summary["multiple"] == pytest.approx(1.0)


def test_below_principal_periods():
    """元本割れが続いた期間をまとめて返す。"""
    prices = pd.Series([100, 100, 50, 50, 200, 50], index=pd.date_range("2020-01-31", periods=6, freq="ME"),
                       dtype=float)
    bt = sv.backtest_dca(prices, 1_000)
    periods = sv.below_principal_periods(bt)
    assert [(s.strftime("%Y-%m"), e.strftime("%Y-%m")) for s, e in periods] == [
        ("2020-03", "2020-04"),
        ("2020-06", "2020-06"),
    ]


def test_build_and_summarize_simulation():
    """まとめの関数は、最後の月の元本・金額・実質の価値と、元本との差を返す。"""
    sim = sv.build_simulation(10_000, 0.0, 0.0, 10, {"ふつう": 0.02})
    s = sv.summarize_simulation(sim, "ふつう")
    assert s["principal"] == 1_200_000
    assert s["saving"] == pytest.approx(1_200_000)
    assert s["saving_real"] == pytest.approx(1_200_000 / 1.02 ** 10)
    assert s["saving_diff"] == pytest.approx(0)   # 金利0%なら金額は元本と同じ
    assert s["saving_real_diff"] < 0   # 金利0%・物価上昇2%なら実質の価値は元本を下回る
    assert s["invest_real_diff"] == pytest.approx(s["invest_real"] - s["principal"])
    # 元本の実質の価値（金利0%で置いておいた場合）は、金利0%の貯金の実質の価値と同じ
    assert s["principal_real"] == pytest.approx(s["saving_real"])
    assert s["principal_real_diff"] == pytest.approx(s["principal_real"] - s["principal"])


def test_plot_simulation_returns_chart():
    """推移のグラフは Altair のグラフ。5本の線（元本・貯金・投資の金額と実質の価値）の色と線の種類が決まりどおり。"""
    sim = sv.build_simulation(10_000, 0.005, 0.05, 10, {"ふつう": 0.02})
    chart = sv.plot_simulation(sim, "ふつう", 0.02, 10, 10_000, 0.005, 0.05)
    assert isinstance(chart, alt.LayerChart)
    lines, hover = chart.to_dict()["layer"]
    color = lines["encoding"]["color"]["scale"]
    dash = lines["encoding"]["strokeDash"]["scale"]
    assert color["domain"][-1] == "元本（積立額の累計）"
    assert color["range"] == [sv.COLOR_SAVING, sv.COLOR_INVEST, sv.COLOR_SAVING, sv.COLOR_INVEST, sv.COLOR_PRINCIPAL]
    assert dash["range"] == [sv.DASH_SOLID, sv.DASH_SOLID, sv.DASH_REAL, sv.DASH_REAL, sv.DASH_PRINCIPAL]
    assert lines["encoding"]["x"]["title"] == "経過年数（年）"
    assert lines["encoding"]["y"]["title"] == "金額（円）"
    # マウスを乗せると、年と5本の金額が出る
    assert len(hover["encoding"]["tooltip"]) == 6


def test_plot_backtest_returns_two_rows():
    """過去の値動きのグラフは上下2段（横軸の範囲は同じ）で、元本割れの時期を赤くぬる長方形がある。"""
    idx = pd.date_range("2020-01-31", periods=24, freq="ME")
    prices = pd.Series([100] * 6 + [60] * 6 + [150] * 12, index=idx, dtype=float)
    bt = sv.backtest_dca(prices, 10_000)
    chart = sv.plot_backtest(bt, "テスト", 10_000)
    assert isinstance(chart.top, alt.LayerChart) and isinstance(chart.bottom, alt.LayerChart)
    top, bottom = chart.top.to_dict(), chart.bottom.to_dict()
    # 上下で横軸（月）の範囲がそろっている
    assert top["layer"][1]["encoding"]["x"]["scale"] == bottom["layer"][2]["encoding"]["x"]["scale"]
    assert top["layer"][0]["mark"]["type"] == "rect"        # 元本割れの時期
    assert bottom["layer"][1]["mark"]["type"] == "area"      # 損益率のマイナスの部分
    assert bottom["layer"][2]["encoding"]["y"]["field"] == "損益率"


def test_invest_rate_options_and_resolve():
    """年率の選択肢は配当込み・円換算。データが足りない期間は入らず、そのときは手入力の値を使う。"""
    monthly = sv.to_monthly_jpy(make_daily(years=7), make_daily(years=7, annual_growth=0.0), "USD")
    table = sv.cagr_table(monthly)
    options = sv.invest_rate_options(table)
    assert list(options) == [sv.RATE_FULL, sv.RATE_5Y]   # 7年分なので直近10年はない
    assert options[sv.RATE_FULL]["rate"] == pytest.approx(0.05, abs=0.005)
    assert sv.resolve_invest_rate(sv.RATE_FULL, 0.03, options) == options[sv.RATE_FULL]["rate"]
    assert sv.resolve_invest_rate(sv.RATE_10Y, 0.03, options) == 0.03
    assert sv.resolve_invest_rate(sv.RATE_MANUAL, 0.03, options) == 0.03
    assert sv.resolve_invest_rate(sv.RATE_FULL, 0.03, {}) == 0.03


# ---------------------------------------------------------------------
# データの取得（load_price_data）
# ---------------------------------------------------------------------

def write_cache(cache_dir, ticker: str, age_days: float) -> None:
    """保存済みのCSVを作り、更新日時を age_days 日前にする。"""
    path = sv.cache_path(ticker, cache_dir=cache_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    make_daily(years=3).to_csv(path)
    old = time.time() - age_days * 24 * 60 * 60
    os.utime(path, (old, old))


def test_load_uses_fresh_cache(tmp_path, monkeypatch):
    """30日以内の保存済みデータがあれば、取得せずにそれを使う。"""
    monkeypatch.setattr(sv, "_fetch_from_yahoo", failing_fetch)
    write_cache(tmp_path, "ACWI", age_days=1)
    result = sv.load_price_data("ACWI", cache_dir=tmp_path)
    assert result.status == sv.STATUS_CACHED
    assert len(result.df) == 3 * 260


def test_load_refetches_old_cache(tmp_path, monkeypatch):
    """30日を過ぎていたら取り直して保存し直す。"""
    monkeypatch.setattr(sv, "_fetch_from_yahoo", fake_fetch)
    write_cache(tmp_path, "ACWI", age_days=40)
    result = sv.load_price_data("ACWI", cache_dir=tmp_path)
    assert result.status == sv.STATUS_FETCHED
    assert len(result.df) == 12 * 260
    saved = pd.read_csv(sv.cache_path("ACWI", cache_dir=tmp_path), index_col="date", parse_dates=True)
    assert len(saved) == 12 * 260


def test_load_uses_stale_cache_when_fetch_fails(tmp_path, monkeypatch):
    """取り直せなければ、古い保存済みのデータを使う。"""
    monkeypatch.setattr(sv, "_fetch_from_yahoo", failing_fetch)
    write_cache(tmp_path, "ACWI", age_days=40)
    result = sv.load_price_data("ACWI", cache_dir=tmp_path)
    assert result.status == sv.STATUS_STALE
    assert result.df is not None


def test_load_none_when_no_cache_and_fetch_fails(tmp_path, monkeypatch):
    """保存済みのデータもなく取得もできなければ、None を返す（例外にしない）。"""
    monkeypatch.setattr(sv, "_fetch_from_yahoo", failing_fetch)
    result = sv.load_price_data("ACWI", cache_dir=tmp_path)
    assert result.status == sv.STATUS_NONE
    assert result.df is None


def test_load_creates_cache_dir(tmp_path, monkeypatch):
    """保存するフォルダがなければ作る。"""
    monkeypatch.setattr(sv, "_fetch_from_yahoo", fake_fetch)
    cache_dir = tmp_path / "new_cache"
    result = sv.load_price_data("JPY=X", cache_dir=cache_dir)
    assert result.status == sv.STATUS_FETCHED
    assert (cache_dir / "JPY_X_20y.csv").exists()


# ---------------------------------------------------------------------
# 画面（AppTest）
# ---------------------------------------------------------------------

@pytest.fixture
def clear_cache():
    """テストの前後で st.cache_data を空にする（ほかのテストの結果を使わない・残さない）。"""
    st.cache_data.clear()
    yield
    st.cache_data.clear()


# ---------------------------------------------------------------------
# 物価上昇率の3パターン（load_inflation_patterns）
# ---------------------------------------------------------------------

def test_inflation_patterns_from_estat(clear_cache):
    """取得できるとき：年ごとの物価上昇率の 25%・50%・75% 分位点が 低め・ふつう・高め になる。"""
    result = sv.load_inflation_patterns()
    assert result["status"] == sv.INFLATION_FETCHED
    assert list(result["patterns"]) == list(sv.INFLATION_PATTERNS)   # 名前と順番は予備の値と同じ
    assert result["patterns"]["低め"] == pytest.approx(0.01)
    assert result["patterns"]["ふつう"] == pytest.approx(0.02)
    assert result["patterns"]["高め"] == pytest.approx(0.03)
    assert result["years"] == (2021, 2025)


def test_inflation_patterns_no_key(monkeypatch, clear_cache):
    """アプリケーションIDがないとき：予備の値（INFLATION_PATTERNS）を使い、e-Stat には取りに行かない。"""
    monkeypatch.setattr(sv, "get_secret", lambda name: "")

    def must_not_fetch(app_id):
        raise AssertionError("IDがないのに取得しようとした")

    monkeypatch.setattr(sv, "_fetch_cpi_total_rates", must_not_fetch)
    result = sv.load_inflation_patterns()
    assert result["status"] == sv.INFLATION_NO_KEY
    assert result["patterns"] == sv.INFLATION_PATTERNS
    assert result["years"] is None


@pytest.mark.parametrize("fetch", [
    lambda app_id: (_ for _ in ()).throw(RuntimeError("e-Stat APIエラー")),   # 取得に失敗する
    lambda app_id: pd.Series(dtype=float),                                    # データが空
])
def test_inflation_patterns_fetch_fails(monkeypatch, clear_cache, fetch):
    """取得できない・データが空のとき：例外を出さず、予備の値を使う。"""
    monkeypatch.setattr(sv, "_fetch_cpi_total_rates", fetch)
    result = sv.load_inflation_patterns()
    assert result["status"] == sv.INFLATION_FAILED
    assert result["patterns"] == sv.INFLATION_PATTERNS


def open_savings_page() -> AppTest:
    """main.py を動かし、貯金・投資の試算の画面を開いた AppTest を返す。"""
    at = AppTest.from_file(str(MAIN_PATH), default_timeout=60)
    at.run()
    at.switch_page(SAVINGS_PAGE).run()
    return at


def test_page_normal(tmp_path, monkeypatch, clear_cache):
    """データを取得できるとき：例外が出ず、metric とグラフと注意書きが出る。"""
    monkeypatch.setattr(sv, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(sv, "_fetch_from_yahoo", fake_fetch)
    at = open_savings_page()
    assert not at.exception
    assert at.title[0].value == "貯金・投資の試算"
    assert len(at.metric) == 6
    assert at.metric[0].value == "2,400,000円"   # 初期値：1万円 × 12か月 × 20年
    # 一番伝えたい数字：結果の見出しのすぐ下に、実質の価値で貯金と投資を比べた大きな字（元本より減ると赤、増えると緑）
    headings = [h.value for h in at.subheader]
    result = headings.index("20年後の結果（試算）")
    assert headings[result + 1].startswith("貯金 ") and ":red[−" in headings[result + 1]
    assert headings[result + 2].startswith("投資 ") and ":green[+" in headings[result + 2]
    # 6つの枠は「くわしい数字」の折りたたみに入れる
    assert any(e.label.startswith("くわしい数字") for e in at.expander)
    # 並びは 上の行：元本・貯金・投資の金額、下の行：元本・貯金・投資の実質の価値
    # 元本以外の5つには元本との差（delta）が出る。元本と貯金の実質の価値は元本を下回る（金利0.5% < 物価上昇2%）
    assert at.metric[0].delta in (None, "")
    assert all(m.delta for m in at.metric[1:])
    assert at.metric[3].delta.startswith("-")
    assert at.metric[4].delta.startswith("-")
    assert at.metric[4].delta.endswith("%）")   # 元本に対する割合も出る（例：-701,214円（-29.2%））
    # 実質の価値が元本を下回るか上回るかを色付きのバッジ（st.badge は markdown として出る）で示す
    badges = [m.value for m in at.markdown if "-badge[" in m.value]
    assert any(b.startswith(":red-badge[") and "目減り" in b for b in badges)
    assert any(b.startswith(":green-badge[") and "増える" in b for b in badges)
    assert not at.error and not at.warning
    assert at.radio[0].options[0].startswith("全期間（")
    captions = " ".join(c.value for c in at.caption)
    assert "投資の結果は保証されず" in captions
    assert "出典：Yahoo! Finance" in captions


def test_page_stale_cache_shows_warning(tmp_path, monkeypatch, clear_cache):
    """取得できず古い保存済みのデータを使うとき：st.warning で何年何月時点かを出す。"""
    monkeypatch.setattr(sv, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(sv, "_fetch_from_yahoo", failing_fetch)
    write_cache(tmp_path, "ACWI", age_days=40)
    write_cache(tmp_path, "JPY=X", age_days=40)
    at = open_savings_page()
    assert not at.exception
    assert "2026年10月 時点" in at.warning[0].value
    assert len(at.metric) == 6


def test_page_without_data_uses_manual_rate(tmp_path, monkeypatch, clear_cache):
    """取得できず保存済みもないとき：st.error と手入力の欄が出て、試算は表示される。"""
    monkeypatch.setattr(sv, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(sv, "_fetch_from_yahoo", failing_fetch)
    at = open_savings_page()
    assert not at.exception
    assert "値動きのデータを取得できず" in at.error[0].value
    assert len(at.radio) == 0
    assert at.number_input(key=WIDGET_SAV_MANUAL_PCT).value == sv.DEFAULT_MANUAL_RATE_PCT
    assert len(at.metric) == 6
    assert "投資の金額（年5.0%）" in [m.label for m in at.metric]
    # 折りたたみの中は「表示できません」の案内
    assert all("表示できません" in i.value for i in at.info)
    assert len(at.info) == 2


def retry_buttons(at: AppTest) -> list:
    """画面にある「もう一度取得する」ボタンを返す。"""
    return [b for b in at.button if b.label == "もう一度取得する"]


def test_retry_button_refetches_after_failure(tmp_path, monkeypatch, clear_cache):
    """取得に失敗したら st.error とボタンが出て、取得できるようにしてから押すと取り直して年率の選択肢が出る。"""
    monkeypatch.setattr(sv, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(sv, "_fetch_from_yahoo", failing_fetch)
    at = open_savings_page()
    assert not at.exception
    assert "もう一度取得する" in at.error[0].value
    assert len(retry_buttons(at)) == 1
    assert len(at.radio) == 0

    # 取得できる状態に差し替える。ボタンを押さないと、覚えた失敗の結果がそのまま使われる
    monkeypatch.setattr(sv, "_fetch_from_yahoo", fake_fetch)
    at.run()
    assert len(at.error) == 1 and len(at.radio) == 0

    retry_buttons(at)[0].click().run()
    assert not at.exception
    assert not at.error and not at.warning
    assert at.radio[0].options[0].startswith("全期間（")
    assert len(retry_buttons(at)) == 0


def test_retry_button_shown_with_stale_data(tmp_path, monkeypatch, clear_cache):
    """古い保存済みのデータを使うとき（st.warning）も、ボタンが出る。"""
    monkeypatch.setattr(sv, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(sv, "_fetch_from_yahoo", failing_fetch)
    write_cache(tmp_path, "ACWI", age_days=40)
    write_cache(tmp_path, "JPY=X", age_days=40)
    at = open_savings_page()
    assert len(at.warning) == 1
    assert len(retry_buttons(at)) == 1


def test_no_retry_button_when_data_available(tmp_path, monkeypatch, clear_cache):
    """データが取れているときは、ボタンを出さない。"""
    monkeypatch.setattr(sv, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(sv, "_fetch_from_yahoo", fake_fetch)
    at = open_savings_page()
    assert not at.exception
    assert len(retry_buttons(at)) == 0


def test_inputs_kept_after_page_switch(tmp_path, monkeypatch, clear_cache):
    """入力を変えて別の画面に移り、戻っても値が残っていて、結果にも反映される。"""
    monkeypatch.setattr(sv, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(sv, "_fetch_from_yahoo", fake_fetch)
    at = open_savings_page()
    at.number_input(key=WIDGET_SAV_MONTHLY).set_value(30_000).run()
    at.number_input(key=WIDGET_SAV_YEARS).set_value(10).run()
    at.segmented_control(key=WIDGET_SAV_INFLATION).set_value("高め").run()
    at.switch_page("app_pages/guide.py").run()
    at.switch_page(SAVINGS_PAGE).run()
    assert not at.exception
    assert at.session_state[KEY_SAV_MONTHLY] == 30_000
    assert at.session_state[KEY_SAV_YEARS] == 10
    assert at.session_state[KEY_SAV_INFLATION] == "高め"
    assert at.number_input(key=WIDGET_SAV_MONTHLY).value == 30_000
    assert at.number_input(key=WIDGET_SAV_YEARS).value == 10
    assert at.metric[0].value == "3,600,000円"   # 3万円 × 12か月 × 10年


def test_manual_rate_input_appears_when_selected(tmp_path, monkeypatch, clear_cache):
    """投資の年率で「自分で入力」を選んだときだけ、手入力の欄が出る。"""
    monkeypatch.setattr(sv, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(sv, "_fetch_from_yahoo", fake_fetch)
    at = open_savings_page()
    assert len(at.number_input) == 3   # 積立額・期間・預金金利だけ
    at.radio[0].set_value(sv.RATE_MANUAL).run()
    assert not at.exception
    assert at.number_input(key=WIDGET_SAV_MANUAL_PCT).value == sv.DEFAULT_MANUAL_RATE_PCT


def test_load_market_data_jpy_fund_skips_fx(tmp_path, monkeypatch, clear_cache):
    """円建ての指数（日経平均）は換算しないので、ドル円を読まない（fx は 1）。"""
    monkeypatch.setattr(sv, "CACHE_DIR", tmp_path)
    fetched = []

    def recording_fetch(ticker: str, years: int) -> pd.DataFrame:
        fetched.append(ticker)
        return fake_fetch(ticker, years)

    monkeypatch.setattr(sv, "_fetch_from_yahoo", recording_fetch)
    market = sv.load_market_data(sv.FUND_NIKKEI)
    assert market["status"] == sv.STATUS_FETCHED
    assert fetched == [sv.FUNDS[sv.FUND_NIKKEI]["ticker"]]
    assert (market["monthly"]["fx"] == 1.0).all()


def test_page_switch_fund(tmp_path, monkeypatch, clear_cache):
    """投資先を切り替えると、年率の見出しと出典が変わり、画面を切り替えても選んだ投資先が残る。"""
    monkeypatch.setattr(sv, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(sv, "_fetch_from_yahoo", fake_fetch)
    at = open_savings_page()
    assert at.segmented_control(key=WIDGET_SAV_FUND).value == sv.DEFAULT_FUND
    at.segmented_control(key=WIDGET_SAV_FUND).set_value(sv.FUND_NIKKEI).run()
    assert not at.exception
    assert sv.FUND_NIKKEI in at.radio[0].label
    captions = " ".join(c.value for c in at.caption)
    assert "^N225" in captions and "JPY=X" not in captions
    at.switch_page("app_pages/guide.py").run()
    at.switch_page(SAVINGS_PAGE).run()
    assert at.segmented_control(key=WIDGET_SAV_FUND).value == sv.FUND_NIKKEI
    at.segmented_control(key=WIDGET_SAV_FUND).set_value(sv.FUND_SP500).run()
    assert not at.exception
    assert "SPY" in " ".join(c.value for c in at.caption)


def test_page_inflation_from_estat(tmp_path, monkeypatch, clear_cache):
    """物価上昇率を e-Stat から計算できたとき：3パターンの値と期間・出典が出て、警告は出ない。"""
    monkeypatch.setattr(sv, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(sv, "_fetch_from_yahoo", fake_fetch)
    at = open_savings_page()
    assert not at.exception
    assert not at.warning
    captions = " ".join(c.value for c in at.caption)
    assert "2021〜2025年" in captions
    assert "e-Stat" in captions


def test_page_inflation_no_key_shows_warning(tmp_path, monkeypatch, clear_cache):
    """アプリケーションIDがないとき：止まらずに予備の値で試算し、警告と取り直しのボタンを出す。"""
    monkeypatch.setattr(sv, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(sv, "_fetch_from_yahoo", fake_fetch)
    monkeypatch.setattr(sv, "get_secret", lambda name: "")
    at = open_savings_page()
    assert not at.exception
    assert "アプリケーションIDが設定されていない" in at.warning[0].value
    assert len(at.metric) == 6
    assert any(b.label == "物価のデータをもう一度取得する" for b in at.button)
