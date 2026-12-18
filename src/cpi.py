"""CPIの取得と物価上昇率（担当：メンバーB）。

移す元のノートブック：notebooks/03_horie_spending_and_cpi.ipynb
主な関数：fetch_estat、make_cpi_table、annual_rate_table、yearly_rate_table、scenario_rates、
          item_median_rates、personal_inflation_rate など
グラフ：plot_yoy_rates（費目別の前年同月比の折れ線）、plot_inflation_impact（費目ごとの影響の横棒）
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
- グラフの関数は Altair のグラフ（alt.Chart など）を返すだけにする。
  画面では st.altair_chart(..., width="stretch") で出す。色・字の大きさ・数字の書き方は src/chart_style.py を使う
- ファイルのパスは src/constants.py の定数（DATA_DIR、CACHE_DIR など）を使う
- 関数には日本語のdocstring、計算式には日本語のコメントを書く
- 他人のノートブックのコードはコピーしない（移すのはそのノートブックの担当者）
"""

import altair as alt
import pandas as pd
import requests

from src.chart_style import (
    CATEGORY_COLORS,
    COLOR_MINUS,
    COLOR_PLUS,
    COLOR_TEXT,
    FONT_LABEL,
    style_chart,
)
from src.constants import CACHE_DIR, CPI_CATEGORIES

ESTAT = "https://api.e-stat.go.jp/rest/3.0/app/json"

# 2025年基準の消費者物価指数
CPI_STATS_DATA_ID = "0004052037"

# 2025年基準CPIの10大費目とe-Stat分類コード
CPI_CATEGORY_CODES = {
    "食料": "0002",
    "住居": "0045",
    "光熱・水道": "0054",
    "家具・家事用品": "0060",
    "被服及び履物": "0082",
    "保健医療": "0107",
    "交通・通信": "0111",
    "教育": "0118",
    "教養娯楽": "0122",
    "諸雑費": "0145",
}


def _as_list(value):
    """e-Statの応答をリスト形式に統一する。"""
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def search_estat(app_id, keyword, limit=20):
    """キーワードからe-Statの統計表を検索する。

    Args:
        app_id: e-StatのアプリケーションID。
        keyword: 検索するキーワード。
        limit: 最大取得件数。

    Returns:
        pandas.DataFrame: 統計表ID、統計名、タイトルをまとめた表。
    """
    if not app_id:
        raise ValueError("e-StatのアプリケーションIDが未設定です。")

    response = requests.get(
        f"{ESTAT}/getStatsList",
        params={
            "appId": app_id,
            "searchWord": keyword,
            "limit": limit,
            "lang": "J",
        },
        timeout=60,
    )
    response.raise_for_status()

    result = response.json()["GET_STATS_LIST"]
    tables = result.get("DATALIST_INF", {}).get("TABLE_INF", [])

    records = []

    for table in _as_list(tables):
        title = table.get("TITLE", "")
        if isinstance(title, dict):
            title = title.get("$", "")

        records.append({
            "統計表ID": table.get("@id", ""),
            "統計名": table.get("STATISTICS_NAME", ""),
            "タイトル": title,
        })

    return pd.DataFrame(
        records,
        columns=["統計表ID", "統計名", "タイトル"],
    )


def fetch_estat(app_id, stats_data_id, category_codes=None, limit=10000):
    """e-Statから指定した統計表のデータを取得する。

    Args:
        app_id: e-StatのアプリケーションID。
        stats_data_id: 取得する統計表ID。
        category_codes: 取得する費目コードのリスト。
        limit: 最大取得件数。

    Returns:
        dict: e-Stat APIから取得した統計データ。
    """
    if not app_id:
        raise ValueError("e-StatのアプリケーションIDが未設定です。")

    params = {
        "appId": app_id,
        "statsDataId": stats_data_id,
        "lang": "J",
        "cdTab": "1",
        "cdArea": "00000",
        "limit": limit,
    }

    if category_codes:
        params["cdCat01"] = ",".join(category_codes)

    response = requests.get(
        f"{ESTAT}/getStatsData",
        params=params,
        timeout=60,
    )
    response.raise_for_status()

    result = response.json()["GET_STATS_DATA"]

    status = result.get("RESULT", {})
    if str(status.get("STATUS")) != "0":
        raise RuntimeError(
            f"e-Stat APIエラー: {status.get('ERROR_MSG', '不明なエラー')}"
        )

    return result


