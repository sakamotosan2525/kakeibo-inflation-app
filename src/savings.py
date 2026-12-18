"""貯金・投資の計算とグラフ（担当：メンバーA）。

移す元のノートブック：notebooks/02_savings_investment_simulation.ipynb
使う画面：app_pages/savings.py（後で app_pages/home.py でも使う）

このファイルの中身
1. 定数（銘柄、試算の初期値、入力できる範囲）
2. データの取得：load_price_data、load_market_data（yfinance → data/cache/ に保存）、
   load_inflation_patterns（物価上昇率の3パターン。e-Stat の消費者物価指数から B の src/cpi.py で計算）
3. 計算：to_monthly_jpy、calc_cagr、cagr_table、invest_rate_options、resolve_invest_rate、
   monthly_rate、simulate_savings、to_real_value、build_simulation、summarize_simulation、
   backtest_dca、below_principal_periods、summarize_backtest
4. グラフ：plot_simulation、plot_backtest（Altair のグラフを返す。色・字の大きさ・数字の書き方は src/chart_style.py）

ノートブックから移さなかったもの：save_fig（PNGの保存はしない）、plot_price_and_dividend、
plot_scenarios、average_monthly_surplus（アプリでは使わない）、get_currency（通信が必要なので、
銘柄ごとの通貨は定数 FUNDS に書いた）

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

import time
from pathlib import Path
from typing import NamedTuple

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st
import yfinance as yf

from src.chart_style import CATEGORY_COLORS, COLOR_MINUS, COLOR_TEXT, FORMAT_YEN, style_chart, yen_title
from src.constants import CACHE_DIR, INFLATION_PATTERNS
from src.cpi import CPI_STATS_DATA_ID, fetch_estat, make_cpi_table, scenario_rates, yearly_rate_table
from src.settings import ESTAT_APP_ID, get_secret

# =====================================================================
# 1. 定数
# =====================================================================

# ---- 投資先（指数）の選択肢 ----
# 個別の銘柄は選べないようにする（助言に見えやすく、過去の年率も当てにならないため。
# 個別の銘柄を試したいときは「自分で入力」で年率を入れてもらう）
FUND_ACWI = "全世界株式（オルカン）"
FUND_SP500 = "米国株式（S&P500）"
FUND_NIKKEI = "日本株式（日経平均）"
# 名前 → ticker（Yahoo! Finance の銘柄コード）、currency（通貨。ノートブックの get_currency の代わり）、
#         has_dividend（配当込みの値があるか）、source（出典に書く説明）
FUNDS = {
    FUND_ACWI: {
        "ticker": "ACWI", "currency": "USD", "has_dividend": True,
        # オルカン（eMAXIS Slim 全世界株式）と同じ MSCI ACWI 指数に連動するETFで代わりに計算する
        "source": "ACWI（iシェアーズ MSCI ACWI ETF、ドル建て。オルカンと同じ MSCI ACWI 指数に連動）",
    },
    FUND_SP500: {
        "ticker": "SPY", "currency": "USD", "has_dividend": True,
        "source": "SPY（SPDR S&P500 ETF、ドル建て）",
    },
    FUND_NIKKEI: {
        # 日本のETF（1321.T など）は Yahoo! Finance の配当・分割の調整がおかしいので、指数そのものを使う
        "ticker": "^N225", "currency": "JPY", "has_dividend": False,
        "source": "^N225（日経平均株価の指数、円建て。配当を含まない）",
    },
}
DEFAULT_FUND = FUND_ACWI
TICKER = FUNDS[DEFAULT_FUND]["ticker"]               # 初期の投資先の銘柄コード
TICKER_CURRENCY = FUNDS[DEFAULT_FUND]["currency"]    # 初期の投資先の通貨
FX_TICKER = "JPY=X"        # 為替（米ドル/円）
DATA_YEARS = 20            # yfinance で取得する過去データの長さ（年）
CACHE_MAX_AGE_DAYS = 30    # 保存したデータを使う日数。これを過ぎたら取り直す

# ---- 試算の初期値 ----
DEFAULT_MONTHLY = 10_000          # 毎月の積立額（円）
DEFAULT_YEARS = 20                # 期間（年）
DEFAULT_DEPOSIT_RATE_PCT = 0.5    # 預金金利（年%。メガバンクの普通預金、2026年11月2日から）
DEFAULT_MANUAL_RATE_PCT = 5.0     # 投資の年率を「自分で入力」するときの初期値（年%）

# ---- 入力できる範囲 ----
MONTHLY_MIN, MONTHLY_MAX, MONTHLY_STEP = 0, 1_000_000, 1_000   # 積立額（円）
YEARS_MIN, YEARS_MAX = 1, 40                                    # 期間（年）
DEPOSIT_RATE_MIN_PCT, DEPOSIT_RATE_MAX_PCT = 0.0, 10.0          # 預金金利（年%）
MANUAL_RATE_MIN_PCT, MANUAL_RATE_MAX_PCT = -10.0, 20.0          # 自分で入力する投資の年率（年%）
# 物価上昇率（年%）。−100% に近いと実質の価値の計算で0で割ることになるので、範囲を決めておく
INFLATION_MIN_PCT, INFLATION_MAX_PCT = -5.0, 10.0

# ---- 投資の年率の選び方 ----
RATE_FULL = "全期間"
RATE_10Y = "直近10年"
RATE_5Y = "直近5年"
RATE_MANUAL = "自分で入力"
RATE_CHOICES = [RATE_FULL, RATE_10Y, RATE_5Y, RATE_MANUAL]
RATE_COLUMN = "配当込み（円換算）"   # 試算に使う年率の列（cagr_table の列名）

# ---- データの状態（load_price_data・load_market_data の戻り値） ----
STATUS_FETCHED = "fetched"   # yfinance で取得した
STATUS_CACHED = "cached"     # 保存済み（30日以内）のデータを使った
STATUS_STALE = "stale"       # 取得できなかったので、古い保存済みのデータを使った
STATUS_NONE = "none"         # 取得できず、保存済みのデータもない
# 悪さの順（2つのデータの状態をまとめるときに、悪いほうを選ぶため）
_STATUS_ORDER = [STATUS_CACHED, STATUS_FETCHED, STATUS_STALE, STATUS_NONE]

# ---- 物価上昇率の3パターンの状態（load_inflation_patterns の戻り値） ----
INFLATION_FETCHED = "fetched"   # e-Stat の消費者物価指数から計算した
INFLATION_NO_KEY = "no_key"     # e-Stat のアプリケーションIDがないので、予備の値を使った
INFLATION_FAILED = "failed"     # 取得・計算できなかったので、予備の値を使った
CPI_TOTAL = "総合"              # 3パターンの計算に使う費目（消費者物価指数の総合）
CPI_TOTAL_CODE = "0001"         # e-Stat の総合の分類コード

# ---- グラフの色：貯金＝青、投資＝オレンジ、元本＝灰色（src/chart_style.py の区別するための色から選ぶ） ----
COLOR_SAVING = CATEGORY_COLORS[0]      # 青
COLOR_INVEST = CATEGORY_COLORS[1]      # オレンジ
COLOR_PRINCIPAL = "#7f7f7f"            # 灰色
# ---- 線の種類（Altair の strokeDash：[線の長さ, すき間]） ----
DASH_SOLID = [1, 0]     # 実線：金額（名目）
DASH_REAL = [8, 4]      # 破線：実質の価値
DASH_PRINCIPAL = [2, 3] # 点線：元本


# =====================================================================
# 2. データの取得
# =====================================================================

class PriceData(NamedTuple):
    """load_price_data の戻り値。"""

    df: pd.DataFrame | None   # 日次データ（取れなければ None）
    status: str               # STATUS_FETCHED / STATUS_CACHED / STATUS_STALE / STATUS_NONE


def cache_path(ticker: str, years: int = DATA_YEARS, cache_dir: Path | None = None) -> Path:
    """保存するCSVのパスを返す（ノートブック02と同じ名前。例：data/cache/JPY_X_20y.csv）。"""
    cache_dir = CACHE_DIR if cache_dir is None else Path(cache_dir)
    safe_name = ticker.replace("=", "_").replace("^", "_")  # ファイル名に使えない記号を _ にする
    return cache_dir / f"{safe_name}_{years}y.csv"


def _fetch_from_yahoo(ticker: str, years: int) -> pd.DataFrame:
    """yfinance で株価・配当の日次データを取得する（通信する部分だけをこの関数に分ける）。

    テストでは、この関数を monkeypatch で差し替えて、ネットにつながずに動かす。

    Returns:
        index は日付。列は close_price（株価だけ）、close_total（配当込みに調整済み）、
        dividend（1口あたり配当）。
    Raises:
        ValueError: データが空のとき（銘柄コードのまちがい・通信できないなど）
    """
    t = yf.Ticker(ticker)
    start = (pd.Timestamp.today() - pd.DateOffset(years=years)).strftime("%Y-%m-%d")
    raw = t.history(start=start, auto_adjust=False, actions=True)  # 株価だけの終値
    adj = t.history(start=start, auto_adjust=True, actions=True)   # 配当込みに調整した終値
    if raw.empty or adj.empty:
        raise ValueError(f"{ticker} のデータを取得できませんでした")
    df = pd.DataFrame({
        "close_price": raw["Close"],
        "close_total": adj["Close"],
        "dividend": raw["Dividends"],
    })
    # 取引所ごとのタイムゾーンを外して日付だけにする
    df.index = pd.DatetimeIndex(df.index.tz_localize(None).normalize(), name="date")
    return df.dropna(subset=["close_price"])


def load_price_data(
    ticker: str,
    years: int = DATA_YEARS,
    cache_dir: Path | None = None,
    max_age_days: int = CACHE_MAX_AGE_DAYS,
) -> PriceData:
    """株価・配当の日次データを、保存済みのCSVか yfinance から読み込む。

    1. 保存してから max_age_days 日以内のCSVがあれば、それを使う（STATUS_CACHED）
    2. なければ（または古ければ）yfinance で取得して保存する（STATUS_FETCHED）
    3. 取得できなければ、古いCSVを使う（STATUS_STALE）
    4. 古いCSVもなければ、df は None（STATUS_NONE）

    src では st. を使えないので、画面への表示はせず、状態を戻り値で返す（表示は画面で行う）。

    Args:
        ticker: Yahoo! Finance の銘柄コード（例："ACWI"、"JPY=X"）
        years: 取得する期間（年）
        cache_dir: 保存するフォルダ（省略すると CACHE_DIR）
        max_age_days: 保存したデータを使う日数
    Returns:
        PriceData(df, status)
    """
    path = cache_path(ticker, years, cache_dir)

    # 保存済みのCSVを読む（壊れていたら、ないものとして扱う）
    cached = None
    if path.exists():
        try:
            cached = pd.read_csv(path, index_col="date", parse_dates=True)
        except Exception:
            cached = None
    if cached is not None:
        # 保存してからの日数 = (今の時刻 − ファイルの更新時刻) ÷ 1日の秒数
        age_days = (time.time() - path.stat().st_mtime) / (60 * 60 * 24)
        if age_days <= max_age_days:
            return PriceData(cached, STATUS_CACHED)

    # 取得する（yfinance は通信エラー以外にもいろいろな例外を出すので、まとめて受ける）
    try:
        df = _fetch_from_yahoo(ticker, years)
    except Exception:
        if cached is not None:
            return PriceData(cached, STATUS_STALE)
        return PriceData(None, STATUS_NONE)

    # 保存する（保存できなくても、取得したデータは使う）
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(path)
    except OSError:
        pass
    return PriceData(df, STATUS_FETCHED)


@st.cache_data(ttl=60 * 60 * 24, show_spinner="値動きのデータを読み込んでいます…")
def load_market_data(fund: str = DEFAULT_FUND) -> dict:
    """投資先の値動きと（ドル建てなら）ドル円を読み込み、円換算の月次データにして返す（画面から呼ぶ入口）。

    @st.cache_data で1日（ttl）結果を覚えるので、画面を動かすたびに読み直さない（投資先ごとに覚える）。

    Args:
        fund: 投資先の名前（FUNDS のキー。ないときは DEFAULT_FUND）
    Returns:
        {"monthly": 月次データ（to_monthly_jpy の戻り値。使えなければ None）,
         "status": 2つのデータの状態のうち悪いほう,
         "data_until": 何年何月何日までのデータか（pd.Timestamp。なければ None）}
    """
    info = FUNDS.get(fund, FUNDS[DEFAULT_FUND])
    price = load_price_data(info["ticker"])
    if info["currency"] == "JPY":
        # 円建てなら換算しないので、ドル円は読まない
        fx_df, statuses = None, [price.status]
        if price.df is None:
            return {"monthly": None, "status": STATUS_NONE, "data_until": None}
        data_until = price.df.index[-1]
    else:
        fx = load_price_data(FX_TICKER)
        fx_df, statuses = fx.df, [price.status, fx.status]
        if price.df is None or fx.df is None:
            return {"monthly": None, "status": STATUS_NONE, "data_until": None}
        # 2つのデータのうち、早く終わるほうの日付まで
        data_until = min(price.df.index[-1], fx.df.index[-1])
    status = max(statuses, key=_STATUS_ORDER.index)

    monthly = to_monthly_jpy(price.df, fx_df, info["currency"])
    if len(monthly) < 2:   # 年率を計算できない（2か月以上必要）
        return {"monthly": None, "status": STATUS_NONE, "data_until": None}
    return {"monthly": monthly, "status": status, "data_until": data_until}


def _fetch_cpi_total_rates(app_id: str) -> pd.Series:
    """e-Stat から消費者物価指数の総合を取得し、年ごとの物価上昇率（小数）を返す（通信する部分）。

    取得と計算は B の src/cpi.py の関数（fetch_estat・make_cpi_table・yearly_rate_table）を使う。
    テストでは、この関数を monkeypatch で差し替えて、ネットにつながずに動かす。

    Returns:
        index は年（直近10年）、値はその年の物価上昇率（年平均の指数の前年比）
    """
    result = fetch_estat(app_id, CPI_STATS_DATA_ID, [CPI_TOTAL_CODE])
    yearly = yearly_rate_table(make_cpi_table(result))
    if CPI_TOTAL not in yearly.columns:
        raise ValueError("消費者物価指数の総合のデータがありません")
    return yearly[CPI_TOTAL].dropna()


@st.cache_data(ttl=60 * 60 * 24, show_spinner="物価のデータを読み込んでいます…")
def load_inflation_patterns() -> dict:
    """物価上昇率の3パターン（低め・ふつう・高め）を、e-Stat の消費者物価指数から計算して返す（画面から呼ぶ入口）。

    3パターン = 直近10年の年ごとの物価上昇率（総合）の 25%・50%（中央値）・75% の分位点（B の scenario_rates）。
    アプリケーションIDがないときや取得できないときは、src/constants.py の INFLATION_PATTERNS（予備の値）を使う。
    @st.cache_data で1日（ttl）結果を覚えるので、画面を動かすたびに e-Stat へ取りに行かない。

    Returns:
        {"patterns": {"低め": 0.001, "ふつう": 0.0073, "高め": 0.0269} のような辞書,
         "status": INFLATION_FETCHED / INFLATION_NO_KEY / INFLATION_FAILED,
         "years": 計算に使った年の範囲 (最初の年, 最後の年)（予備の値のときは None）}
    """
    fallback = {"patterns": INFLATION_PATTERNS.copy(), "years": None}
    app_id = get_secret(ESTAT_APP_ID)
    if not app_id:
        return {**fallback, "status": INFLATION_NO_KEY}
    # 通信エラー・e-Stat のエラー・データの形の違いなど、いろいろな例外が出るので、まとめて受ける
    try:
        rates = _fetch_cpi_total_rates(app_id)
    except Exception:
        return {**fallback, "status": INFLATION_FAILED}
    if rates.empty:
        return {**fallback, "status": INFLATION_FAILED}
    # 3パターンの名前と順番は予備の値（INFLATION_PATTERNS）にそろえる
    patterns = scenario_rates(rates)
    patterns = {name: patterns[name] for name in INFLATION_PATTERNS}
    return {
        "patterns": patterns,
        "status": INFLATION_FETCHED,
        "years": (int(rates.index.min()), int(rates.index.max())),
    }


# =====================================================================
# 3. 計算
# =====================================================================

def to_monthly_jpy(price_df: pd.DataFrame, fx_df: pd.DataFrame, currency: str = TICKER_CURRENCY) -> pd.DataFrame:
    """日次データを月末の値にそろえ、ドル建てなら円に換算した月次データを返す。

    Args:
        price_df: 銘柄の日次データ（load_price_data の df）
        fx_df: ドル円の日次データ（currency が "JPY" なら使わないので None でよい）
        currency: 銘柄の通貨（"JPY" なら換算しない）
    Returns:
        index は月末日。列は price_usd/total_usd（現地通貨のまま）、fx（ドル円）、
        price_jpy（株価だけ・円）、total_jpy（配当込み・円）、dividend（現地通貨）、dividend_jpy（円）。
    """
    monthly = pd.DataFrame({
        "price_usd": price_df["close_price"].resample("ME").last(),   # 月末の終値（株価だけ）
        "total_usd": price_df["close_total"].resample("ME").last(),   # 月末の終値（配当込み）
        "dividend": price_df["dividend"].resample("ME").sum(),        # その月の配当の合計
    })
    if currency == "JPY":
        monthly["fx"] = 1.0
    else:
        monthly["fx"] = fx_df["close_price"].resample("ME").last()    # 月末のドル円レート
    monthly = monthly.dropna(subset=["price_usd", "fx"])
    # 途中までしかデータがない月（今月）は月末の値ではないので除く
    monthly = monthly[monthly.index <= price_df.index[-1]]
    # 円換算 = ドル建ての値 × ドル円レート
    monthly["price_jpy"] = monthly["price_usd"] * monthly["fx"]
    monthly["total_jpy"] = monthly["total_usd"] * monthly["fx"]
    monthly["dividend_jpy"] = monthly["dividend"] * monthly["fx"]
    return monthly


def calc_cagr(series: pd.Series) -> float:
    """月末の値の系列から年率（CAGR：年平均成長率）を計算する。

    Args:
        series: index が日付の値の系列（2つ以上の値が必要）
    Returns:
        年率（例：0.112 = 11.2%）
    """
    series = series.dropna()
    years = (series.index[-1] - series.index[0]).days / 365.25   # 期間の長さ（年）
    # 年率 = (最後 ÷ 最初) ^ (1 / 年数) − 1
    return float((series.iloc[-1] / series.iloc[0]) ** (1 / years) - 1)


def cagr_table(monthly: pd.DataFrame, ticker: str = TICKER, periods=(None, 10, 5)) -> pd.DataFrame:
    """全期間・直近10年・直近5年の年率を「株価だけ／配当込み」×「円換算／ドル建て」で表にする。

    Args:
        monthly: to_monthly_jpy の戻り値
        ticker: 表に書く銘柄の名前
        periods: 期間（年）。None は全期間。データが足りない期間は表に入れない
    Returns:
        列は 銘柄・期間・開始・終了（"YYYY-MM"）と、4通りの年率
    """
    rows = []
    end = monthly.index[-1]
    for p in periods:
        if p is None:
            data, label = monthly, RATE_FULL
        else:
            start = end - pd.DateOffset(years=p)
            if monthly.index[0] > start:
                continue  # データが足りない期間は出さない
            data, label = monthly[monthly.index >= start], f"直近{p}年"
        rows.append({
            "銘柄": ticker,
            "期間": label,
            "開始": data.index[0].strftime("%Y-%m"),
            "終了": data.index[-1].strftime("%Y-%m"),
            "株価だけ（円換算）": calc_cagr(data["price_jpy"]),
            "配当込み（円換算）": calc_cagr(data["total_jpy"]),
            "株価だけ（ドル建て）": calc_cagr(data["price_usd"]),
            "配当込み（ドル建て）": calc_cagr(data["total_usd"]),
        })
    return pd.DataFrame(rows)


def invest_rate_options(table: pd.DataFrame) -> dict:
    """cagr_table の表から、画面で選べる投資の年率（配当込み・円換算）を取り出す。

    Args:
        table: cagr_table の戻り値
    Returns:
        {"全期間": {"start": "2008-03", "rate": 0.112}, "直近10年": {...}, ...}
        （データが足りない期間は入らない）
    """
    return {
        row["期間"]: {"start": row["開始"], "rate": float(row[RATE_COLUMN])}
        for _, row in table.iterrows()
    }


def resolve_invest_rate(choice: str, manual_rate: float, options: dict) -> float:
    """選んだ年率の選び方から、試算に使う投資の年率を返す。

    Args:
        choice: RATE_FULL・RATE_10Y・RATE_5Y・RATE_MANUAL のどれか
        manual_rate: 自分で入力した年率（小数。例：0.05）
        options: invest_rate_options の戻り値（データがなければ空の dict）
    Returns:
        年率（小数）。「自分で入力」のとき、またはその期間のデータがないときは manual_rate
    """
    if choice in options:
        return options[choice]["rate"]
    return manual_rate


def monthly_rate(annual_rate: float) -> float:
    """年率から月利を計算する。

    月利 = (1 + 年率)^(1/12) − 1   （12か月複利で年率と同じになる月利）
    """
    return (1 + annual_rate) ** (1 / 12) - 1


def simulate_savings(monthly_amount: float, annual_rate: float, years: int) -> pd.DataFrame:
    """毎月積立（月初に積み立てる）の複利計算をして、各月末の残高を返す。

    Args:
        monthly_amount: 毎月の積立額（円）
        annual_rate: 年率（例：0.005 = 0.5%）
        years: 積立の期間（年）
    Returns:
        列は month（経過月数）、year（経過年数）、principal（元本＝積立額の累計）、balance（名目の残高）
    """
    r = monthly_rate(annual_rate)
    n = np.arange(1, years * 12 + 1)             # 経過月数 1, 2, ..., 12×年数
    principal = monthly_amount * n                # 元本 = 積立額 × 月数
    if r == 0:
        balance = principal.astype(float)         # 利息なしなら元本のまま
    else:
        # 残高 = 積立額 × (1 + 月利) × ((1 + 月利)^n − 1) ÷ 月利   （月初積立の複利）
        balance = monthly_amount * (1 + r) * ((1 + r) ** n - 1) / r
    return pd.DataFrame({"month": n, "year": n / 12, "principal": principal, "balance": balance})


def to_real_value(nominal, years_elapsed, inflation_rate: float):
    """名目の金額を、今の物価で見た実質の価値に直す。

    実質 = 名目 ÷ (1 + 物価上昇率)^経過年数
    （物価が年2%上がると、10年後の100万円は今の約82万円分の物しか買えない）

    Args:
        nominal: 名目の金額（数値か Series）
        years_elapsed: 経過年数（数値か Series）
        inflation_rate: 物価上昇率（年率、小数）
    """
    return nominal / (1 + inflation_rate) ** years_elapsed


def build_simulation(
    monthly_amount: float, deposit_rate: float, invest_rate: float, years: int, scenarios: dict
) -> pd.DataFrame:
    """貯金と投資の積立を計算し、名目と各パターンの実質の価値を1つの表にまとめる。

    Args:
        monthly_amount: 毎月の積立額（円）
        deposit_rate: 預金金利（年率、小数）
        invest_rate: 投資の年率（小数）
        years: 期間（年）
        scenarios: 物価上昇率のパターン {"ふつう": 0.02, ...}（src/constants.py の INFLATION_PATTERNS など）
    Returns:
        列は month・year・principal・貯金_名目・投資_名目 と、パターンごとの
        貯金_実質_◯◯・投資_実質_◯◯・元本_実質_◯◯
    """
    saving = simulate_savings(monthly_amount, deposit_rate, years)
    invest = simulate_savings(monthly_amount, invest_rate, years)
    sim = saving[["month", "year", "principal"]].copy()
    sim["貯金_名目"] = saving["balance"]
    sim["投資_名目"] = invest["balance"]
    for name, rate in scenarios.items():
        sim[f"貯金_実質_{name}"] = to_real_value(sim["貯金_名目"], sim["year"], rate)
        sim[f"投資_実質_{name}"] = to_real_value(sim["投資_名目"], sim["year"], rate)
        sim[f"元本_実質_{name}"] = to_real_value(sim["principal"], sim["year"], rate)
    return sim


def summarize_simulation(sim: pd.DataFrame, scenario: str) -> dict:
    """試算の最後の月の結果をまとめる（画面の st.metric と、ホームで使う）。

    Args:
        sim: build_simulation の戻り値
        scenario: 実質の価値に使う物価上昇率のパターン名（sim に入っているもの）
    Returns:
        principal（元本）、saving・invest（貯金・投資の金額）、
        saving_real・invest_real・principal_real（実質の価値。principal_real は
        金利0%で置いておいた場合）、saving_diff・invest_diff（金額 − 元本）、
        saving_real_diff・invest_real_diff・principal_real_diff
        （実質の価値 − 元本。マイナスなら元本を下回る）の dict（円、float）
    """
    last = sim.iloc[-1]
    principal = float(last["principal"])
    saving_real = float(last[f"貯金_実質_{scenario}"])
    invest_real = float(last[f"投資_実質_{scenario}"])
    principal_real = float(last[f"元本_実質_{scenario}"])
    return {
        "principal": principal,
        "principal_real": principal_real,
        # 元本との差 = 元本の実質の価値 − 元本（金利0%で置いておくと、物価上昇でいくら目減りするか）
        "principal_real_diff": principal_real - principal,
        "saving": float(last["貯金_名目"]),
        "invest": float(last["投資_名目"]),
        "saving_real": saving_real,
        "invest_real": invest_real,
        # 元本との差 = 金額 − 元本（利息・運用でいくら増えたか）
        "saving_diff": float(last["貯金_名目"]) - principal,
        "invest_diff": float(last["投資_名目"]) - principal,
        # 元本との差 = 実質の価値 − 元本（物価上昇を考えると、いくら増えたか・減ったか）
        "saving_real_diff": saving_real - principal,
        "invest_real_diff": invest_real - principal,
    }


def backtest_dca(prices: pd.Series, monthly_amount: float) -> pd.DataFrame:
    """過去の月末価格を使って、毎月初に積み立てた場合の評価額と元本の推移を計算する。

    Args:
        prices: 月末の価格（円換算・配当込み。to_monthly_jpy の total_jpy）
        monthly_amount: 毎月の積立額（円）
    Returns:
        index は月末日。列は principal（元本）、value（評価額）、gain（損益）、
        below_principal（元本割れなら True）
    """
    buy_price = prices.shift(1).dropna()             # 月初の価格 = 前の月末の終値
    units = (monthly_amount / buy_price).cumsum()     # 買った口数の累計 = Σ(積立額 ÷ 買った時の価格)
    value = units * prices.loc[buy_price.index]       # 評価額 = 口数の累計 × 月末の価格
    principal = monthly_amount * np.arange(1, len(buy_price) + 1)  # 元本 = 積立額 × 月数
    bt = pd.DataFrame({"principal": principal, "value": value}, index=buy_price.index)
    bt["gain"] = bt["value"] - bt["principal"]          # 損益 = 評価額 − 元本
    bt["below_principal"] = bt["value"] < bt["principal"]
    return bt


def below_principal_periods(bt: pd.DataFrame) -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    """元本割れしていた連続した期間を (開始の月末, 終了の月末) のリストで返す。"""
    flag = bt["below_principal"]
    groups = (flag != flag.shift()).cumsum()[flag]   # 連続した元本割れの月に同じ番号を付ける
    return [(g.index[0], g.index[-1]) for _, g in bt[flag].groupby(groups)]


def summarize_backtest(bt: pd.DataFrame) -> dict:
    """過去の値動きで積み立てた結果をまとめる（画面の説明の文に使う）。

    Args:
        bt: backtest_dca の戻り値（積立額は1円以上）
    Returns:
        start・end（期間の最初と最後の月末）、months（月数）、principal・value（最後の元本と評価額）、
        multiple（評価額 ÷ 元本）、below_months（元本割れの月数）、below_share（その割合）、
        periods（元本割れの期間のリスト）、worst_month（元本に対して最も下がった月）、
        worst_ratio（その月の 評価額 ÷ 元本）の dict
    """
    ratio = bt["value"] / bt["principal"]            # 元本に対する評価額の割合
    below_months = int(bt["below_principal"].sum())
    return {
        "start": bt.index[0],
        "end": bt.index[-1],
        "months": len(bt),
        "principal": float(bt["principal"].iloc[-1]),
        "value": float(bt["value"].iloc[-1]),
        "multiple": float(ratio.iloc[-1]),
        "below_months": below_months,
        "below_share": below_months / len(bt),
        "periods": below_principal_periods(bt),
        "worst_month": ratio.idxmin(),
        "worst_ratio": float(ratio.min()),
    }


# =====================================================================
# 4. グラフ（Altair のグラフを返すだけ。表示は画面で st.altair_chart(..., width="stretch")）
# =====================================================================

def _line_legend(title=None) -> alt.Legend:
    """折れ線の凡例（グラフの下に2列で並べ、線の色と種類が見えるように線の形の記号にする）。"""
    return alt.Legend(title=title, orient="bottom", columns=2, symbolType="stroke",
                      symbolSize=500, symbolStrokeWidth=3, symbolOpacity=1, labelLimit=0)


def plot_simulation(
    sim: pd.DataFrame,
    scenario: str,
    inflation_rate: float,
    years: int,
    monthly_amount: float,
    deposit_rate: float,
    invest_rate: float,
) -> alt.LayerChart:
    """元本・貯金・投資の推移を1枚に重ねた折れ線グラフを返す（Altair）。

    線の種類：実線＝金額（名目）、破線＝実質の価値（今の物価で見た価値）、点線＝元本。
    色：貯金＝青、投資＝オレンジ、元本＝灰色。縦軸は円、横軸は経過年数。
    マウスを乗せると、いちばん近い年の縦線と、その年の5本の金額が出る。

    Args:
        sim: build_simulation の戻り値（scenario のパターンが入っているもの）
        scenario: 実質の価値に使う物価上昇率のパターン名
        inflation_rate: そのパターンの物価上昇率（凡例に書く）
        years・monthly_amount・deposit_rate・invest_rate: 題名と凡例に書く試算の条件
    Returns:
        Altair のグラフ（折れ線・マウスを乗せたときの縦線と点を重ねて、style_chart を付けたもの）
    """
    # 線ごとの（列名, 凡例の文, 色, 線の種類）。凡例の順もこの順
    # （凡例は2列なので、1行目に金額、2行目に実質の価値、3行目に元本が並ぶ）
    lines = [
        ("貯金_名目", f"貯金（金額）年{deposit_rate:.2%}", COLOR_SAVING, DASH_SOLID),
        ("投資_名目", f"投資（金額）年{invest_rate:.1%}", COLOR_INVEST, DASH_SOLID),
        (f"貯金_実質_{scenario}", f"貯金（実質の価値・物価上昇{scenario} 年{inflation_rate:.1%}）", COLOR_SAVING, DASH_REAL),
        (f"投資_実質_{scenario}", f"投資（実質の価値・物価上昇{scenario} 年{inflation_rate:.1%}）", COLOR_INVEST, DASH_REAL),
        ("principal", "元本（積立額の累計）", COLOR_PRINCIPAL, DASH_PRINCIPAL),
    ]
    labels = [label for _, label, _, _ in lines]
    # lines と同じ順の短い名前（マウスを乗せたときに出す）
    TOOLTIP_NAMES = ["貯金（金額）", "投資（金額）", "貯金（実質の価値）", "投資（実質の価値）", "元本"]

    # 折れ線のデータ（月ごと）：経過年数・線の名前・金額の縦長の表にする
    long = pd.concat(
        [pd.DataFrame({"経過年数": sim["year"], "線": label, "金額": sim[column].round()})
         for column, label, _, _ in lines],
        ignore_index=True,
    )
    # マウスを乗せたときのデータ（1年ごと）：列名は短い名前（v0〜v4）にして、表示の名前は title で付ける
    # （凡例の文には「.」や「%」が入り、Altair の列名にそのまま使うと読み違えるため）
    yearly = sim[sim["month"] % 12 == 0]
    wide = pd.DataFrame({"経過年数": yearly["year"].round().astype(int)})
    for i, (column, _, _, _) in enumerate(lines):
        wide[f"v{i}"] = yearly[column].round().to_numpy()

    x = alt.X("経過年数:Q", title="経過年数（年）", scale=alt.Scale(domain=[0, years], nice=False),
              axis=alt.Axis(format="d", tickMinStep=1))
    chart_lines = alt.Chart(long).mark_line(strokeWidth=2.5).encode(
        x=x,
        y=alt.Y("金額:Q", title=yen_title("金額"), axis=alt.Axis(format=FORMAT_YEN)),
        # 色と線の種類は同じ「線」の列から付ける（凡例が1つにまとまり、色と線の種類の両方が見える）
        color=alt.Color("線:N", sort=labels, legend=_line_legend(),
                        scale=alt.Scale(domain=labels, range=[c for _, _, c, _ in lines])),
        strokeDash=alt.StrokeDash("線:N", sort=labels, legend=_line_legend(),
                                  scale=alt.Scale(domain=labels, range=[d for _, _, _, d in lines])),
    )

    # マウスにいちばん近い年を選び、縦線を出して、その年の金額をまとめて出す
    nearest = alt.selection_point(nearest=True, on="pointerover", fields=["経過年数"], empty=False)
    hover_rule = alt.Chart(wide).mark_rule(color=COLOR_TEXT, strokeWidth=1).encode(
        x=x,
        opacity=alt.condition(nearest, alt.value(0.5), alt.value(0)),
        tooltip=[alt.Tooltip("経過年数:Q", title="経過年数（年）")]
        # マウスを乗せたときは短い名前にする（凡例の長い文だと「…」で切れるため）
        + [alt.Tooltip(f"v{i}:Q", title=f"{name}（円）", format=FORMAT_YEN) for i, name in enumerate(TOOLTIP_NAMES)],
    ).add_params(nearest)
    # 高さは題名と下の凡例も含めた全体（画面で width="stretch" にすると、全体がこの高さに収まる）
    chart = (chart_lines + hover_rule).properties(
        height=560, title=f"毎月{monthly_amount:,.0f}円を{years}年間積み立てた場合（試算）"
    )
    return style_chart(chart)


class BacktestCharts(NamedTuple):
    """過去の値動きのグラフ（plot_backtest の戻り値）。画面では top → bottom の順に縦に並べて出す。

    Altair で2つのグラフをつなげる（alt.vconcat）と、画面の幅に合わせて伸び縮みできず横にはみ出すため、
    上下の段を別のグラフにして、横軸（月）の範囲をそろえている。
    """

    top: alt.LayerChart      # 上の段：評価額と元本
    bottom: alt.LayerChart   # 下の段：損益率


def plot_backtest(bt: pd.DataFrame, ticker: str, monthly_amount: float) -> BacktestCharts:
    """過去の実際の値動きで毎月積み立てた場合の評価額と元本の推移のグラフを返す（Altair）。

    上下2段（画面で縦に並べる）。上：評価額と元本の金額。下：損益率（評価額 ÷ 元本 − 1）。
    元本割れの時期は上下とも赤くぬる（下の損益率のマイナスの部分は濃い赤）。
    マウスを乗せると、いちばん近い月の縦線と、その月の元本・評価額・損益率が出る。

    Args:
        bt: backtest_dca の戻り値
        ticker: 題名に書く銘柄の名前
        monthly_amount: 題名に書く毎月の積立額（円）
    Returns:
        BacktestCharts(top=上の段, bottom=下の段)。どちらも style_chart を付けたもの
    """
    # 上下の段の縦軸の目盛りの幅をそろえる（そろえないと、上下でグラフの左はしがずれて、月が縦に並ばない）
    Y_LABEL_WIDTH = 100
    label_value = "評価額（円換算・配当込み）"
    label_principal = "元本（積立額の累計）"
    label_below = "元本割れの時期"

    data = pd.DataFrame({
        "月": bt.index,
        "元本": bt["principal"].round().to_numpy(),
        "評価額": bt["value"].round().to_numpy(),
    })
    data["損益率"] = data["評価額"] / data["元本"] - 1        # 損益率 = 評価額 ÷ 元本 − 1
    data["マイナス"] = data["損益率"].clip(upper=0)           # 損益率のマイナスの部分（赤くぬる）
    long = data.melt(id_vars="月", value_vars=["評価額", "元本"], var_name="線", value_name="金額")
    long["線"] = long["線"].map({"評価額": label_value, "元本": label_principal})
    # 元本割れの時期（月末の日付なので、その月の初めからぬる）
    periods = pd.DataFrame(
        [(s - pd.offsets.MonthBegin(1), e, label_below) for s, e in below_principal_periods(bt)],
        columns=["始め", "終わり", "線"],
    )

    # 上下で横軸（月）の範囲をそろえる
    x_domain = [(bt.index[0] - pd.offsets.MonthBegin(1)).isoformat(), bt.index[-1].isoformat()]
    x = alt.X("月:T", title=None, scale=alt.Scale(domain=x_domain), axis=alt.Axis(format="%Y年"))
    # 色は上の段の線と元本割れの時期で1つの凡例にする
    color_scale = alt.Scale(domain=[label_value, label_principal, label_below],
                            range=[COLOR_INVEST, COLOR_PRINCIPAL, COLOR_MINUS])
    color = alt.Color("線:N", legend=_line_legend(), scale=color_scale)

    def shade():
        """元本割れの時期を赤くぬる長方形（上下の段で使う）。"""
        return alt.Chart(periods).mark_rect(opacity=0.2).encode(
            x=alt.X("始め:T", scale=alt.Scale(domain=x_domain)), x2="終わり:T", color=color
        )

    tooltip = [
        alt.Tooltip("月:T", title="月", format="%Y年%m月"),
        alt.Tooltip("元本:Q", title="元本（円）", format=FORMAT_YEN),
        alt.Tooltip("評価額:Q", title="評価額（円）", format=FORMAT_YEN),
        alt.Tooltip("損益率:Q", title="損益率", format="+.1%"),
    ]

    def hover_rule():
        """マウスにいちばん近い月の縦線と、その月の元本・評価額・損益率（上下の段で使う）。"""
        nearest = alt.selection_point(nearest=True, on="pointerover", fields=["月"], empty=False)
        return alt.Chart(data).mark_rule(color=COLOR_TEXT, strokeWidth=1).encode(
            x=x, opacity=alt.condition(nearest, alt.value(0.5), alt.value(0)), tooltip=tooltip
        ).add_params(nearest)

    top_lines = alt.Chart(long).mark_line(strokeWidth=2.5).encode(
        x=x,
        y=alt.Y("金額:Q", title=yen_title("金額"),
                axis=alt.Axis(format=FORMAT_YEN, minExtent=Y_LABEL_WIDTH, maxExtent=Y_LABEL_WIDTH)),
        color=color,
        strokeDash=alt.StrokeDash("線:N", legend=None,
                                  scale=alt.Scale(domain=[label_value, label_principal],
                                                  range=[DASH_SOLID, DASH_PRINCIPAL])),
    )
    # 高さは題名・横軸・下の凡例も含めた全体（画面で width="stretch" にすると、全体がこの高さに収まる）
    top = (shade() + top_lines + hover_rule()).properties(
        height=460,
        title=f"過去の実際の値動きで{ticker}に毎月{monthly_amount:,.0f}円を積み立てた場合（{bt.index[0]:%Y年%m月}〜）",
    )

    ratio_y = alt.Y("損益率:Q", title="損益率（元本比）",
                    axis=alt.Axis(format=".0%", minExtent=Y_LABEL_WIDTH, maxExtent=Y_LABEL_WIDTH))
    ratio_line = alt.Chart(data).mark_line(color=COLOR_INVEST, strokeWidth=2).encode(x=x, y=ratio_y)
    # 損益率がマイナスの部分を、0の線までの濃い赤でぬる
    ratio_minus = alt.Chart(data).mark_area(color=COLOR_MINUS, opacity=0.6).encode(
        x=x, y=alt.Y("マイナス:Q"), y2=alt.datum(0)
    )
    zero_line = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(
        color=COLOR_PRINCIPAL, strokeDash=DASH_PRINCIPAL, strokeWidth=2
    ).encode(y="y:Q")
    # 下の段の元本割れの時期は、上の段の凡例と同じ意味なので凡例を出さない
    shade_bottom = shade().encode(color=alt.Color("線:N", legend=None, scale=color_scale))
    bottom = (shade_bottom + ratio_minus + ratio_line + zero_line + hover_rule()).properties(height=220)
    return BacktestCharts(style_chart(top), style_chart(bottom))