def make_cpi_table(result):
    """e-Statの取得結果を年月・費目別のCPI指数表に変換する。

    Args:
        result: fetch_estat() が返した辞書。

    Returns:
        pandas.DataFrame: 年月・費目・CPI指数の表。
    """
    data = result.get("STATISTICAL_DATA", {})
    values = _as_list(data.get("DATA_INF", {}).get("VALUE", []))

    # e-Statの費目コードを日本語の費目名に変換する
    code_to_name = {
        code: name for name, code in CPI_CATEGORY_CODES.items()
    }
    code_to_name["0001"] = "総合"

    records = []

    for value in values:
        if value.get("@tab") != "1":
            continue
        if value.get("@area") != "00000":
            continue

        category = code_to_name.get(value.get("@cat01"))
        if category is None:
            continue

        # 時間コードの先頭4桁が年、末尾2桁が月
        time_code = str(value.get("@time", ""))
        if len(time_code) < 6:
            continue

        year = time_code[:4]
        month = time_code[-2:]
        if not month.isdigit() or not 1 <= int(month) <= 12:
            continue

        # 欠損値や数値以外のデータは除外する
        index_value = pd.to_numeric(value.get("$"), errors="coerce")
        if pd.isna(index_value):
            continue

        records.append({
            "年月": f"{year}-{month}",
            "費目": category,
            "CPI指数": float(index_value),
        })

    df = pd.DataFrame(
        records,
        columns=["年月", "費目", "CPI指数"],
    )

    return df.sort_values(
        ["年月", "費目"]
    ).reset_index(drop=True)


def annual_rate_table(cpi_df):
    """年月・費目別CPIから前年同月比を計算する。

    Args:
        cpi_df: 「年月」「費目」「CPI指数」を持つDataFrame。

    Returns:
        pandas.DataFrame: 前年同月比（％）を追加した表。
    """
    df = cpi_df.copy()

    # 年月を日付型に変換し、時系列順に並べる
    df["年月"] = pd.to_datetime(df["年月"], format="%Y-%m")
    df = df.sort_values(["費目", "年月"])

    # 同じ費目の12か月前のCPI指数と比較する
    previous = df[["年月", "費目", "CPI指数"]].copy()
    previous["年月"] = previous["年月"] + pd.DateOffset(years=1)
    previous = previous.rename(
        columns={"CPI指数": "前年同月CPI"}
    )

    df = df.merge(
        previous,
        on=["年月", "費目"],
        how="left",
        validate="one_to_one",
    )

    # 前年同月の指数が存在する場合のみ計算する
    df["前年同月比(%)"] = (
        (df["CPI指数"] / df["前年同月CPI"] - 1) * 100
    )
    df.loc[df["前年同月CPI"] <= 0, "前年同月比(%)"] = float("nan")

    df["年月"] = df["年月"].dt.strftime("%Y-%m")

    return df.sort_values(
        ["年月", "費目"]
    ).reset_index(drop=True)

def yearly_rate_table(cpi_df, n_years=10):
    """月次CPIから年平均の物価上昇率（小数）を計算する。"""

    df = cpi_df.copy()
    df["年月"] = pd.to_datetime(df["年月"])

    # 年月を行、費目を列とする表に変換
    monthly = df.pivot(
        index="年月",
        columns="費目",
        values="CPI指数",
    ).sort_index()

    # 年ごとの平均CPIとデータ件数を計算
    annual = monthly.groupby(monthly.index.year).mean()
    counts = monthly.groupby(monthly.index.year).count()

    # 12か月分そろっていない費目は計算対象外
    annual = annual.where(counts == 12)

    # 年の欠落があっても前年と正しく比較する
    if annual.empty:
        return annual

    annual = annual.reindex(
        range(annual.index.min(), annual.index.max() + 1)
    )

    # 前年の年間平均CPIと比較する
    rate = annual / annual.shift(1) - 1

    return rate.dropna(how="all").tail(n_years)

def scenario_rates(total_rate, quantiles=None):
    """過去の年間物価上昇率から3パターンを算出する。"""
    from src.constants import INFLATION_PATTERNS

    # 分位点の初期設定
    if quantiles is None:
        quantiles = {
            "低め": 0.25,
            "ふつう": 0.50,
            "高め": 0.75,
        }

    # 欠損値を除外する
    s = total_rate.dropna()

    # データがない場合は予備の設定値を使う
    if s.empty:
        return INFLATION_PATTERNS.copy()

    # 各分位点の物価上昇率を計算する
    return {
        name: float(s.quantile(q))
        for name, q in quantiles.items()
    }

def item_median_rates(annual_rate):
    """費目別の年間物価上昇率の中央値を計算する。"""

    # 総合を除き、費目別の中央値を計算する
    rates = annual_rate.drop(
        columns="総合",
        errors="ignore",
    ).median()

    # CPIの10大費目に限定する
    return rates.reindex(CPI_CATEGORIES)

def personal_inflation_rate(share, item_rates):
    """個人の支出割合を使って物価上昇率を計算する。"""

    # 支出割合と費目別上昇率を対応させる
    detail = pd.DataFrame({
        "支出割合": share,
        "費目別の上昇率": item_rates,
    }).dropna()

    # 支出がある費目だけを対象にする
    detail = detail[detail["支出割合"] > 0].copy()

    # 計算できる支出データがない場合
    if detail.empty:
        detail["影響（割合×上昇率）"] = 0.0
        return float("nan"), detail

    # 支出割合の合計が1になるように調整する
    detail["支出割合"] = (
        detail["支出割合"] / detail["支出割合"].sum()
    )

    # 費目ごとの物価上昇への影響を計算する
    detail["影響（割合×上昇率）"] = (
        detail["支出割合"] * detail["費目別の上昇率"]
    )

    # 個人の物価上昇率を計算する
    rate = float(detail["影響（割合×上昇率）"].sum())

    return rate, detail

# ---- グラフ（Altair。色・字の大きさ・数字の書き方は src/chart_style.py） ----

def _category_color(name):
    """費目の線の色を返す（選ぶ費目を変えても、同じ費目は同じ色になるようにする）。

    総合は濃い色（COLOR_TEXT）、10大費目は CATEGORY_COLORS を CPI_CATEGORY_CODES の順に使う。
    """
    if name == "総合":
        return COLOR_TEXT
    names = list(CPI_CATEGORY_CODES)
    if name in names:
        return CATEGORY_COLORS[names.index(name) % len(CATEGORY_COLORS)]
    return CATEGORY_COLORS[-1]


def plot_yoy_rates(rate_table):
    """費目別の前年同月比（%）の折れ線グラフを返す（Altair）。

    - 費目ごとに色を分ける（総合は濃い色、10大費目は CATEGORY_COLORS）
    - 0%の横線を薄く引く（0%より上なら物価が上がっている）
    - マウスを乗せると、いちばん近い点に丸が出て、年月・費目・前年同月比が出る

    Args:
        rate_table: 年月（日付型）を行、費目を列、値を前年同月比（%）とする表
            （annual_rate_table の結果を pivot したもの）
    Returns:
        Altair のグラフ（style_chart を付けたもの）
    """
    # 横長の表（年月 × 費目）を、Altair で使う縦長の表（年月・費目・前年同月比）にする
    data = (
        rate_table.rename_axis(index="年月", columns="費目")
        .stack()
        .rename("前年同月比")
        .reset_index()
        .dropna(subset=["前年同月比"])
    )
    data["年月"] = pd.to_datetime(data["年月"])
    categories = [str(c) for c in rate_table.columns]

    x = alt.X("年月:T", title="年月", axis=alt.Axis(format="%Y年", tickCount="year", labelOverlap=True))
    y = alt.Y("前年同月比:Q", title="前年同月比（%）")
    color = alt.Color(
        "費目:N",
        sort=categories,
        scale=alt.Scale(domain=categories, range=[_category_color(c) for c in categories]),
        legend=alt.Legend(title=None, orient="bottom", columns=4),
    )

    # マウスに一番近い点を選ぶ（点は普段は見えず、選んだ点だけ丸を出す）
    hover = alt.selection_point(fields=["年月", "費目"], nearest=True, on="pointerover",
                                empty=False, clear="pointerout")
    base = alt.Chart(data).encode(x=x, y=y, color=color)
    lines = base.mark_line(strokeWidth=2)
    points = base.mark_point(filled=True, size=90).encode(
        opacity=alt.condition(hover, alt.value(1), alt.value(0)),
        tooltip=[
            alt.Tooltip("年月:T", title="年月", format="%Y年%m月"),
            alt.Tooltip("費目:N"),
            alt.Tooltip("前年同月比:Q", title="前年同月比（%）", format=".1f"),
        ],
    ).add_params(hover)
    # 0%の横線（薄く）
    zero = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color=COLOR_TEXT, opacity=0.3).encode(y="y:Q")

    chart = alt.layer(zero, lines, points).properties(
        # 高さは題名・軸・下の凡例も含めた全体（画面で width="stretch" にすると、全体がこの高さに収まる）
        height=450, title="費目別の物価上昇率（前年同月比）",
    )
    return style_chart(chart)


def plot_inflation_impact(impact):
    """費目ごとの、自分の物価上昇率への影響の横棒グラフを返す（Altair）。

    - 影響の大きい順に上から並べる
    - 物価を押し上げる（プラスの）費目は赤（COLOR_MINUS）、押し下げる（0以下の）費目は緑（COLOR_PLUS）
    - 棒の先に値（ポイント、小数2けた）を書く

    Args:
        impact: 費目を索引、影響（パーセントポイント。支出割合 × 上昇率 × 100）を値とする Series
    Returns:
        Altair のグラフ（style_chart を付けたもの）
    """
    data = impact.astype(float).rename("影響").rename_axis("費目").reset_index()
    data["費目"] = data["費目"].astype(str)
    data = data.sort_values("影響", ascending=False)
    order = data["費目"].tolist()
    # 棒の先の文字：プラスは「+0.40」のように符号を付ける
    data["表示"] = data["影響"].map(lambda v: f"{v:+.2f}")

    y = alt.Y("費目:N", title=None, sort=order, axis=alt.Axis(labelLimit=0))
    x = alt.X("影響:Q", title="自分の物価上昇率への影響（ポイント）", scale=alt.Scale(nice=True))
    base = alt.Chart(data).encode(y=y, x=x)

    bars = base.mark_bar().encode(
        color=alt.condition(alt.datum["影響"] > 0, alt.value(COLOR_MINUS), alt.value(COLOR_PLUS)),
        tooltip=[
            alt.Tooltip("費目:N"),
            alt.Tooltip("影響:Q", title="影響（ポイント）", format="+.2f"),
        ],
    )
    # 棒の先の値：プラスの棒は右に、0以下の棒は左に書く
    text_style = dict(fontSize=FONT_LABEL, fontWeight="bold", color=COLOR_TEXT)
    label_plus = base.mark_text(align="left", dx=4, **text_style).encode(text="表示:N").transform_filter(
        alt.datum["影響"] > 0)
    label_minus = base.mark_text(align="right", dx=-4, **text_style).encode(text="表示:N").transform_filter(
        alt.datum["影響"] <= 0)
    zero = alt.Chart(pd.DataFrame({"x": [0]})).mark_rule(color=COLOR_TEXT, opacity=0.5).encode(x="x:Q")

    chart = alt.layer(bars, label_plus, label_minus, zero).properties(
        height=max(200, 45 * len(data)), title="費目ごとの、自分の物価上昇率への影響",
    )
    return style_chart(chart)
